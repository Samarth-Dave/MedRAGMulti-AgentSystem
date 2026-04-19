"""
preload_models.py — One-time model download & cache warm-up script.

Run this ONCE after first install to download and cache all local ML models:
  - sentence-transformers embedding model (BioLORD-2023-C or MiniLM fallback)
  - cross-encoder re-ranking model (ms-marco-MiniLM-L-6-v2)

Subsequent system runs will use the cached models without any network calls.
This also avoids the Windows httpx/asyncio conflict that occurs when
sentence_transformers loads inside an asyncio event loop.

Usage:
    python -m execution.preload_models
"""

import logging
import sys
import os

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")


def preload_embedding_model() -> bool:
    """Download and cache the sentence embedding model."""
    log.info("Loading embedding model …")
    models_to_try = [
        "FremyCompany/BioLORD-2023-C",
        "sentence-transformers/all-MiniLM-L6-v2",
    ]
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError:
        log.error("sentence-transformers not installed. Run: pip install sentence-transformers")
        return False

    for model_name in models_to_try:
        try:
            m = SentenceTransformer(model_name)
            # Smoke test: encode one sentence
            vec = m.encode(["test sentence"], normalize_embeddings=True)
            log.info(f"  ✓ Embedding model loaded & verified: {model_name}  (dim={vec.shape[1]})")
            return True
        except RuntimeError as e:
            if "client has been closed" in str(e) or "Cannot send a request" in str(e):
                log.warning(
                    f"  ✗ httpx conflict loading {model_name}. "
                    "This usually resolves by running this script again."
                )
            else:
                log.warning(f"  ✗ RuntimeError loading {model_name}: {e}")
        except Exception as e:
            log.warning(f"  ✗ Error loading {model_name}: {e}")

    log.error("All embedding models failed to load.")
    return False


def preload_cross_encoder() -> bool:
    """Download and cache the cross-encoder re-ranking model."""
    log.info("Loading cross-encoder model …")
    try:
        from sentence_transformers import CrossEncoder
        ce = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
        # Smoke test: score one pair
        score = ce.predict([("query", "document text")])
        log.info(f"  ✓ Cross-encoder loaded & verified: ms-marco-MiniLM-L-6-v2  (score={score[0]:.3f})")
        return True
    except ImportError:
        log.error("sentence-transformers not installed.")
        return False
    except Exception as e:
        log.warning(f"  ✗ Cross-encoder load failed: {e}")
        return False


def main() -> None:
    log.info("=" * 60)
    log.info("MedRAG Model Pre-loader")
    log.info("=" * 60)
    log.info("This script downloads and caches all ML models needed by")
    log.info("the MedRAG v2 system. Run once after 'pip install -r requirements.txt'.")
    log.info("")

    emb_ok = preload_embedding_model()
    log.info("")
    ce_ok  = preload_cross_encoder()
    log.info("")

    if emb_ok and ce_ok:
        log.info("All models loaded successfully. The system is ready.")
        log.info("You can now run: python -m execution.orchestrator --query '...'")
    elif emb_ok:
        log.warning(
            "Embedding model OK, but cross-encoder failed. "
            "Agent 3 will fall back to credibility sort."
        )
    else:
        log.error(
            "Model loading FAILED.\n"
            "Possible causes:\n"
            "  1. No internet connection\n"
            "  2. Hugging Face is down or rate-limiting\n"
            "  3. Try again — transient WinError 10054 sometimes clears on retry\n"
            "\n"
            "The system will run in BM25+credibility-only mode (no dense embeddings)."
        )

    log.info("=" * 60)
    sys.exit(0 if emb_ok else 1)


if __name__ == "__main__":
    main()
