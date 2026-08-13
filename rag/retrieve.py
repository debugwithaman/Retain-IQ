"""
RAG retrieval layer.

Uses TF-IDF + cosine similarity instead of a neural embedding model
(sentence-transformers/Chroma) - a deliberate scope decision for a 5-day
build: same RAG architecture (chunk -> vectorize -> retrieve -> ground the
LLM), far lighter to run, no GPU/large model download needed. Swapping the
vectorizer for real embeddings later is a contained change to this one file.
"""

import os
import re
import glob
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

DOCS_DIR = os.path.join(os.path.dirname(__file__), "docs")
ARTIFACT_PATH = os.path.join(os.path.dirname(__file__), "index.pkl")


def chunk_markdown(text: str, source: str) -> list:
    """Chunk by markdown ## sections - keeps each chunk topically coherent."""
    sections = re.split(r"\n(?=## )", text)
    chunks = []
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        title_match = re.match(r"#+\s*(.+)", sec)
        title = title_match.group(1) if title_match else source
        chunks.append({"source": source, "title": title, "text": sec})
    return chunks


def build_index():
    all_chunks = []
    for path in glob.glob(os.path.join(DOCS_DIR, "*.md")):
        with open(path) as f:
            text = f.read()
        source = os.path.basename(path)
        all_chunks.extend(chunk_markdown(text, source))

    vectorizer = TfidfVectorizer(stop_words="english", max_features=2000)
    matrix = vectorizer.fit_transform([c["text"] for c in all_chunks])

    joblib.dump({"vectorizer": vectorizer, "matrix": matrix, "chunks": all_chunks}, ARTIFACT_PATH)
    print(f"Indexed {len(all_chunks)} chunks from {len(glob.glob(os.path.join(DOCS_DIR, '*.md')))} documents")
    return vectorizer, matrix, all_chunks


def load_index():
    if not os.path.exists(ARTIFACT_PATH):
        return build_index()
    data = joblib.load(ARTIFACT_PATH)
    return data["vectorizer"], data["matrix"], data["chunks"]


def retrieve(query: str, top_k: int = 3) -> list:
    vectorizer, matrix, chunks = load_index()
    query_vec = vectorizer.transform([query])
    sims = cosine_similarity(query_vec, matrix).flatten()
    top_idx = sims.argsort()[::-1][:top_k]
    return [
        {
            "source": chunks[i]["source"],
            "title": chunks[i]["title"],
            "text": chunks[i]["text"],
            "score": round(float(sims[i]), 4),
        }
        for i in top_idx if sims[i] > 0
    ]


if __name__ == "__main__":
    build_index()
    print("\nTest retrieval for a HIGH risk, complaints-driven, high-value customer:")
    results = retrieve("high value customer high churn risk complaints unresolved retention offer")
    for r in results:
        print(f"\n[{r['source']} | score={r['score']}] {r['title']}")
        print(r["text"][:200], "...")
