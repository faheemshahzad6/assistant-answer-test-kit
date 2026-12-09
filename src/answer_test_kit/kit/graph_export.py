"""Turn an export of Microsoft 365 Copilot interactions into the kit's answers sheet.

Microsoft documents an admin export of Copilot prompts and responses through Microsoft Graph
(aiInteractionHistory: getAllEnterpriseInteractions, application permission AiEnterpriseInteraction.Read.All, and a
Copilot licence on the tenant). This reader follows the response shape in Microsoft's documentation, read on
9 December 2026. It has been run on that documented shape only, not on a real tenant's export.

A prompt is matched to a question when its text equals the question text after normalising case and spacing, so the
people collecting answers must paste each question exactly as written.
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from answer_test_kit.kit.score import Answer, Question, normalise


def _items(path: str | Path) -> list[dict]:
    text = Path(path).read_text()
    try:
        data = json.loads(text)
    except json.JSONDecodeError:  # one JSON page per line
        out = []
        for line in text.splitlines():
            if line.strip():
                page = json.loads(line)
                out.extend(page.get("value", []) if isinstance(page, dict) else page)
        return out
    if isinstance(data, dict):
        return data.get("value", [])
    return data


def _strip_html(s: str) -> str:
    s = re.sub(r"<attachment[^>]*>\s*</attachment>", " ", s)
    s = re.sub(r"<br\s*/?>|</p>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s)).strip()


def _card_text(content: str) -> str:
    try:
        card = json.loads(content)
    except (TypeError, json.JSONDecodeError):
        return ""
    blocks = [b for b in card.get("body", []) if b.get("type") == "TextBlock"]
    chosen = next((b for b in blocks if b.get("id") == "MessageTextField"), blocks[0] if blocks else None)
    return chosen.get("text", "") if chosen else ""


def response_text(item: dict) -> str:
    body = item.get("body") or {}
    text = body.get("content") or ""
    text = _strip_html(text) if body.get("contentType") == "html" else re.sub(r"<attachment[^>]*>\s*</attachment>",
                                                                               " ", text).strip()
    cards = [_card_text(a.get("content")) for a in item.get("attachments") or []
             if a.get("contentType") == "application/vnd.microsoft.card.adaptive"]
    return "\n".join(x for x in [text, *cards] if x.strip()).strip()


def citations(item: dict) -> list[str]:
    out = []
    for link in item.get("links") or []:
        name, url = link.get("displayName") or "", link.get("linkUrl") or ""
        for v in (name, url):
            if v and v not in out:
                out.append(v)
    return out


def to_answers(path: str | Path, questions: list[Question], assistant: str) -> tuple[list[Answer], list[str]]:
    """Answers for the questions found in the export, and the prompts that matched no question."""
    by_text = {normalise(q.question): q for q in questions}
    items = _items(path)
    prompts = {i.get("requestId"): i for i in items if i.get("interactionType") == "userPrompt"}
    replies: dict[str, list[dict]] = {}
    for i in items:
        if i.get("interactionType") == "aiResponse":
            replies.setdefault(i.get("requestId"), []).append(i)
    answers, unmatched = [], []
    for rid, p in prompts.items():
        q = by_text.get(normalise(response_text(p)))
        if q is None:
            unmatched.append(response_text(p)[:80])
            continue
        rs = sorted(replies.get(rid, []), key=lambda r: r.get("createdDateTime", ""))
        text = "\n".join(response_text(r) for r in rs)
        cited = [c for r in rs for c in citations(r)]
        answers.append(Answer(q.id, assistant, text, list(dict.fromkeys(cited)), None))
    return answers, unmatched
