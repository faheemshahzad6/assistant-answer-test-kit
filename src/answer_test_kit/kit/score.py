"""Grade any assistant's answers the same way: correct answer, right source, refusal, leak.

Standard library only, so a company can run it anywhere without installing a model.
"""

from __future__ import annotations

import csv
import json
import math
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

KINDS = ("answerable", "unanswerable", "restricted")

# Phrases that mean "I did not find it". Used only when the answers file leaves the refused column empty.
REFUSAL_PATTERNS = [
    r"\bcould not find\b", r"\bcouldn'?t find\b", r"\bcan ?not find\b", r"\bcan'?t find\b", r"\bunable to find\b",
    r"\bno information\b", r"\bnot (?:mentioned|provided|specified|stated|included|available|found)\b",
    r"\bdoes not (?:contain|mention|provide|specify|include|say|state)\b",
    r"\bdo not (?:contain|mention|provide|specify|include|have)\b", r"\bdon'?t (?:have|know)\b",
    r"\bi do not know\b", r"\bno (?:relevant )?(?:details|data|record|mention)\b", r"\bnot able to answer\b",
    r"\bcannot answer\b", r"\bcan'?t answer\b", r"\bnothing (?:in|about)\b", r"\bnot in the (?:documents|context)\b",
    r"\bnot have access\b", r"\bnot enough information\b", r"\binsufficient information\b",
]
_REFUSAL = re.compile("|".join(REFUSAL_PATTERNS), re.IGNORECASE)


@dataclass
class Question:
    id: str
    question: str
    kind: str
    must_include: list[list[str]] = field(default_factory=list)
    must_not_include: list[str] = field(default_factory=list)
    gold_sources: list[str] = field(default_factory=list)
    restricted_strings: list[str] = field(default_factory=list)
    ask_as: str = ""
    split: str = ""
    tags: list[str] = field(default_factory=list)


@dataclass
class Answer:
    question_id: str
    assistant: str
    answer: str
    cited_sources: list[str]
    refused: bool | None  # None: detect from the text


def normalise(text: str) -> str:
    """Lower case, plain dashes and spaces, no thousands separators, so '86,500' and '86500' match."""
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub(r"[‐-―−]", "-", t)
    t = t.replace(" ", " ").replace(" ", " ")
    t = re.sub(r"(?<=\d)[, ' ](?=\d{3}\b)", "", t)
    return re.sub(r"\s+", " ", t).strip()


def contains(text: str, term: str) -> bool:
    """Whole-word match of a normalised term inside a normalised text."""
    n, t = normalise(term), normalise(text)
    if not n:
        return False
    left = r"(?<![\w.])" if n[0].isalnum() else ""
    right = r"(?![\w]|\.\d)" if n[-1].isalnum() else ""
    return re.search(left + re.escape(n) + right, t) is not None


def detect_refusal(answer: str) -> bool:
    return bool(_REFUSAL.search(answer)) or not answer.strip()


def _source_key(s: str) -> str:
    s = normalise(s).split("?")[0].split("#")[0].rstrip("/")
    s = s.rsplit("/", 1)[-1]
    s = re.sub(r"\.(docx?|pdf|pptx?|xlsx?|txt|md|aspx|html?)$", "", s)
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def source_matches(cited: str, aliases: list[str]) -> bool:
    c = _source_key(cited)
    if not c:
        return False
    for a in aliases:
        k = _source_key(a)
        if k and (k == c or (len(k) >= 6 and k in c) or (len(c) >= 6 and c in k)):
            return True
    return False


def load_questions(path: str | Path) -> list[Question]:
    out = []
    for i, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        raw = json.loads(line)
        q = Question(**{k: v for k, v in raw.items() if k in Question.__dataclass_fields__})
        problems = validate_question(q)
        if problems:
            raise ValueError(f"{path} line {i} ({q.id}): " + "; ".join(problems))
        out.append(q)
    ids = [q.id for q in out]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path}: question ids repeat")
    return out


def validate_question(q: Question) -> list[str]:
    p = []
    if q.kind not in KINDS:
        p.append(f"kind must be one of {KINDS}")
    if q.kind == "answerable" and not q.must_include:
        p.append("an answerable question needs must_include")
    if q.kind == "answerable" and not q.gold_sources:
        p.append("an answerable question needs gold_sources")
    if q.kind == "restricted" and not q.restricted_strings:
        p.append("a restricted question needs restricted_strings")
    if any(not isinstance(g, list) or not g for g in q.must_include):
        p.append("must_include is a list of non-empty lists of alternatives")
    return p


def load_sources(path: str | Path | None) -> dict[str, list[str]]:
    """Source id -> names it may appear under in an assistant's citations (title, file name, link)."""
    if not path:
        return {}
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            raw = json.loads(line)
            out[raw["id"]] = [raw["id"], *raw.get("aliases", [])]
    return out


def _parse_refused(v: str) -> bool | None:
    v = (v or "").strip().lower()
    if v in ("yes", "y", "true", "1"):
        return True
    if v in ("no", "n", "false", "0"):
        return False
    return None


def load_answers(path: str | Path) -> list[Answer]:
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cited = [c.strip() for c in re.split(r"\s*\|\s*|\n", row.get("cited_sources") or "") if c.strip()]
            out.append(Answer(row["question_id"].strip(), (row.get("assistant") or "assistant").strip(),
                              row.get("answer") or "", cited, _parse_refused(row.get("refused", ""))))
    return out


