"""
message_bus.py — Async in-process message bus for the Medical QA multi-agent system.

Agents communicate exclusively through this bus. No agent calls another agent
directly. The orchestrator feeds the initial QUERY and waits for a terminal
message (ANSWER | REJECT | ESCALATE).

Usage:
    bus = MessageBus()
    bus.register(AgentID.QUERY_ANALYZER, agent1.handle)
    await bus.run(initial_message, timeout=60)
"""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable

from execution.models import AgentID, AgentMessage, MessageType

log = logging.getLogger(__name__)

# Type alias for agent handler functions
AgentHandler = Callable[[AgentMessage], Awaitable[AgentMessage | None]]

# Terminal message types that stop the bus event loop
TERMINAL_TYPES = {MessageType.ANSWER, MessageType.REJECT, MessageType.ESCALATE}


class MessageBus:
    """
    Async message bus that routes AgentMessage objects between agents.

    Each agent registers a handler function. When a message is published,
    the bus delivers it to the registered handler for the recipient agent.
    The handler returns None (fire-and-forget) or an AgentMessage reply
    that is immediately re-published onto the bus.

    The bus runs until a terminal message is received (ANSWER/REJECT/ESCALATE)
    or the timeout elapses (deadlock protection).
    """

    def __init__(self) -> None:
        self._queue: asyncio.Queue[AgentMessage] = asyncio.Queue()
        self._handlers: dict[AgentID, AgentHandler] = {}
        self._history: list[AgentMessage] = []
        self._last_intent = None   # F2 FIX: stores QueryIntent from Agent 1 output

    # ── Registration ──────────────────────────────────────────────────────────

    def register(self, agent_id: AgentID, handler: AgentHandler) -> None:
        """Register an async handler for the given agent."""
        self._handlers[agent_id] = handler
        log.debug(f"Registered handler for {agent_id}")

    # ── Publishing ────────────────────────────────────────────────────────────

    async def publish(self, message: AgentMessage) -> None:
        """Put a message onto the bus queue."""
        log.info(
            f"[BUS] {message.sender} → {message.recipient} | {message.message_type}"
            + (f" | reason: {message.reason}" if message.reason else "")
        )
        self._history.append(message)
        await self._queue.put(message)

    # ── Main Event Loop ───────────────────────────────────────────────────────

    async def run(
        self,
        initial_message: AgentMessage,
        timeout: float = 120.0,
    ) -> AgentMessage:
        """
        Start the bus event loop.

        Feeds `initial_message`, then dispatches messages until a terminal
        message (ANSWER / REJECT / ESCALATE) is received or `timeout` seconds
        elapse (deadlock guard).

        Returns the terminal AgentMessage.
        Raises TimeoutError if the system stalls.
        """
        await self.publish(initial_message)

        try:
            async with asyncio.timeout(timeout):
                while True:
                    message = await self._queue.get()

                    # ── Terminal check (orchestrator receives these) ──────────
                    if message.recipient == AgentID.ORCHESTRATOR:
                        if message.message_type in TERMINAL_TYPES:
                            log.info(
                                f"[BUS] Terminal message received: {message.message_type}"
                            )
                            return message
                        # Non-terminal orchestrator message — log and continue
                        log.warning(
                            f"[BUS] Unexpected orchestrator message: {message.message_type}"
                        )
                        continue

                    # ── Dispatch to recipient agent ───────────────────────────
                    handler = self._handlers.get(message.recipient)
                    if handler is None:
                        log.error(
                            f"[BUS] No handler registered for {message.recipient}. "
                            f"Message dropped: {message.id}"
                        )
                        continue

                    try:
                        reply = await handler(message)
                        if reply is not None:
                            # F2 FIX: capture QueryIntent when Agent 1 emits INTENT
                            if reply.message_type == MessageType.INTENT:
                                self._last_intent = reply.payload
                            await self.publish(reply)
                    except Exception as exc:
                        log.exception(
                            f"[BUS] Handler for {message.recipient} raised an exception: {exc}"
                        )
                        # Escalate to orchestrator on unhandled agent errors
                        from execution.models import AgentMessage as AM
                        error_msg = AM(
                            sender=message.recipient,
                            recipient=AgentID.ORCHESTRATOR,
                            message_type=MessageType.ESCALATE,
                            reason=f"Unhandled exception in {message.recipient}: {exc}",
                        )
                        await self.publish(error_msg)

        except TimeoutError:
            raise TimeoutError(
                f"MessageBus timed out after {timeout}s — possible deadlock. "
                f"Message history: {[m.message_type for m in self._history]}"
            )

    def reset(self) -> None:
        """
        Reset queue and history for a fresh run.
        Keeps last_intent so iterative follow-ups can reuse Agent 1 output.
        """
        self._queue = asyncio.Queue()
        self._history = []
        log.debug("[BUS] Bus reset for next iteration.")

    # ── Introspection ─────────────────────────────────────────────────────────

    @property
    def history(self) -> list[AgentMessage]:
        """Full ordered list of all messages that passed through the bus."""
        return list(self._history)

    @property
    def last_intent(self):
        """The most recent QueryIntent produced by Agent 1 (for iterative controller)."""
        return self._last_intent
