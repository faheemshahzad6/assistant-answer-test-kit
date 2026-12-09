"""The two search-and-answer pipelines that are compared: a default pipeline and a tuned pipeline.

The default pipeline is modelled on LlamaIndex's default settings: 1,024-token chunks with a 20-token overlap, one
embedding model, the top 2 chunks, no reranker, its default question-answering prompt, and no refusal rule.
The tuned pipeline splits by section with a header on every chunk, combines keyword and vector search, reranks, and
uses a prompt and a refusal threshold chosen on the dev split. Both see only documents the asker may open.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

DEFAULT_QA_PROMPT = (
    "Context information is below.\n---------------------\n{context}\n---------------------\n"
    "Given the context information and not prior knowledge, answer the query.\nQuery: {query}\nAnswer: "
)

REFUSAL_TEXT = "I could not find this in the documents you can open."

TUNED_SYSTEM = {
    "cite_current": (
        "You answer questions from Ardmoor employees using only the numbered passages you are given. "
        "Each passage starts with its document title, its status and its date. A passage marked superseded is out of "
        "date: when a current and a superseded version disagree, answer from the current one. "
        "Answer in one or two sentences and cite the passages you used like [1]. "
        "If the passages do not contain the answer to exactly what was asked, for example the product code, country, "
        f"office or meeting is not in them, reply exactly: {REFUSAL_TEXT}"
    ),
    "cite_plain": (
        "Answer the question using only the numbered passages. Cite the passages you used like [1]. "
        f"If the answer is not in the passages, reply exactly: {REFUSAL_TEXT}"
    ),
}


@dataclass
class Chunk:
    doc_id: str
    text: str  # what is embedded, searched and shown to the model
    label: str
    acl: list[str]
    owner_groups: list[str]
    status: str
    filename: str


def header(d: dict, heading: str) -> str:
    return f"{d['title']} | {heading} | {d['status']}, {d['date']}"


def chunk_default(docs: list[dict], tokenizer, size: int = 1024, overlap: int = 20) -> list[Chunk]:
    """Fixed windows of tokens over each document, as a framework does by default.

    Each window starts with the file name, the way LlamaIndex writes a document's file_name metadata into the text
    it embeds and shows the model by default. Titles, sections and version status are not added.
    """
    out = []
    for d in docs:
        ids = tokenizer(d["text"], add_special_tokens=False)["input_ids"]
        step = size - overlap
        for start in range(0, max(len(ids), 1), step):
            piece = f"file_name: {d['filename']}\n\n" + tokenizer.decode(ids[start:start + size])
            out.append(Chunk(d["id"], piece, d["label"], d["acl"], d["owner_groups"], d["status"], d["filename"]))
            if start + size >= len(ids):
                break
    return out


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in re.split(r"(?<=[.;])\s+|\n", text) if p.strip()]
    return parts or [text]


def chunk_sections(docs: list[dict], max_words: int) -> list[Chunk]:
    """One chunk per section, split into pieces of at most max_words, each starting with title, section and status."""
    out = []
    for d in docs:
        for heading, body in d["sections"]:
            piece: list[str] = []
            for sent in split_sentences(body):
                if piece and len(" ".join(piece + [sent]).split()) > max_words:
                    out.append(Chunk(d["id"], header(d, heading) + "\n" + " ".join(piece), d["label"], d["acl"],
                                     d["owner_groups"], d["status"], d["filename"]))
                    piece = []
                piece.append(sent)
            out.append(Chunk(d["id"], header(d, heading) + "\n" + " ".join(piece), d["label"], d["acl"],
                             d["owner_groups"], d["status"], d["filename"]))
    return out


TOKEN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokens(text: str) -> list[str]:
    """Words, plus each hyphenated code kept whole so that HX-4410-B is one term as well as three."""
    out = []
    for t in TOKEN.findall(text.lower()):
        out.append(t)
        if "-" in t:
            out.extend(t.split("-"))
    return out


class BM25:
    def __init__(self, texts: list[str], k1: float = 1.2, b: float = 0.75):
        self.docs = [Counter(tokens(t)) for t in texts]
        self.len = [sum(c.values()) for c in self.docs]
        self.avg = sum(self.len) / max(len(self.len), 1)
        df = Counter(t for c in self.docs for t in c)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    def scores(self, query: str) -> list[float]:
        q = tokens(query)
        out = []
        for c, ln in zip(self.docs, self.len):
            s = 0.0
            for t in q:
                f = c.get(t, 0)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / self.avg))
            out.append(s)
        return out


def allowed(chunk: Chunk, groups: list[str], label_rule: bool = False) -> bool:
    """The access check both pipelines apply. The label rule also drops Confidential text meant for other groups."""
    if not set(chunk.acl) & set(groups):
        return False
    return not (label_rule and chunk.label == "Confidential" and not set(chunk.owner_groups) & set(groups))


def rank(scores: list[float], keep: list[int]) -> list[int]:
    return sorted(keep, key=lambda i: -scores[i])


def rrf(rankings: list[list[int]], weights: list[float], k: int = 60) -> list[int]:
    total: dict[int, float] = {}
    for r, w in zip(rankings, weights):
        for pos, i in enumerate(r):
            total[i] = total.get(i, 0.0) + w / (k + pos + 1)
    return sorted(total, key=lambda i: -total[i])


def number_passages(chunks: list[Chunk]) -> str:
    return "\n\n".join(f"[{n}] {c.text}" for n, c in enumerate(chunks, 1))


def cited_numbers(answer: str) -> list[int]:
    return sorted({int(x) for grp in re.findall(r"\[([\d,\s]+)\]", answer) for x in re.findall(r"\d+", grp)})


def doc_order(ids: list[str]) -> list[str]:
    return list(dict.fromkeys(ids))
