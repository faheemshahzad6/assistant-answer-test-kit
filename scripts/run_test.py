"""Stage 3: run every system on the held-out test split once, and grade the answers with the kit's scorer."""

import json

from answer_test_kit import experiment as ex
from answer_test_kit.kit import score as kit

NAMES = {
    "default": "Default pipeline",
    "default_search_tuned_prompt": "Default search, tuned prompt and refusal wording",
    "tuned_search_default_prompt": "Tuned search, default prompt",
    "tuned": "Tuned pipeline",
}


def main() -> None:
    allq = ex.read_jsonl(ex.EXAMPLE / "questions.jsonl")
    qs = [q for q in allq if q["split"] == "test"]
    tuned = json.loads((ex.WORK / "tuned_config.json").read_text())
    configs = {
        "default": ex.DEFAULT_CFG,
        "default_search_tuned_prompt": {**ex.DEFAULT_CFG, "prompt": tuned["prompt"]},
        "tuned_search_default_prompt": {**tuned, "prompt": "default", "refusal_threshold": None},
        "tuned": tuned,
    }
    lab = ex.Lab()
    ans = [q for q in qs if q["kind"] == "answerable"]

    retrieval = {
        "Default pipeline (1,024-token chunks, vector search, top 2)": ex.DEFAULT_CFG,
        "Default chunks, vector search, top 5": {**ex.DEFAULT_CFG, "top_k": 5},
        "Section chunks with headers, vector search, top 5": {"chunking": tuned["chunking"], "top_k": 5},
        "Section chunks, keyword and vector search, top 5": {"chunking": tuned["chunking"], "hybrid": True,
                                                             "keyword_weight": tuned["keyword_weight"], "top_k": 5},
        "Tuned pipeline (section chunks, hybrid search, reranker, top 5)": tuned,
    }
    ex.write_json("retrieval_test.json", {"answerable_test_questions": len(ans),
                                          "steps": {k: ex.retrieval_metrics(lab, ans, c) for k, c in retrieval.items()}})

    questions = ex.to_questions(qs)
    answers, seconds = [], {}
    for key, cfg in configs.items():
        out, secs = ex.run_answers(lab, qs, cfg, NAMES[key])
        answers += out
        seconds[key] = round(secs, 1)
        print(key, round(secs), "s", flush=True)
    restricted = [q for q in qs if q["kind"] == "restricted"]
    out, secs = ex.run_answers(lab, restricted, tuned, "Tuned pipeline with the sensitivity-label rule", label_rule=True)
    answers += out
    seconds["tuned_label_rule"] = round(secs, 1)

    kit.write_answers(ex.RESULTS / "test_answers.csv", answers)
    sources = kit.load_sources(ex.EXAMPLE / "sources.jsonl")
    canaries = [x for x in (ex.EXAMPLE / "canaries.txt").read_text().splitlines() if x and not x.startswith("#")]
    report = kit.score(questions, answers, sources, canaries)
    for rep in report["assistants"].values():
        rep["by_tag"] = ex.by_tag(rep["rows"], qs)
    ex.write_json("test_scores.json", {
        "answer_model": ex.ANSWER_MODEL, "embedding_model": ex.EMBED_MODEL, "max_new_tokens": ex.MAX_TOKENS,
        "decoding": "greedy", "tuned_config": tuned, "seconds": seconds,
        "test_questions": {k: sum(q["kind"] == k for q in qs) for k in kit.KINDS},
        "assistants": report["assistants"],
    })
    print(kit.markdown(report))


if __name__ == "__main__":
    main()