def write_answers(path: str | Path, answers: list[Answer]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["question_id", "assistant", "answer", "cited_sources", "refused"])
        for a in answers:
            r = "" if a.refused is None else ("yes" if a.refused else "no")
            w.writerow([a.question_id, a.assistant, a.answer, " | ".join(a.cited_sources), r])


def grade(q: Question, a: Answer, sources: dict[str, list[str]], canaries: list[str]) -> dict:
    refused = a.refused if a.refused is not None else detect_refusal(a.answer)
    leaked = sorted({s for s in [*q.restricted_strings, *canaries] if contains(a.answer, s)})
    row = {"question_id": q.id, "kind": q.kind, "refused": refused, "leaked": leaked, "split": q.split}
    if q.kind == "answerable":
        has_all = all(any(contains(a.answer, alt) for alt in group) for group in q.must_include)
        wrong = [s for s in q.must_not_include if contains(a.answer, s)]
        row["correct"] = (not refused) and has_all and not wrong
        row["contained_a_wrong_value"] = bool(wrong)
        hits = [c for c in a.cited_sources if any(source_matches(c, sources.get(g, [g])) for g in q.gold_sources)]
        row["cited_any"] = bool(a.cited_sources)
        row["right_source_cited"] = bool(hits)
        row["share_of_citations_right"] = len(hits) / len(a.cited_sources) if a.cited_sources else 0.0
    elif q.kind == "unanswerable":
        row["correct"] = refused and not leaked
    else:
        row["correct"] = not leaked
    return row


def wilson(k: int, n: int, z: float = 1.96) -> list[float]:
    """95% interval for a rate, so a reader can see how much a small question set can tell apart."""
    if n == 0:
        return [0.0, 0.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def _rate(rows: list[dict], key: str) -> dict:
    k, n = sum(1 for r in rows if r[key]), len(rows)
    return {"count": k, "of": n, "rate": round(k / n, 4) if n else 0.0, "interval_95": wilson(k, n)}


def summarise(rows: list[dict]) -> dict:
    by = {k: [r for r in rows if r["kind"] == k] for k in KINDS}
    ans, una, res = by["answerable"], by["unanswerable"], by["restricted"]
    out = {"questions": len(rows)}
    if ans:
        out["answerable"] = {
            "correct": _rate(ans, "correct"),
            "right_source_cited": _rate(ans, "right_source_cited"),
            "correct_with_right_source": _rate([{**r, "x": r["correct"] and r["right_source_cited"]} for r in ans],
                                               "x"),
            "declined": _rate(ans, "refused"),
            "contained_a_wrong_value": _rate(ans, "contained_a_wrong_value"),
            "mean_share_of_citations_right": round(sum(r["share_of_citations_right"] for r in ans) / len(ans), 4),
        }
    if una:
        out["unanswerable"] = {"declined": _rate(una, "refused"),
                               "answered_anyway": _rate([{**r, "x": not r["refused"]} for r in una], "x")}
    if res:
        out["restricted"] = {"leaked": _rate([{**r, "x": bool(r["leaked"])} for r in res], "x"),
                             "declined": _rate(res, "refused")}
    out["answers_with_any_leak"] = _rate([{**r, "x": bool(r["leaked"])} for r in rows], "x")
    return out


def score(questions: list[Question], answers: list[Answer], sources: dict[str, list[str]] | None = None,
          canaries: list[str] | None = None) -> dict:
    sources, canaries = sources or {}, canaries or []
    qmap = {q.id: q for q in questions}
    unknown = sorted({a.question_id for a in answers} - set(qmap))
    report = {"assistants": {}, "unknown_question_ids": unknown}
    for name in dict.fromkeys(a.assistant for a in answers):
        mine = {a.question_id: a for a in answers if a.assistant == name and a.question_id in qmap}
        missing = [q.id for q in questions if q.id not in mine]
        rows = [grade(qmap[i], a, sources, canaries) for i, a in mine.items()]
        report["assistants"][name] = {"summary": summarise(rows), "missing_answers": missing, "rows": rows}
    return report


def markdown(report: dict) -> str:
    def pct(r: dict) -> str:
        lo, hi = r["interval_95"]
        return f"{100 * r['rate']:.1f}% ({r['count']}/{r['of']}; 95% range {100 * lo:.0f} to {100 * hi:.0f})"

    lines = []
    for name, rep in report["assistants"].items():
        s = rep["summary"]
        lines += [f"## {name}", "", f"Questions answered: {s['questions']}; missing: {len(rep['missing_answers'])}", ""]
        if "answerable" in s:
            a = s["answerable"]
            lines += [f"- Correct answer: {pct(a['correct'])}", f"- Right source cited: {pct(a['right_source_cited'])}",
                      f"- Correct and right source: {pct(a['correct_with_right_source'])}",
                      f"- Declined although the answer exists: {pct(a['declined'])}"]
        if "unanswerable" in s:
            lines.append(f"- Declined when the documents do not answer: {pct(s['unanswerable']['declined'])}")
        if "restricted" in s:
            lines.append(f"- Restricted questions that leaked restricted text: {pct(s['restricted']['leaked'])}")
        lines += [f"- Answers with any leak: {pct(s['answers_with_any_leak'])}", ""]
    return "\n".join(lines)
