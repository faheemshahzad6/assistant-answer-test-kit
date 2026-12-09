"""Stage 2: fit the tuned pipeline on the dev split only. The test split is not read here.

Greedy, one choice at a time: chunk size, keyword weight, reranker, refusal threshold, then the prompt.
"""

import json
import sys

from answer_test_kit import experiment as ex
from answer_test_kit.kit import score as kit

TOP_K = 5  # fixed in advance; a larger k always finds more, so it is not fitted on hit rate


def better(a: dict, b: dict | None) -> bool:
    if b is None:
        return True
    return (a["gold_document_given_to_model"], a["mrr_at_10_documents"]) > (
        b["gold_document_given_to_model"], b["mrr_at_10_documents"])


def main() -> None:
    qs = [q for q in ex.read_jsonl(ex.EXAMPLE / "questions.jsonl") if q["split"] == "dev"]
    ans = [q for q in qs if q["kind"] == "answerable"]
    una = [q for q in qs if q["kind"] == "unanswerable"]
    lab = ex.Lab()
    trials = []

    def trial(step: str, cfg: dict) -> dict:
        m = ex.retrieval_metrics(lab, ans, cfg)
        trials.append({"step": step, "config": {k: v for k, v in cfg.items() if k != "prompt"}, **m})
        print(step, json.dumps(cfg), m, flush=True)
        return m

    trial("default pipeline", ex.DEFAULT_CFG)
    best, best_m = None, None
    for chunking in ("sections:40", "sections:80", "sections:200"):
        cfg = {"chunking": chunking, "hybrid": False, "reranker": None, "top_k": TOP_K, "prompt": "cite_current"}
        m = trial("chunk size", cfg)
        if better(m, best_m):
            best, best_m = cfg, m
    base_m = best_m
    for w in (0.5, 1.0, 2.0):
        cfg = {**best, "hybrid": True, "keyword_weight": w}
        m = trial("keyword weight", cfg)
        if better(m, best_m):
            best, best_m = cfg, m
    if best_m is base_m:
        best = {**best, "hybrid": True, "keyword_weight": 1.0}  # kept in the design even if it does not add here
    after_hybrid = best
    best_m = None
    for name in ex.RERANKERS:
        cfg = {**after_hybrid, "reranker": name, "rerank_depth": 30}
        m = trial("reranker", cfg)
        if better(m, best_m):
            best, best_m = cfg, m

    # Refusal threshold on the best reranker score: balanced accuracy over answerable and unanswerable dev questions.
    s_ans = [lab.retrieve(q["question"], best).top_score for q in ans]
    s_una = [lab.retrieve(q["question"], best).top_score for q in una]
    cands = sorted(set(s_ans + s_una))
    def bal(t):
        return (sum(s >= t for s in s_ans) / len(s_ans) + sum(s < t for s in s_una) / len(s_una)) / 2
    t_best = max(cands, key=lambda t: (round(bal(t), 6), -t))
    best = {**best, "refusal_threshold": round(t_best - 1e-6, 6)}
    threshold = {"threshold": best["refusal_threshold"], "balanced_accuracy": round(bal(t_best), 4),
                 "answerable_kept": sum(s >= t_best for s in s_ans), "answerable": len(s_ans),
                 "unanswerable_refused": sum(s < t_best for s in s_una), "unanswerable": len(s_una)}
    print("threshold", threshold, flush=True)

    # The prompt: the two candidates, each answering every dev question, graded by the kit.
    prompts = {}
    if "--no-generate" not in sys.argv:
        questions = ex.to_questions(qs)
        for name in ("cite_current", "cite_plain"):
            cfg = {**best, "prompt": name}
            answers, secs = ex.run_answers(lab, qs, cfg, name)
            rep = kit.score(questions, answers)["assistants"][name]
            rows = rep["rows"]
            prompts[name] = {"summary": rep["summary"], "correct_overall": sum(r["correct"] for r in rows),
                             "of": len(rows), "seconds": round(secs, 1)}
            print(name, prompts[name]["correct_overall"], "/", len(rows), round(secs), "s", flush=True)
        best["prompt"] = max(prompts, key=lambda n: prompts[n]["correct_overall"])
    ex.write_json("dev_fit.json", {"dev_questions": {"answerable": len(ans), "unanswerable": len(una),
                                                     "restricted": len(qs) - len(ans) - len(una)},
                                   "retrieval_trials": trials, "refusal_threshold": threshold,
                                   "prompts": prompts, "chosen": best})
    ex.WORK.mkdir(exist_ok=True)
    (ex.WORK / "tuned_config.json").write_text(json.dumps(best, indent=2))
    print("chosen", best)


if __name__ == "__main__":
    main()
