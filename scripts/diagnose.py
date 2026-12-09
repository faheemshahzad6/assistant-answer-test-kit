"""Stage 4: why the tuned pipeline declined answerable test questions: its refusal threshold, or the model."""

import json

from answer_test_kit import experiment as ex


def main() -> None:
    qs = {q["id"]: q for q in ex.read_jsonl(ex.EXAMPLE / "questions.jsonl") if q["split"] == "test"}
    tuned = json.loads((ex.WORK / "tuned_config.json").read_text())
    rows = ex.read_json("test_scores.json")["assistants"]["Tuned pipeline"]["rows"]
    lab = ex.Lab()
    declined = [r for r in rows if r["kind"] == "answerable" and r["refused"]]
    by_threshold, by_model, tags = 0, 0, {}
    scores = []
    for r in declined:
        q = qs[r["question_id"]]
        top = lab.retrieve(q["question"], tuned).top_score
        below = top < tuned["refusal_threshold"]
        by_threshold += below
        by_model += not below
        t = tags.setdefault(q["tags"][0], {"by_threshold": 0, "by_model": 0})
        t["by_threshold" if below else "by_model"] += 1
        scores.append(round(top, 3))
    ans = [q for q in qs.values() if q["kind"] == "answerable"]
    below_all = sum(lab.retrieve(q["question"], tuned).top_score < tuned["refusal_threshold"] for q in ans)
    ex.write_json("declines.json", {
        "refusal_threshold": tuned["refusal_threshold"],
        "answerable_test_questions": len(ans),
        "answerable_below_threshold": below_all,
        "declined_answerable": len(declined),
        "declined_by_threshold": by_threshold,
        "declined_by_model": by_model,
        "by_kind_of_question": tags,
        "top_scores_of_declined": sorted(scores),
    })
    print(json.dumps(ex.read_json("declines.json"), indent=1))


if __name__ == "__main__":
    main()
