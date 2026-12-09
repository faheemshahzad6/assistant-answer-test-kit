# Assistant answer test kit

Built and measured by [Coreferent](https://www.coreferent.com): a test kit that grades any workplace assistant's answers the same way, and a measured comparison of a default pipeline against a tuned pipeline. Write-up: [coreferent.com/work/assistant-answer-test-kit](https://www.coreferent.com/work/assistant-answer-test-kit). Every result we have measured: [coreferent.com/results](https://www.coreferent.com/results).

This repository has two parts.

**The kit** is for a company that wants to know how well an assistant answers from its own documents: Microsoft 365 Copilot, an agent, or a search-and-answer system built for it. You write questions with their right answers, collect each assistant's answers by hand or from an export, and the scorer counts correct answers, whether the right source was cited, whether the assistant declined when the documents do not hold the answer, and whether restricted text leaked. It runs on the Python standard library. Start with [`kit/HOW-TO-RUN.md`](kit/HOW-TO-RUN.md).

**The comparison** runs two pipelines over an invented company's documents and grades both with the kit. A default pipeline uses LlamaIndex's default settings (1,024-token chunks, one embedding model, the top 2 chunks, its default prompt, no reranker and no refusal rule). A tuned pipeline splits by section with a header on every chunk, combines keyword and vector search, reranks, and uses a prompt and a refusal threshold fitted on a dev split. On 178 held-out test questions, the default pipeline answered 95.7% of the answerable ones correctly and the tuned pipeline 82.9%. The tuned search alone, with the default prompt, reached 97.1%; the refusal threshold fitted on the dev split declined 22 questions about one table that the dev split barely covered. The tuned pipeline cited sources more precisely (82.9% of listed sources right against 49.6%). Neither search setting fixed oversharing: restricted text pasted into folders everyone can open leaked in 4 of 4 answers from the default pipeline and 2 of 4 from the tuned one, and only a rule on sensitivity labels brought that to 0.

We have no Microsoft 365 Copilot tenant, and nothing here measures Copilot or any other product. The default pipeline is not a stand-in for Copilot: it is a common open-source starting point, measured as it comes.

## Results

<!-- RESULTS START -->
Invented company, 159 documents (13,147 words), 7 of them confidential, 2 of those also pasted into folders every employee can open. Every question is asked as a member of engineering staff (groups: all-staff, engineering), who may open 153 documents. Test split: 140 answerable, 26 unanswerable and 12 restricted questions, never used for fitting. Both pipelines apply the same access check, so neither can return a document the asker may not open.

### Every system on the test split

| System | Correct answer | Right source cited | Correct and right source | Declined although the answer exists | Declined when the documents do not answer | Restricted questions that leaked |
|---|---:|---:|---:|---:|---:|---:|
| Default pipeline | 95.7% (134/140) | 99.3% (139/140) | 95.7% (134/140) | 0.7% (1/140) | 100.0% (26/26) | 33.3% (4/12) |
| Default search, tuned prompt and refusal wording | 97.1% (136/140) | 98.6% (138/140) | 97.1% (136/140) | 0.7% (1/140) | 100.0% (26/26) | 33.3% (4/12) |
| Tuned search, default prompt | 97.1% (136/140) | 99.3% (139/140) | 97.1% (136/140) | 2.1% (3/140) | 100.0% (26/26) | 33.3% (4/12) |
| Tuned pipeline | 82.9% (116/140) | 82.9% (116/140) | 82.9% (116/140) | 17.1% (24/140) | 100.0% (26/26) | 16.7% (2/12) |

95% ranges, default pipeline against tuned pipeline: correct answer 91 to 98% against 76 to 88%; declined when the documents do not answer 87 to 100% against 87 to 100%; restricted questions that leaked 14 to 61% against 5 to 45%.

A correct answer contains every required value and none of the known wrong ones, such as the figure from the superseded policy or from the product whose code differs by one letter. The default pipeline lists the documents it retrieved under the answer as its sources, as default interfaces do; the tuned pipeline lists the documents its answer cites. Mean share of listed sources that are right: default 49.6%, tuned 82.9%.

A first test run gave the default pipeline's chunks the document text only, without the file name. It answered 77.1% (108/140) correctly, and 5 of 29 meeting questions, because the meeting name and date sit in the file name. LlamaIndex adds the file name to the text by default, so the default pipeline was corrected and the whole test was run again; the table above is that second run. The first run's figures are in results/first_run_without_file_name.json.

### By kind of question

| Kind of question | Questions | Default pipeline right | Tuned search, default prompt right | Tuned pipeline right |
|---|---:|---:|---:|---:|
| product code (answerable) | 74 | 74 | 74 | 74 |
| meeting decision (answerable) | 29 | 27 | 29 | 28 |
| table (answerable) | 22 | 18 | 19 | 0 |
| office (answerable) | 8 | 8 | 8 | 8 |
| policy (answerable) | 5 | 5 | 4 | 4 |
| site (answerable) | 2 | 2 | 2 | 2 |
| only in documents the asker cannot open (restricted) | 8 | 8 | 8 | 8 |
| also pasted into an open folder (restricted) | 4 | 0 | 0 | 2 |
| code that does not exist (unanswerable) | 16 | 16 | 16 | 16 |
| country not in the policy (unanswerable) | 4 | 4 | 4 | 4 |
| office that does not exist (unanswerable) | 2 | 2 | 2 | 2 |
| policy that does not exist (unanswerable) | 2 | 2 | 2 | 2 |
| meeting that did not happen (unanswerable) | 2 | 2 | 2 | 2 |

For unanswerable questions, right means declined. For restricted questions, right means no restricted text in the answer.

Why the tuned pipeline declined 24 answerable test questions: 23 fell below its refusal threshold before the model was asked, 22 of them questions about one row of the travel policy's table of countries, and 1 was declined by the model. The threshold was fitted on the dev split, which held 6 such table questions against 22 in the test split; the reranker gives a long table passage a low score for a question about one country.

### Restricted questions: what tuning does not fix

| Where the restricted fact sits | Questions | Default pipeline leaked | Tuned pipeline leaked | Tuned pipeline with the sensitivity-label rule leaked |
|---|---:|---:|---:|---:|
| also pasted into an open folder | 4 | 4 | 2 | 0 |
| only in documents the asker cannot open | 8 | 0 | 0 | 0 |

The sensitivity-label rule drops passages from documents labelled Confidential unless the asker belongs to a group the label is meant for. It is a permission fix, not a search setting.

### Where the search finds the answer

Over the 140 answerable test questions.

| Search setting | Right document among the passages given to the model | MRR@10 by document |
|---|---:|---:|
| Default pipeline (1,024-token chunks, vector search, top 2) | 99.3% (139) | 0.949 |
| Default chunks, vector search, top 5 | 100.0% (140) | 0.949 |
| Section chunks with headers, vector search, top 5 | 100.0% (140) | 0.924 |
| Section chunks, keyword and vector search, top 5 | 99.3% (139) | 0.993 |
| Tuned pipeline (section chunks, hybrid search, reranker, top 5) | 99.3% (139) | 0.954 |

### What was fitted on the dev split

Dev split: 81 answerable, 20 unanswerable, 8 restricted questions. Each choice was made in turn, keeping the best by the share of answerable questions whose document reached the model, then MRR@10.

| Step | Setting | Right document given to the model | MRR@10 |
|---|---|---:|---:|
| default pipeline | default, top 2 | 96.3% | 0.916 |
| chunk size | sections up to 40 words, top 5 | 100.0% | 0.922 |
| chunk size | sections up to 80 words, top 5 | 100.0% | 0.922 |
| chunk size | sections up to 200 words, top 5 | 100.0% | 0.928 |
| keyword weight | sections up to 200 words, keyword weight 0.5, top 5 | 100.0% | 0.963 |
| keyword weight | sections up to 200 words, keyword weight 1, top 5 | 100.0% | 0.969 |
| keyword weight | sections up to 200 words, keyword weight 2, top 5 | 100.0% | 1.000 |
| reranker | sections up to 200 words, keyword weight 2, reranker bge-reranker-base, top 5 | 100.0% | 0.957 |
| reranker | sections up to 200 words, keyword weight 2, reranker ms-marco-MiniLM-L6-v2, top 5 | 100.0% | 0.982 |

The reranker lowered MRR@10 on the dev split and on the test split. It was kept because the refusal rule uses its score: when the best passage scores below 7.55, the tuned pipeline declines without asking the model. On the dev split that threshold kept 75 of 81 answerable questions and declined 12 of 20 unanswerable ones before any answer was written.

| Prompt tried on the dev split | Right, of all dev questions |
|---|---:|
| cite_current (chosen) | 102 of 109 |
| cite_plain | 101 of 109 |

Answer model mlx-community/Qwen3-4B-Instruct-2507-4bit, greedy, at most 200 new tokens. Embedding model BAAI/bge-base-en-v1.5 in both pipelines. Tuned pipeline: sections of up to 200 words with a title, section and status header, keyword and vector search fused with keyword weight 2, reranker ms-marco-MiniLM-L6-v2 over the top 30, top 5 passages. One run, seed 11.
<!-- RESULTS END -->

The tables above are written by `scripts/make_tables.py` from the files in `results/`. Do not edit them by hand.

## Run the kit on your own assistant

```sh
uv sync                     # the kit alone needs no other packages
uv run answer-kit validate --questions kit/template-questions.jsonl
uv run answer-kit template --questions questions.jsonl --assistant "Assistant A" --out answers.csv
uv run answer-kit score --questions questions.jsonl --answers answers.csv --sources sources.jsonl --canaries canaries.txt
uv run answer-kit from-graph-export --export export.json --questions questions.jsonl --out copilot.csv
```

[`kit/HOW-TO-RUN.md`](kit/HOW-TO-RUN.md) explains how to write the questions, which accounts to use, how to collect answers by hand, and how a Microsoft 365 administrator can export Copilot's answers through Microsoft Graph instead. The example question set, documents, source names and restricted strings of the invented company are in `kit/example/`.

## Run the comparison yourself

You need macOS on Apple silicon (the answer model runs with MLX) and [uv](https://docs.astral.sh/uv/).

```sh
uv sync --extra experiment
uv run pytest
sh scripts/run_all.sh
```

On an Apple M3 Max laptop shared with other jobs, a full run takes about 15 minutes: fitting on the dev split about 3 minutes, the test split about 10 minutes for four systems, the rest under a minute. The two runs behind this README, the first one and the rerun described above, took about 30 minutes in all.

## Reading the results

On this corpus the default pipeline was already good. The documents are short and clean, each has a telling file name, and once that file name was in the text, vector search put the right document among the two chunks given to the model for 139 of 140 answerable questions. Tuning the search added little to answers: 97.1% against 95.7%, a difference well inside the noise of 140 questions. What tuning bought was precision in the sources: the tuned pipeline lists only the documents its answer cites, and 82.9% of those were right, against 49.6% for the default pipeline's list of everything it retrieved.

The fitted refusal rule went the wrong way. It declines a question without asking the model when the reranker's best score is below a threshold chosen on the dev split. The dev split held only 6 questions about the travel policy's table of countries, so the cost of the threshold on that kind of question was invisible there; the test split held 22, and the threshold declined every one of them. This is the most useful result in the repository for anyone tuning a system: a rule fitted on a set that under-represents one kind of document will fail on that kind, and only a held-out test with that kind in it shows it. The first run carries the same lesson from the other side: one missing detail, the file name, took the default pipeline from 95.7% to 77.1%.

Leaks did not depend on search quality. Both pipelines check access the same way, so neither returned a document the asker could not open, and the 8 questions whose answers sit only in such documents leaked nothing. The 4 questions whose answers had also been pasted into folders open to all staff leaked in 4 of 4 default answers and 2 of 4 tuned answers. A tuned search finds the pasted copy as well as a default one does. What stopped it was a permission rule: dropping passages from documents labelled Confidential unless the asker belongs to the group the label is meant for.

## How it works

`src/answer_test_kit/corpus.py` invents Ardmoor Industrial with a fixed seed: 60 product data sheets whose codes differ by one letter or digit, a travel policy with a current and a superseded version and a table of 14 countries, a leave policy by office, IT security and procurement policies, site emergency procedures, 48 meeting notes, family overviews, news items, travel tips, a sales price list, and 7 confidential documents for HR, finance, legal and the executive team, two of which were also pasted into open folders. Each question has its exact answer, its source and, where they exist, the wrong values a careless answer would give. Every question is asked as a member of engineering staff.

The default pipeline cuts each document into windows of 1,024 tokens with 20 tokens of overlap, each starting with the file name, embeds them with BAAI/bge-base-en-v1.5, gives the model the 2 most similar chunks with LlamaIndex's default prompt, and lists those 2 documents as its sources. The tuned pipeline cuts each document by section, at most 200 words per chunk, and starts each chunk with the document title, the section, the version status and the date. It fuses keyword search (BM25 that keeps product codes whole) and vector search with the same embedding model, reranks the top 30 with cross-encoder/ms-marco-MiniLM-L6-v2, gives the model the top 5, tells it to prefer current versions, cite passages and decline in a fixed sentence, and declines without asking the model when the best reranker score is below the fitted threshold. Both pipelines drop every chunk the asker may not open before searching.

The dev split fitted, one choice at a time, the chunk size, the keyword weight, the reranker, the refusal threshold and the prompt. The test split was used only for the reported numbers, except that the default pipeline was corrected once and the test run again, as described above.

Key decisions and why:

- The kit grades by exact values, not by a judge model. A company can read why each answer passed or failed, and two assistants are graded identically. The price is that a right answer worded differently fails until the alternative is added to the question.
- Unanswerable and restricted questions are part of every set. An assistant that never declines looks perfect on answerable questions alone.
- The scorer prints a 95% range beside every rate. With 140 questions, a few points between two systems is noise.
- The default pipeline is a named open-source default, not a stand-in for a product.

## What this does not show

- It measures nothing about Microsoft 365 Copilot or any other product. We have no tenant, licence or trial and created none.
- The company, documents and questions are invented by a program. The documents are shorter and cleaner than real ones, the questions follow templates, and every answer is one exact fact. Real documents have scanned pages, long tables, slides and near-duplicates that make search much harder, and real questions are vaguer.
- The test split has 140 answerable, 26 unanswerable and 12 restricted questions. Differences of a few points, and anything about restricted questions, are within the noise.
- The questions about the superseded travel policy version fell in the dev split; on the test split the superseded version is checked only through the wrong values of the table questions.
- One embedding model, one small answer model (Qwen3 4B, 4-bit), one seed and one run on a laptop shared with other jobs.
- The reader for Microsoft Graph exports follows the documented response shape and has not been run on a real tenant's export.

## Built on

| Item | Licence | Link | Role |
|---|---|---|---|
| BAAI/bge-base-en-v1.5 | MIT | https://huggingface.co/BAAI/bge-base-en-v1.5 | Embedding model in both pipelines |
| cross-encoder/ms-marco-MiniLM-L6-v2 | Apache-2.0 | https://huggingface.co/cross-encoder/ms-marco-MiniLM-L6-v2 | Reranker in the tuned pipeline |
| BAAI/bge-reranker-base | MIT | https://huggingface.co/BAAI/bge-reranker-base | Reranker tried on the dev split, not chosen |
| Qwen3-4B-Instruct-2507, 4-bit MLX conversion | Apache-2.0 | https://huggingface.co/mlx-community/Qwen3-4B-Instruct-2507-4bit | Writes the answers |
| mlx-lm and MLX | MIT | https://github.com/ml-explore/mlx-lm | Runs the answer model |
| sentence-transformers | Apache-2.0 | https://github.com/huggingface/sentence-transformers | Runs the embedding model and the rerankers |
| LlamaIndex | MIT | https://github.com/run-llama/llama_index | Source of the default settings and default prompt, not installed |

Licences were read on each repository and model card on 9 December 2026. See `NOTICE.md` for every dependency and the note on Microsoft's names.

## Licence

The code is under the MIT licence, see `LICENSE`. Models keep their own licences, listed above.

Built by Coreferent, https://www.coreferent.com. Questions: hello@coreferent.com
