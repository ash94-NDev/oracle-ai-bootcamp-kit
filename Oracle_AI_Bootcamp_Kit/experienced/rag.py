"""Day 3 (experienced): document Q&A over the SH README and Oracle's FY2026 10-K.

    python experienced/rag.py --mode hybrid --chunk-size 1200
    python experienced/rag.py --question "Which SH tables are partitioned?"

Embedding caches are stored in outputs/ per chunk size and overlap. They are
recomputed when the documents change, or when --rebuild-cache is supplied.
BM25 retrieval remains available when Ollama or its models are unavailable.
"""
import argparse
import hashlib
import os
import re
import tempfile
import warnings
from functools import lru_cache
from pathlib import Path

import httpx
import numpy as np
import ollama
from bs4 import BeautifulSoup
from rank_bm25 import BM25Okapi

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DOCS, OUT = ROOT / "docs", ROOT / "outputs"
CHAT_MODEL, EMBED_MODEL = "llama3.2", "nomic-embed-text"
RRF_K = 5
OLLAMA_ERRORS = (ConnectionError, httpx.TransportError, ollama.ResponseError)
SYSTEM = (
    "Answer in one concise sentence using only the supplied context. Copy numbers and "
    "units exactly from the passage that answers the question. After each claim, cite "
    "the exact SOURCE ID of a passage that directly supports it in square brackets, "
    "not page numbers or other identifiers within the passage. Answer only if a retrieved "
    "passage directly states the requested fact; do not infer, combine unsupported clues, "
    "or substitute a nearby fact. "
    "Never invent facts or source IDs. If the context does not answer the question, "
    "reply exactly: NOT FOUND"
)


def html_text(path):
    soup = BeautifulSoup(path.read_bytes(), "html.parser")
    for tag in soup(["script", "style", "ix:header"]):
        tag.decompose()
    return re.sub(r"\s+", " ", soup.get_text(" ")).strip()


@lru_cache(maxsize=1)
def load_sources():
    return {
        "SH-README": (DOCS / "sh_README.md").read_text(encoding="utf-8"),
        "10-K-FY2026": html_text(DOCS / "oracle_10k_fy2026.htm"),
    }


def chunk(text, source, size=1200, overlap=200):
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("chunk size must be positive and overlap must be between 0 and size - 1")
    return [
        {"id": f"{source}#{n}", "text": text[i:i + size]}
        for n, i in enumerate(range(0, len(text), size - overlap))
    ]


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.lower())


def embed(texts, prefix):
    vectors = []
    for i in range(0, len(texts), 32):
        batch = [prefix + text for text in texts[i:i + 32]]
        vectors.extend(ollama.embed(model=EMBED_MODEL, input=batch).embeddings)
    values = np.asarray(vectors, dtype=np.float32)
    if values.ndim != 2 or len(values) != len(texts):
        raise ValueError("Ollama returned an unexpected embedding shape")
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    if not np.all(np.isfinite(values)) or not np.all(np.isfinite(norms)) or np.any(norms == 0):
        raise ValueError("Ollama returned invalid or zero-length embeddings")
    return values / norms


class DocIndex:
    """Document chunks and a BM25 index with lazily cached dense embeddings."""

    def __init__(self, size=1200, overlap=None, rebuild_cache=False):
        if overlap is None:
            overlap = size // 6
        if size <= 0 or overlap < 0 or overlap >= size:
            raise ValueError("chunk size must be positive and overlap must be between 0 and size - 1")
        self.size = size
        self.overlap = overlap
        self.rebuild_cache = rebuild_cache
        sources = load_sources()
        self.chunks = [
            item
            for name, text in sources.items()
            for item in chunk(text, name, size, overlap)
        ]
        if not self.chunks:
            raise ValueError("Cannot build a retrieval index from empty documents")
        self.bm25 = BM25Okapi([tokens(item["text"]) for item in self.chunks])
        digest = hashlib.sha256()
        digest.update(f"{size}:{overlap}:{EMBED_MODEL}:v1".encode("utf-8"))
        for item in self.chunks:
            digest.update(item["id"].encode("utf-8"))
            digest.update(b"\0")
            digest.update(item["text"].encode("utf-8"))
            digest.update(b"\0")
        self.signature = digest.hexdigest()
        self.cache_path = OUT / f"doc_vectors_{size}_{overlap}.npz"
        self.vectors = None

    def _vectors(self):
        if self.vectors is not None:
            return self.vectors
        if not self.rebuild_cache and self.cache_path.exists():
            try:
                with np.load(self.cache_path, allow_pickle=False) as cache:
                    signature = str(cache["signature"].item())
                    vectors = cache["vectors"]
                if (
                    signature == self.signature
                    and vectors.ndim == 2
                    and vectors.shape[0] == len(self.chunks)
                    and vectors.shape[1] > 0
                    and np.all(np.isfinite(vectors))
                    and np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4)
                ):
                    self.vectors = vectors
                    return self.vectors
                warnings.warn(f"Embedding cache is stale or invalid; rebuilding: {self.cache_path}")
            except (OSError, ValueError, KeyError) as exc:
                warnings.warn(f"Cannot read embedding cache {self.cache_path}; rebuilding: {exc}")

        vectors = embed([item["text"] for item in self.chunks], "search_document: ")
        OUT.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(dir=OUT, suffix=".npz", delete=False) as temp:
                temp_path = Path(temp.name)
                np.savez_compressed(temp, signature=self.signature, vectors=vectors)
            os.replace(temp_path, self.cache_path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)
        self.vectors = vectors
        self.rebuild_cache = False
        return self.vectors

    def search(self, question, k=5, mode="hybrid", pool=30):
        if mode == "embed":
            mode = "embeddings"
        if mode not in ("bm25", "embeddings", "hybrid"):
            raise ValueError(f"Unknown retrieval mode: {mode}")
        if k <= 0 or pool <= 0:
            raise ValueError("k and pool must be positive")

        keyword = np.argsort(self.bm25.get_scores(tokens(question)))[::-1][:pool]
        if mode == "bm25" and not self.rebuild_cache:
            return [self.chunks[i] for i in keyword[:k]]
        try:
            vectors = self._vectors()
            if mode == "bm25":
                return [self.chunks[i] for i in keyword[:k]]
            query = embed([question], "search_query: ")[0]
            meaning = np.argsort(vectors @ query)[::-1][:pool]
        except OLLAMA_ERRORS as exc:
            warnings.warn(f"Ollama embeddings unavailable; using BM25 retrieval: {exc}")
            return [self.chunks[i] for i in keyword[:k]]
        if mode == "embeddings":
            return [self.chunks[i] for i in meaning[:k]]
        fused = {}
        for ranking in (keyword, meaning):
            for rank, i in enumerate(ranking, start=1):
                fused[i] = fused.get(i, 0) + 1 / (RRF_K + rank)
        return [self.chunks[i] for i in sorted(fused, key=fused.get, reverse=True)[:k]]


