"""
Embed issue text and user profile text.

Uses sentence-transformers (local, free, no API key). Model loads once and
is cached by HuggingFace after first run.

Usage:
    python embedder.py
"""

from sentence_transformers import SentenceTransformer

from config import EMBEDDING_MODEL_NAME
import db

_model = None


def get_model():
    global _model
    if _model is None:
        print(f"Loading embedding model '{EMBEDDING_MODEL_NAME}' (first run downloads it)...")
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


def embed_text(text: str) -> list:
    model = get_model()
    vector = model.encode(text, normalize_embeddings=True)
    return vector.tolist()


def embed_pending_issues():
    pending = db.get_issues_missing_embeddings()
    if not pending:
        print("No issues pending embedding.")
        return

    print(f"Embedding {len(pending)} issues...")
    model = get_model()

    texts = [f"{issue['title']}\n\n{issue['body'] or ''}" for issue in pending]
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=True)

    for issue, vector in zip(pending, vectors):
        db.save_embedding(issue["id"], vector.tolist())

    print(f"Done. Embedded {len(pending)} issues.")


def build_user_profile_embedding(skills: list, interests: list) -> list:
    profile_text = (
        f"Developer skilled in {', '.join(skills)}. "
        f"Interested in contributing to projects related to {', '.join(interests)}."
    )
    return embed_text(profile_text)


if __name__ == "__main__":
    embed_pending_issues()