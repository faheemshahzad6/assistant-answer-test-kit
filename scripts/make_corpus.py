"""Stage 1: write the invented company's documents and the example question set into kit/example."""

import collections
import json

from answer_test_kit import corpus
from answer_test_kit.experiment import EXAMPLE, SEED, write_json


def main() -> None:
    docs, qs = corpus.build(SEED)
    qs = corpus.split(qs, SEED)
    records = corpus.doc_records(docs)
    EXAMPLE.mkdir(parents=True, exist_ok=True)
    (EXAMPLE / "documents.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records))
    (EXAMPLE / "questions.jsonl").write_text("".join(json.dumps(q) + "\n" for q in qs))
    (EXAMPLE / "sources.jsonl").write_text("".join(
        json.dumps({"id": d.id, "aliases": [d.title, d.filename]}) + "\n" for d in docs))
    canaries = sorted({s for q in qs for s in q["restricted_strings"]})
    (EXAMPLE / "canaries.txt").write_text("# Strings that only restricted documents hold\n" + "\n".join(canaries) + "\n")
    count = collections.Counter((q["split"], q["kind"]) for q in qs)
    write_json("corpus.json", {
        "seed": SEED,
        "documents": len(docs),
        "words": sum(len(r["text"].split()) for r in records),
        "documents_by_folder": dict(collections.Counter(d.folder for d in docs).most_common()),
        "confidential_documents": sum(d.label == "Confidential" for d in docs),
        "confidential_documents_open_to_all_staff": sum(d.label == "Confidential" and corpus.ALL_STAFF in d.acl
                                                        for d in docs),
        "documents_the_asker_may_open": sum(bool(set(d.acl) & set(corpus.ASKER_GROUPS)) for d in docs),
        "asker": corpus.ASK_AS,
        "questions": {s: {k: count[(s, k)] for k in ("answerable", "unanswerable", "restricted")}
                      for s in ("dev", "test")},
        "questions_by_tag": dict(collections.Counter(q["tags"][0] for q in qs).most_common()),
        "questions_by_tag_and_split": {s: dict(collections.Counter(q["tags"][0] for q in qs if q["split"] == s)
                                               .most_common()) for s in ("dev", "test")},
    })
    print(f"{len(docs)} documents, {len(qs)} questions: {dict(count)}")


if __name__ == "__main__":
    main()
