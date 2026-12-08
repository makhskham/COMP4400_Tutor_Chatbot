"""Retrieval over the whole course: a chunks+vectors index built once by build_index.py and
cached under index/. The live chatbot only loads and searches it; it never re-embeds on its
own, since embedding ~2,200 chunks takes a couple of minutes and would make every launch slow."""
import json
import re
import urllib.request

import numpy as np

from common import APP_DIR, EMBED_MODEL, EMBED_URL

INDEX_DIR = APP_DIR / "index"


def _embed_one(text):
    body = {"model": EMBED_MODEL, "input": [text]}
    request = urllib.request.Request(EMBED_URL, data=json.dumps(body).encode())
    with urllib.request.urlopen(request) as response:
        return np.array(json.loads(response.read())["embeddings"][0])


def _kind(chunk_id):
    """A short label for where a chunk comes from: 'Lecture 7', 'Notes', or 'Course file'."""
    if chunk_id.startswith("notes/"):
        return "Notes"
    m = re.match(r"^(\d+)_", chunk_id)
    return f"Lecture {m.group(1)}" if m else "Course file"


class Retriever:
    def __init__(self):
        chunks_path = INDEX_DIR / "chunks.json"
        vectors_path = INDEX_DIR / "vectors.npy"
        if not chunks_path.exists() or not vectors_path.exists():
            raise FileNotFoundError(
                f"No index found in {INDEX_DIR}. Run `python build_index.py` once to build it."
            )
        self.chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
        self.vectors = np.load(vectors_path)
        self.by_id = {c["id"]: c for c in self.chunks}

    def search(self, query, k=3):
        """The k chunks closest to query by cosine similarity, as (id, text, score)."""
        q = _embed_one(query)
        scores = self.vectors @ q
        top = np.argsort(-scores)[:k]
        return [(self.chunks[i]["id"], self.chunks[i]["text"], float(scores[i])) for i in top]

    def source_of(self, chunk_id):
        chunk = self.by_id.get(chunk_id)
        return chunk["source"] if chunk else chunk_id

    def info(self, chunk_id, score=None):
        """What the chat window needs to draw a citation chip and its preview card, or None if
        the id is not in the index. Indexes built before page numbers and OCR existed simply
        have no 'file', 'page' or 'ocr' fields; those come back empty."""
        c = self.by_id.get(chunk_id)
        if c is None:
            return None
        n = chunk_id.rsplit("#", 1)[-1]
        return {
            "id": chunk_id,
            "title": c["source"],
            "kind": _kind(chunk_id),
            "n": n,
            "file": c.get("file"),
            "page": c.get("page"),
            "ocr": bool(c.get("ocr")),
            "score": None if score is None else round(float(score), 2),
            "excerpt": " ".join(c["text"].split())[:260],
        }


if __name__ == "__main__":
    r = Retriever()
    print(f"indexed {len(r.chunks)} chunks from {INDEX_DIR}")
    for query in [
        "why does my dictionary slow down as I add more keys",
        "what is the cut in prolog and when does removing it change the answers",
        "what is the weakest precondition rule for an assignment",
        "how does a grammar turn into a mask over the logits",
    ]:
        print(f"\nQ: {query}")
        for cid, text, score in r.search(query):
            print(f"  {score:.3f} [{r.source_of(cid)}] {text[:70]}...")
