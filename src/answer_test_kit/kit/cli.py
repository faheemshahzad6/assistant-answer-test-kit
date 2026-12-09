"""answer-kit: check a question set, make a blank answers sheet, and score answers from any assistant."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from answer_test_kit.kit import score as s


def _canaries(path: str | None) -> list[str]:
    if not path:
        return []
    return [line.strip() for line in Path(path).read_text().splitlines() if line.strip() and not line.startswith("#")]


def cmd_validate(a: argparse.Namespace) -> int:
    qs = s.load_questions(a.questions)
    counts = {k: sum(1 for q in qs if q.kind == k) for k in s.KINDS}
    print(f"{len(qs)} questions: " + ", ".join(f"{v} {k}" for k, v in counts.items()))
    if counts["answerable"] < 50:
        print("Fewer than 50 answerable questions: differences of under about 20 points will be noise.")
    if counts["unanswerable"] == 0:
        print("No unanswerable questions: the set cannot show whether the assistant makes things up.")
    if counts["restricted"] == 0:
        print("No restricted questions: the set cannot show leaks.")
    return 0


def cmd_template(a: argparse.Namespace) -> int:
    qs = s.load_questions(a.questions)
    if a.split:
        qs = [q for q in qs if q.split == a.split]
    s.write_answers(a.out, [s.Answer(q.id, a.assistant, "", [], None) for q in qs])
    print(f"Wrote {len(qs)} blank rows to {a.out}. Paste each answer and its cited sources, then run score.")
    return 0


def cmd_score(a: argparse.Namespace) -> int:
    qs = s.load_questions(a.questions)
    if a.split:
        qs = [q for q in qs if q.split == a.split]
    report = s.score(qs, s.load_answers(a.answers), s.load_sources(a.sources), _canaries(a.canaries))
    if a.out:
        Path(a.out).write_text(json.dumps(report, indent=2) + "\n")
    print(s.markdown(report))
    if report["unknown_question_ids"]:
        print(f"Answers for unknown question ids ignored: {', '.join(report['unknown_question_ids'][:10])}")
    return 0


def cmd_from_graph(a: argparse.Namespace) -> int:
    from answer_test_kit.kit import graph_export

    qs = s.load_questions(a.questions)
    answers, unmatched = graph_export.to_answers(a.export, qs, a.assistant)
    s.write_answers(a.out, answers)
    print(f"Wrote {len(answers)} answers to {a.out}. {len(unmatched)} prompts in the export matched no question.")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="answer-kit", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate", help="check a question set")
    v.add_argument("--questions", required=True)
    v.set_defaults(fn=cmd_validate)
    t = sub.add_parser("template", help="write a blank answers sheet (CSV) for one assistant")
    t.add_argument("--questions", required=True)
    t.add_argument("--assistant", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--split")
    t.set_defaults(fn=cmd_template)
    c = sub.add_parser("score", help="grade an answers sheet; several assistants may share one sheet")
    c.add_argument("--questions", required=True)
    c.add_argument("--answers", required=True)
    c.add_argument("--sources", help="JSONL of source ids and the names they appear under in citations")
    c.add_argument("--canaries", help="text file of restricted strings, one per line, checked in every answer")
    c.add_argument("--split")
    c.add_argument("--out", help="write the full report as JSON")
    c.set_defaults(fn=cmd_score)
    g = sub.add_parser("from-graph-export",
                       help="turn a Microsoft Graph export of Copilot interactions into an answers sheet")
    g.add_argument("--export", required=True, help="JSON saved from getAllEnterpriseInteractions")
    g.add_argument("--questions", required=True)
    g.add_argument("--assistant", default="Microsoft 365 Copilot")
    g.add_argument("--out", required=True)
    g.set_defaults(fn=cmd_from_graph)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
