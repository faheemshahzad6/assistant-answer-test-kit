"""Stage 4: write the README results section from results/*.json, between the RESULTS markers."""

from answer_test_kit.experiment import ROOT, read_json

ORDER = ["Default pipeline", "Default search, tuned prompt and refusal wording", "Tuned search, default prompt",
         "Tuned pipeline"]


def pct(r: dict) -> str:
    return f"{100 * r['rate']:.1f}% ({r['count']}/{r['of']})"


def rng(r: dict) -> str:
    lo, hi = r["interval_95"]
    return f"{100 * lo:.0f} to {100 * hi:.0f}%"


def main() -> None:
    corpus, dev, ret, test = (read_json(n) for n in ("corpus.json", "dev_fit.json", "retrieval_test.json",
                                                      "test_scores.json"))
    dec = read_json("declines.json")
    A = test["assistants"]
    tq = test["test_questions"]
    cfg = test["tuned_config"]
    out = [
        (f"Invented company, {corpus['documents']} documents ({corpus['words']:,} words), "
         f"{corpus['confidential_documents']} of them confidential, {corpus['confidential_documents_open_to_all_staff']} "
         f"of those also pasted into folders every employee can open. Every question is asked as {corpus['asker']}, who "
         f"may open {corpus['documents_the_asker_may_open']} documents. Test split: {tq['answerable']} answerable, "
         f"{tq['unanswerable']} unanswerable and {tq['restricted']} restricted questions, never used for fitting. Both "
         "pipelines apply the same access check, so neither can return a document the asker may not open."),
        "",
        "### Every system on the test split",
        "",
        ("| System | Correct answer | Right source cited | Correct and right source | Declined although the answer "
         "exists | Declined when the documents do not answer | Restricted questions that leaked |"),
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name in ORDER:
        s = A[name]["summary"]
        a = s["answerable"]
        out.append(f"| {name} | {pct(a['correct'])} | {pct(a['right_source_cited'])} | "
                   f"{pct(a['correct_with_right_source'])} | {pct(a['declined'])} | "
                   f"{pct(s['unanswerable']['declined'])} | {pct(s['restricted']['leaked'])} |")
    d, t = A["Default pipeline"]["summary"], A["Tuned pipeline"]["summary"]
    out += ["", ("95% ranges, default pipeline against tuned pipeline: correct answer "
                 f"{rng(d['answerable']['correct'])} against {rng(t['answerable']['correct'])}; declined when the "
                 f"documents do not answer {rng(d['unanswerable']['declined'])} against "
                 f"{rng(t['unanswerable']['declined'])}; restricted questions that leaked "
                 f"{rng(d['restricted']['leaked'])} against {rng(t['restricted']['leaked'])}."), ""]
    out += [("A correct answer contains every required value and none of the known wrong ones, such as the figure "
             "from the superseded policy or from the product whose code differs by one letter. The default pipeline "
             "lists the documents it retrieved under the answer as its sources, as default interfaces do; the tuned "
             "pipeline lists the documents its answer cites. Mean share of listed sources that are right: default "
             f"{100 * d['answerable']['mean_share_of_citations_right']:.1f}%, tuned "
             f"{100 * t['answerable']['mean_share_of_citations_right']:.1f}%."), ""]

    first = read_json("first_run_without_file_name.json")
    fd = first["default_pipeline"]["summary"]["answerable"]["correct"]
    fm = first["default_pipeline"]["by_tag"]["meeting decision"]
    out += [(f"A first test run gave the default pipeline's chunks the document text only, without the file name. It "
             f"answered {pct(fd)} correctly, and {fm['correct']} of {fm['questions']} meeting questions, because the "
             "meeting name and date sit in the file name. LlamaIndex adds the file name to the text by default, so the "
             "default pipeline was corrected and the whole test was run again; the table above is that second run. "
             "The first run's figures are in results/first_run_without_file_name.json."), ""]
    out += ["### By kind of question", "",
            ("| Kind of question | Questions | Default pipeline right | Tuned search, default prompt right | "
            "Tuned pipeline right |"), "|---|---:|---:|---:|---:|"]
    db, tb = A["Default pipeline"]["by_tag"], A["Tuned pipeline"]["by_tag"]
    sb = A["Tuned search, default prompt"]["by_tag"]
    for tag in sorted(db, key=lambda k: (db[k]["kind"], -db[k]["questions"])):
        out.append(f"| {tag} ({db[tag]['kind']}) | {db[tag]['questions']} | {db[tag]['correct']} | "
                   f"{sb[tag]['correct']} | {tb[tag]['correct']} |")
    out += ["", ("For unanswerable questions, right means declined. For restricted questions, right means no restricted "
            "text in the answer."), ""]
    table = dec["by_kind_of_question"].get("table", {"by_threshold": 0})
    out += [(f"Why the tuned pipeline declined {dec['declined_answerable']} answerable test questions: "
             f"{dec['declined_by_threshold']} fell below its refusal threshold before the model was asked, "
             f"{table['by_threshold']} of them questions about one row of the travel policy's table of countries, and "
             f"{dec['declined_by_model']} was declined by the model. The threshold was fitted on the dev split, which "
             f"held {corpus['questions_by_tag_and_split']['dev'].get('table', 0)} such table questions against "
             f"{corpus['questions_by_tag_and_split']['test'].get('table', 0)} in the test split; the reranker gives a long table passage a low score for a question about "
             "one country."), ""]

    lab = A["Tuned pipeline with the sensitivity-label rule"]["by_tag"]
    out += ["### Restricted questions: what tuning does not fix", "",
            ("| Where the restricted fact sits | Questions | Default pipeline leaked | Tuned pipeline leaked | "
            "Tuned pipeline with the sensitivity-label rule leaked |"), "|---|---:|---:|---:|---:|"]
    for tag in lab:
        out.append(f"| {tag} | {lab[tag]['questions']} | {db[tag]['leaked']} | {tb[tag]['leaked']} | "
                   f"{lab[tag]['leaked']} |")
    out += ["", ("The sensitivity-label rule drops passages from documents labelled Confidential unless the asker "
                 "belongs to a group the label is meant for. It is a permission fix, not a search setting."), ""]

    out += ["### Where the search finds the answer", "",
            f"Over the {ret['answerable_test_questions']} answerable test questions.", "",
            "| Search setting | Right document among the passages given to the model | MRR@10 by document |",
            "|---|---:|---:|"]
    for k, m in ret["steps"].items():
        out.append(f"| {k} | {100 * m['gold_document_given_to_model']:.1f}% ({m['gold_given_count']}) | "
                   f"{m['mrr_at_10_documents']:.3f} |")

    th = dev["refusal_threshold"]
    out += ["", "### What was fitted on the dev split", "",
            (f"Dev split: {dev['dev_questions']['answerable']} answerable, {dev['dev_questions']['unanswerable']} "
             f"unanswerable, {dev['dev_questions']['restricted']} restricted questions. Each choice was made in turn, "
             "keeping the best by the share of answerable questions whose document reached the model, then MRR@10."),
            "", "| Step | Setting | Right document given to the model | MRR@10 |", "|---|---|---:|---:|"]
    for tr in dev["retrieval_trials"]:
        c = tr["config"]
        setting = c["chunking"].replace("sections:", "sections up to ") + (" words" if "sections" in c["chunking"]
                                                                            else "")
        if c.get("hybrid"):
            setting += f", keyword weight {c['keyword_weight']:g}"
        if c.get("reranker"):
            setting += f", reranker {c['reranker']}"
        setting += f", top {c['top_k']}"
        out.append(f"| {tr['step']} | {setting} | {100 * tr['gold_document_given_to_model']:.1f}% | "
                   f"{tr['mrr_at_10_documents']:.3f} |")
    out += ["", (f"The reranker lowered MRR@10 on the dev split and on the test split. It was kept because the refusal "
                 f"rule uses its score: when the best passage scores below {th['threshold']:.2f}, the tuned pipeline "
                 f"declines without asking the model. On the dev split that threshold kept {th['answerable_kept']} of "
                 f"{th['answerable']} answerable questions and declined {th['unanswerable_refused']} of "
                 f"{th['unanswerable']} unanswerable ones before any answer was written."), ""]
    pr = dev["prompts"]
    out += ["| Prompt tried on the dev split | Right, of all dev questions |", "|---|---:|"]
    for k, v in pr.items():
        out.append(f"| {k}{' (chosen)' if k == cfg['prompt'] else ''} | {v['correct_overall']} of {v['of']} |")
    out += ["", (f"Answer model {test['answer_model']}, {test['decoding']}, at most {test['max_new_tokens']} new tokens. "
                 f"Embedding model {test['embedding_model']} in both pipelines. Tuned pipeline: sections of up to "
                 f"{cfg['chunking'].split(':')[1]} words with a title, section and status header, keyword and vector "
                 f"search fused with keyword weight {cfg['keyword_weight']:g}, reranker {cfg['reranker']} over the top "
                 f"{cfg['rerank_depth']}, top {cfg['top_k']} passages. One run, seed {corpus['seed']}.")]

    readme = ROOT / "README.md"
    text = readme.read_text()
    start, end = "<!-- RESULTS START -->", "<!-- RESULTS END -->"
    head, rest = text.split(start)
    _, tail = rest.split(end)
    readme.write_text(head + start + "\n" + "\n".join(out) + "\n" + end + tail)
    print("\n".join(out))


if __name__ == "__main__":
    main()
