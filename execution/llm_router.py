"""
llm_router.py — Multi-provider LLM pool with 429-aware rotation — MedRAG v2.0

Supports:
  - Multiple Groq API keys  (GROQ_API_KEY, GROQ_API_KEY_1 … GROQ_API_KEY_N)
  - Google Gemini           (GEMINI_API_KEY)  — uses Gemini's OpenAI-compatible endpoint

Both Groq and Gemini implement the OpenAI chat-completions REST spec, so we use
openai.AsyncOpenAI for both. No SDKs get swapped; response objects are identical.

Design principles:
  - NO health checks. Keys are used optimistically; 429 triggers rotation.
  - Each agent gets a deterministic primary slot (round-robin by AGENT_IDX).
  - On 429 the pool tries the next slot in order. If all slots are exhausted,
    it raises RuntimeError with a clear "add more keys" message.
  - Thread/async-safe (no shared mutable state per call).

.env keys read:
  GROQ_API_KEY            Legacy single key — always loaded as slot 0
  GROQ_API_KEY_1 … _N    Additional Groq keys
  GEMINI_API_KEY          Optional Gemini key (appended as last slot)
  GROQ_MODEL              Default Groq model  (default: llama-3.1-8b-instant)
  GEMINI_MODEL            Default Gemini model (default: gemini-1.5-flash)

Agent slot mapping (by AGENT_IDX constant in each agent):
  0 → Agent 1  (Query Analyzer — 1 LLM call per query)
  1 → Agent 2  (Retrieval — 12 HyDE calls per query, heaviest)
  2 → Agent 4  (Synthesis — 1 format + 2×2 SELF-RAG calls)
  3 → IterCtrl (Iterative controller — 1 call per iteration)

With 2 Groq keys + Gemini (3 slots total):
  Agent 1  → Groq-1
  Agent 2  → Groq-2
  Agent 4  → Gemini
  IterCtrl → Groq-1 (wraps: 3 % 3 = 0)
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Optional

log = logging.getLogger(__name__)

# ── Provider base URLs ────────────────────────────────────────────────────────

GROQ_BASE_URL   = "https://api.groq.com/openai/v1"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


# ── Single backend slot ───────────────────────────────────────────────────────

class _Slot:
    """One (provider, api_key, model) backend using openai.AsyncOpenAI."""

    def __init__(self, base_url: str, api_key: str, model: str, label: str) -> None:
        from openai import AsyncOpenAI
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key)
        self.model   = model
        self.label   = label

    async def complete(
        self,
        messages: list[dict],
        *,
        max_tokens: int  = 400,
        temperature: float = 0.0,
        **kwargs,
    ):
        """Call chat completions. Returns an openai ChatCompletion response."""
        return await self._client.chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            **kwargs,
        )


# ── Pool ──────────────────────────────────────────────────────────────────────

class LLMPool:
    """
    Pool of LLM backends.

    Usage:
        pool = LLMPool()
        response = await pool.complete(messages, agent_idx=1, max_tokens=300)
        text = response.choices[0].message.content.strip()
    """

    def __init__(self) -> None:
        self._slots: list[_Slot] = []
        self._build_slots()
        if not self._slots:
            raise RuntimeError(
                "[LLMPool] No LLM API keys found. "
                "Set at least GROQ_API_KEY in .env."
            )
        log.info(
            f"[LLMPool] Ready — {len(self._slots)} slot(s): "
            f"{[s.label for s in self._slots]}"
        )

    # ── Slot construction ─────────────────────────────────────────────────────

    def _build_slots(self) -> None:
        groq_model   = os.environ.get("GROQ_MODEL",   "llama-3.1-8b-instant")
        gemini_model = os.environ.get("GEMINI_MODEL", "gemini-1.5-flash")

        # ── Groq keys ─────────────────────────────────────────────────────────
        # Collect all unique, non-empty Groq keys in declaration order:
        # GROQ_API_KEY, then GROQ_API_KEY_1, GROQ_API_KEY_2, …
        seen: set[str] = set()
        groq_keys: list[str] = []

        for var in ["GROQ_API_KEY"] + [f"GROQ_API_KEY_{i}" for i in range(1, 10)]:
            key = os.environ.get(var, "").strip()
            # Skip empty placeholders (e.g. "GROQ_API_KEY_1=  " in .env)
            if key and key not in seen:
                seen.add(key)
                groq_keys.append(key)

        for i, key in enumerate(groq_keys):
            label = "Groq" if len(groq_keys) == 1 else f"Groq-{i + 1}"
            self._slots.append(_Slot(GROQ_BASE_URL, key, groq_model, label))

        # ── Gemini key (optional) ─────────────────────────────────────────────
        gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if gemini_key:  # skip if empty / whitespace placeholder
            self._slots.append(_Slot(GEMINI_BASE_URL, gemini_key, gemini_model, "Gemini"))


    # ── Primary slot assignment ───────────────────────────────────────────────

    def _primary_slot(self, agent_idx: int) -> int:
        return agent_idx % len(self._slots)

    # ── Public API ────────────────────────────────────────────────────────────

    async def complete(
        self,
        messages: list[dict],
        *,
        agent_idx: int   = 0,
        max_tokens: int  = 400,
        temperature: float = 0.0,
        **kwargs,
    ):
        """
        Call the LLM pool. Tries the agent's primary slot first; on 429
        rotates to the next slot. No health checks performed.

        agent_idx:
            0 = Agent 1 / IterativeController
            1 = Agent 2 (HyDE — highest volume)
            2 = Agent 4 (Synthesis + SELF-RAG)
            3 = Iterative Controller (if you want a dedicated slot)

        Returns the same openai ChatCompletion object every caller already
        parses: response.choices[0].message.content
        """
        n          = len(self._slots)
        start      = self._primary_slot(agent_idx)
        last_error = None

        for attempt in range(n):
            slot_idx = (start + attempt) % n
            slot     = self._slots[slot_idx]
            try:
                resp = await slot.complete(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    **kwargs,
                )
                if attempt > 0:
                    log.debug(
                        f"[LLMPool] Succeeded on {slot.label} "
                        f"after {attempt} rotation(s) from agent_idx={agent_idx}."
                    )
                return resp

            except Exception as exc:
                err = str(exc)
                is_rate_limit = (
                    "429" in err
                    or "rate_limit" in err.lower()
                    or "too many" in err.lower()
                    or "RateLimitError" in type(exc).__name__
                )
                if is_rate_limit:
                    last_error = exc
                    log.warning(
                        f"[LLMPool] 429 on {slot.label} "
                        f"(agent_idx={agent_idx}, attempt {attempt + 1}/{n}). "
                        + ("Rotating to next slot." if attempt < n - 1
                           else "All slots exhausted.")
                    )
                    if attempt < n - 1:
                        await asyncio.sleep(0.5)  # brief pause before rotating
                    continue
                # Non-rate-limit error: propagate immediately
                raise

        # All slots returned 429
        raise RuntimeError(
            f"[LLMPool] All {n} LLM slot(s) returned 429 for agent_idx={agent_idx}. "
            "Add more keys: GROQ_API_KEY_2, GROQ_API_KEY_3, GEMINI_API_KEY in .env. "
            f"Last error: {last_error}"
        )

    @property
    def slot_labels(self) -> list[str]:
        """Human-readable list of configured backends, e.g. ['Groq-1', 'Groq-2', 'Gemini']."""
        return [s.label for s in self._slots]


# ── Module-level singleton ────────────────────────────────────────────────────

_pool: Optional[LLMPool] = None


def get_pool() -> LLMPool:
    """
    Return the module-level LLMPool singleton.
    Built on first call (lazy). Call build_pool() explicitly in orchestrator
    main() if you want to log the slot list at startup.
    """
    global _pool
    if _pool is None:
        _pool = LLMPool()
    return _pool


def build_pool() -> LLMPool:
    """
    Explicitly build (or rebuild) the pool. Call once in orchestrator main()
    before asyncio.run() so the slot list is logged at the right time.
    """
    global _pool
    _pool = LLMPool()
    return _pool
