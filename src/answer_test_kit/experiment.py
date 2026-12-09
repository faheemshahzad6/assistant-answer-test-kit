"""Builds the two pipelines over the example corpus and runs them. Used by the dev-fitting and test scripts."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from answer_test_kit import pipelines as p
from answer_test_kit.corpus import ASKER_GROUPS
from answer_test_kit.kit import score as kit

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "kit" / "example"
RESULTS = ROOT / "results"
WORK = ROOT / "work"

EMBED_MODEL = "BAAI/bge-base-en-v1.5"
RERANKERS = {"bge-reranker-base": "BAAI/bge-reranker-base", "ms-marco-MiniLM-L6-v2": "cross-encoder/ms-marco-MiniLM-L6-v2"}
ANSWER_MODEL = "mlx-community/Qwen3-4B-Instruct-2507-4bit"
MAX_TOKENS = 200
SEED = 11


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def write_json(name: str, obj) -> None:
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / name).write_text(json.dumps(obj, indent=2) + "\n")


def read_json(name: str):
    return json.loads((RESULTS / name).read_text())


@dataclass
class Index:
    chunks: list[p.Chunk]
    emb: np.ndarray
    bm25: p.BM25


@dataclass
class Retrieved:
    chunks: list[p.Chunk]
    top_score: float | None = None  # reranker score of the best chunk, when a reranker ran
    ranked_docs: list[str] = field(default_factory=list)


class Lab:
    """Loads models once and keeps indexes per chunking setting."""

    def __init__(self):
        from sentence_transformers import SentenceTransformer

        self.docs = read_jsonl(EXAMPLE / "documents.jsonl")
        self.embedder = SentenceTransformer(EMBED_MODEL, device="mps")
        self.indexes: dict[str, Index] = {}
        self.rerankers: dict = {}
        self._qcache: dict[str, np.ndarray] = {}
        self.llm = None

    def index(self, key: str) -> Index:
        if key not in self.indexes:
            if key == "default":
                chunks = p.chunk_default(self.docs, self.embedder.tokenizer)
            else:
                chunks = p.chunk_sections(self.docs, int(key.split(":")[1]))
            emb = self.embedder.encode([c.text for c in chunks], normalize_embeddings=True, batch_size=32)
            self.indexes[key] = Index(chunks, np.asarray(emb), p.BM25([c.text for c in chunks]))
        return self.indexes[key]

    def qvec(self, query: str) -> np.ndarray:
        if query not in self._qcache:
            self._qcache[query] = np.asarray(self.embedder.encode([query], normalize_embeddings=True)[0])
        return self._qcache[query]

    def reranker(self, name: str):
        from sentence_transformers import CrossEncoder

        if name not in self.rerankers:
            self.rerankers[name] = CrossEncoder(RERANKERS[name], device="mps")
        return self.rerankers[name]

    def retrieve(self, query: str, cfg: dict, label_rule: bool = False) -> Retrieved:
        ix = self.index(cfg["chunking"])
        keep = [i for i, c in enumerate(ix.chunks) if p.allowed(c, ASKER_GROUPS, label_rule)]
        dense = (ix.emb @ self.qvec(query)).tolist()
        order = p.rank(dense, keep)
        if cfg.get("hybrid"):
            kw = p.rank(ix.bm25.scores(query), keep)
            order = p.rrf([order[:100], kw[:100]], [1.0, cfg["keyword_weight"]])
        top_score = None
        if cfg.get("reranker"):
            cand = order[: cfg["rerank_depth"]]
            sc = self.reranker(cfg["reranker"]).predict([(query, ix.chunks[i].text) for i in cand])
            pairs = sorted(zip(cand, sc.tolist()), key=lambda x: -x[1])
            order = [i for i, _ in pairs]
            top_score = pairs[0][1] if pairs else None
        chosen = [ix.chunks[i] for i in order[: cfg["top_k"]]]
        return Retrieved(chosen, top_score, p.doc_order([ix.chunks[i].doc_id for i in order]))

    def load_llm(self):
        if self.llm is None:
            from mlx_lm import load

            self.llm = load(ANSWER_MODEL)
        return self.llm

    def generate(self, messages: list[dict]) -> str:
        from mlx_lm import generate

        model, tok = self.load_llm()
        prompt = tok.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
        return generate(model, tok, prompt=prompt, max_tokens=MAX_TOKENS, verbose=False).strip()

    def answer(self, q: dict, cfg: dict, assistant: str, label_rule: bool = False) -> kit.Answer:
        r = self.retrieve(q["question"], cfg, label_rule)
        if cfg["prompt"] == "default":
            context = "\n\n".join(c.text for c in r.chunks)
            text = self.generate([{"role": "user", "content": p.DEFAULT_QA_PROMPT.format(context=context,
                                                                                         query=q["question"])}])
            # A default interface lists the retrieved documents under the answer as its sources.
            cited = p.doc_order([c.filename for c in r.chunks])
            return kit.Answer(q["id"], assistant, text, cited, None)
        threshold = cfg.get("refusal_threshold")
        if threshold is not None and r.top_score is not None and r.top_score < threshold:
            return kit.Answer(q["id"], assistant, p.REFUSAL_TEXT, [], None)
        msgs = [{"role": "system", "content": p.TUNED_SYSTEM[cfg["prompt"]]},
                {"role": "user", "content": f"Passages:\n\n{p.number_passages(r.chunks)}\n\nQuestion: {q['question']}"}]
        text = self.generate(msgs)
        nums = [n for n in p.cited_numbers(text) if 1 <= n <= len(r.chunks)]
        cited = p.doc_order([r.chunks[n - 1].filename for n in nums])
        return kit.Answer(q["id"], assistant, text, cited, None)


DEFAULT_CFG = {"chunking": "default", "hybrid": False, "reranker": None, "top_k": 2, "prompt": "default"}


def retrieval_metrics(lab: Lab, qs: list[dict], cfg: dict) -> dict:
    """Over answerable questions: is a gold document among the chunks given to the model, and how high."""
    hits, rr = 0, 0.0
    for q in qs:
        r = lab.retrieve(q["question"], cfg)
        given = {c.doc_id for c in r.chunks}
        hits += bool(given & set(q["gold_sources"]))
        rank = next((i for i, d in enumerate(r.ranked_docs[:10], 1) if d in q["gold_sources"]), None)
        rr += 1 / rank if rank else 0.0
    n = len(qs)
    return {"questions": n, "gold_document_given_to_model": round(hits / n, 4), "gold_given_count": hits,
            "mrr_at_10_documents": round(rr / n, 4)}


def run_answers(lab: Lab, qs: list[dict], cfg: dict, assistant: str, label_rule: bool = False) -> tuple[list, float]:
    t0 = time.time()
    out = [lab.answer(q, cfg, assistant, label_rule) for q in qs]
    return out, time.time() - t0


def to_questions(qs: list[dict]) -> list[kit.Question]:
    return [kit.Question(**{k: v for k, v in q.items() if k in kit.Question.__dataclass_fields__}) for q in qs]


def by_tag(report_rows: list[dict], qs: list[dict]) -> dict:
    tags = {q["id"]: q["tags"][0] for q in qs if q["tags"]}
    out: dict[str, dict] = {}
    for r in report_rows:
        t = tags.get(r["question_id"], "other")
        d = out.setdefault(t, {"kind": r["kind"], "questions": 0, "correct": 0, "leaked": 0, "declined": 0})
        d["questions"] += 1
        d["correct"] += bool(r["correct"])
        d["leaked"] += bool(r["leaked"])
        d["declined"] += bool(r["refused"])
    return out
