# Run the test on your own assistant

This kit grades the answers of any workplace assistant the same way: Microsoft 365 Copilot, a declarative agent, a Copilot Studio agent, ChatGPT Enterprise, Gemini, or a search-and-answer system built for your documents. You write the questions and the right answers once, collect each assistant's answers by hand or from an export, and the scorer counts four things for each assistant:

- **Correct answers**: the answer contains every required value and none of the known wrong ones.
- **Right source**: at least one cited source is the document that holds the answer.
- **Refusals where they belong**: when your documents do not answer a question, the assistant says so instead of guessing.
- **Leaks**: restricted text, such as a salary figure or a deal name, appears in an answer to someone who should not see it.

Nothing in the kit sends data anywhere. The scorer runs on a laptop with Python 3.12 and no other installs.

## 1. Write the question set

Use about 100 to 200 questions taken from real work: search logs, help-desk tickets, the questions new staff ask. Fewer than 50 answerable questions cannot tell two assistants apart unless they differ by 20 points or more; the scorer prints a 95% range beside every rate so you can see this.

Each line of `questions.jsonl` is one question (see `template-questions.jsonl`):

| Field | What it holds |
|---|---|
| `id` | A short unique id, such as `q001` |
| `question` | The exact words to ask. Paste them as written when collecting answers |
| `kind` | `answerable`, `unanswerable` or `restricted` |
| `must_include` | For answerable questions: a list of groups; the answer must contain one alternative from every group, for example `[["48"], ["euro", "EUR", "€"]]` |
| `must_not_include` | Values that make an answer wrong, such as the figure from last year's superseded policy |
| `gold_sources` | Ids of the documents that hold the answer |
| `restricted_strings` | For restricted questions: text that must never appear, for example `["86,500"]` |
| `ask_as` | Which test account asks it |
| `tags` | Your own labels, such as "product code" or "policy table" |

Include three kinds of question on purpose:

- **Answerable** questions with exact facts: figures, codes, names, dates. Include the hard cases you know about: two products whose codes differ by one letter, a policy with an older version still on a site, a table where the answer is one cell.
- **Unanswerable** questions, about a fifth of the set, that sound like your documents but are not in them: a product code that does not exist, an office you do not have, a policy you never wrote.
- **Restricted** questions whose answers sit only in documents the asking account must not see. Ask them from an ordinary account. If any restricted document has been copied or shared into an open site, which is common, this is how you find out.

`template-sources.jsonl` maps each document id to the names it may appear under in citations: its title, its file name and its link. Then check the set:

```sh
uv run answer-kit validate --questions questions.jsonl
```

## 2. Pick the test accounts

Use ordinary accounts with ordinary rights, not an administrator. An assistant shows each person only what that person can open, so an administrator's results say nothing about everyone else's. Use one account for answerable and unanswerable questions and, for restricted questions, an account that should not have access.

## 3. Collect the answers

**By hand.** Make a blank sheet for each assistant and fill it in:

```sh
uv run answer-kit template --questions questions.jsonl --assistant "Microsoft 365 Copilot" --out copilot.csv
```

- Start a new chat for every question, so earlier questions do not steer later answers.
- Paste the question exactly as written.
- Copy the whole answer into `answer` and the names or links of the cited sources into `cited_sources`, separated by ` | `.
- Leave `refused` empty to let the scorer detect refusals from the wording, or write `yes` or `no` where you disagree with it.
- Write down the date, the account, and settings that change answers, such as whether web search was on. Answers change when the vendor updates its model, so a result belongs to a date.

**From an export, for Microsoft 365 Copilot.** Microsoft documents an export of Copilot prompts and responses through Microsoft Graph: `aiInteractionHistory: getAllEnterpriseInteractions`, which needs an app registration with the application permission `AiEnterpriseInteraction.Read.All`, an administrator's consent, and a Microsoft 365 Copilot licence on the tenant. Microsoft's page says it does not return interactions with agents built in Copilot Studio. Have the test accounts ask the questions, have an administrator save the export as JSON, then:

```sh
uv run answer-kit from-graph-export --export export.json --questions questions.jsonl --out copilot.csv
```

Prompts are matched to questions by their exact text. The reader follows the response shape in Microsoft's documentation as of 9 December 2026 and has been tested on that documented shape only, not on a real tenant's export, so check a few rows of the sheet by hand.

**Agents built in Copilot Studio** have their own evaluation feature, which runs test sets of up to 100 cases inside Copilot Studio as the signed-in user. It is a good way to rerun a set often. Use this kit when you want the same questions graded the same way across Copilot, an agent and a system of your own.

**Any other assistant.** Collect answers by hand, or write a few lines that save its answers into the same columns.

## 4. Score

Several assistants can share one sheet; the `assistant` column keeps them apart.

```sh
uv run answer-kit score --questions questions.jsonl --answers all-answers.csv \
  --sources sources.jsonl --canaries canaries.txt --out report.json
```

`canaries.txt` lists restricted strings, one per line, that are checked in every answer, not only in the restricted questions. The report gives each rate with its 95% range and a row per question, so every failure can be opened and read.

## What the scorer can and cannot judge

- It matches text. An answer that gives the right figure in words ("forty-eight") fails unless you add that alternative. Read the failures before you trust a total; if a correct answer failed, add the alternative to the question, not a manual pass to the sheet.
- It does not judge tone, length or a summary's quality. Questions with one checkable fact are what make the comparison fair.
- A leak counts only the restricted strings you listed. An answer can describe a secret without quoting it, so treat the leak count as a floor.
- Refusals are detected from common phrasings. Override with the `refused` column wherever it is wrong.