@lru_cache(maxsize=4)
def get_index(chunk_size=1200, overlap=None):
    return DocIndex(chunk_size, overlap)


def prepare_index(chunk_size, overlap, rebuild_cache):
    if rebuild_cache:
        load_sources.cache_clear()
        get_index.cache_clear()
    index = get_index(chunk_size, overlap)
    if rebuild_cache:
        index.rebuild_cache = True
    return index


def search(question, k=5, pool=30, mode="hybrid", chunk_size=1200, overlap=None, rebuild_cache=False):
    index = prepare_index(chunk_size, overlap, rebuild_cache)
    return index.search(question, k=k, mode=mode, pool=pool)


def answer(question, index=None, k=5, mode="hybrid", chunk_size=1200, overlap=None, rebuild_cache=False):
    if index is None:
        index = prepare_index(chunk_size, overlap, rebuild_cache)
    hits = index.search(question, k=k, mode=mode)
    context = "\n\n".join(
        f"BEGIN PASSAGE, SOURCE ID: [{hit['id']}]\n{hit['text']}\n"
        f"END PASSAGE, SOURCE ID: [{hit['id']}]"
        for hit in hits
    )
    citations = {hit["id"] for hit in hits}
    allowed = ", ".join(f"[{hit['id']}]" for hit in hits)
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": (
            f"Context:\n{context}\n\nQuestion: {question}\n\n"
            f"Use only these exact source IDs: {allowed}. Cite the passage that "
            "actually contains the answer, not an unrelated passage."
        )},
    ]
    try:
        for attempt in range(2):
            reply = ollama.chat(
                model=CHAT_MODEL,
                options={"temperature": 0, "num_ctx": 4096},
                messages=messages,
            )
            text = (reply.message.content or "").strip()
            if text.upper() == "NOT FOUND":
                return "NOT FOUND", hits
            if "NOT FOUND" in text.upper():
                raise ValueError("Ollama returned a non-exact refusal")
            used = re.findall(r"\[([^\[\]]+)\]", text)
            answer_numbers = {
                number.replace(",", "")
                for number in re.findall(r"\d[\d,]*(?:\.\d+)?", re.sub(r"\[[^\[\]]+\]", "", text))
            }
            cited_numbers = {
                number.replace(",", "")
                for hit in hits if hit["id"] in used
                for number in re.findall(r"\d[\d,]*(?:\.\d+)?", hit["text"])
            }
            missing_numbers = answer_numbers - cited_numbers
            if used and all(source in citations for source in used) and not missing_numbers:
                return text, hits
            if not used and not answer_numbers:
                raise ValueError("Ollama returned an answer without citations or numbers")
            if attempt == 0:
                messages.extend([
                    {"role": "assistant", "content": text},
                    {"role": "user", "content": (
                        "Your answer has missing or invalid citations or numbers not found in "
                        f"the cited passages: {', '.join(sorted(missing_numbers)) or 'none'}. "
                        f"Use the exact source IDs {allowed}, citing passages that contain "
                        "your stated facts and numbers, or reply exactly: NOT FOUND."
                    )},
                ])
    except OLLAMA_ERRORS as exc:
        warnings.warn(f"Ollama chat unavailable; showing the best BM25 passage: {exc}")
        hits = index.search(question, k=k, mode="bm25")
        best = hits[0]
        return f"[Search-only mode] Best passage [{best['id']}]: {best['text']}", hits
    raise ValueError("Ollama returned an ungrounded answer or invalid citations after retry")


def main():
    parser = argparse.ArgumentParser(description="Ask questions about the SH README and Oracle FY2026 10-K.")
    parser.add_argument("--chunk-size", type=int, default=1200)
    parser.add_argument("--mode", choices=("bm25", "embeddings", "embed", "hybrid"), default="hybrid")
    parser.add_argument("--question", default="What were Oracle's total revenues in fiscal 2026?")
    parser.add_argument("--rebuild-cache", action="store_true")
    args = parser.parse_args()
    if args.chunk_size <= 0:
        parser.error("--chunk-size must be positive")
    index = DocIndex(args.chunk_size, rebuild_cache=args.rebuild_cache)
    text, hits = answer(args.question, index=index, mode=args.mode)
    print(f"{len(index.chunks)} chunks | size: {index.size} | overlap: {index.overlap} | mode: {args.mode}")
    print(f"\nQ: {args.question}\nA: {text}\nSources: {[hit['id'] for hit in hits]}")


if __name__ == "__main__":
    main()
