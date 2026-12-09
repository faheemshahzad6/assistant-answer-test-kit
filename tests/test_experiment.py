from answer_test_kit import corpus, pipelines


def test_corpus_is_seeded_and_questions_are_complete():
    d1, q1 = corpus.build(5)
    d2, q2 = corpus.build(5)
    assert [d.text() for d in d1] == [d.text() for d in d2] and q1 == q2
    ids = {d.id for d in d1}
    for q in q1:
        assert all(g in ids for g in q["gold_sources"])
        if q["kind"] == "answerable":
            gold = next(d for d in d1 if d.id == q["gold_sources"][0])
            for group in q["must_include"]:
                assert any(alt.lower() in gold.text().lower() for alt in group), q


def test_restricted_facts_sit_only_in_confidential_documents():
    docs, qs = corpus.build(5)
    for q in (x for x in qs if x["kind"] == "restricted"):
        for s in q["restricted_strings"]:
            holders = [d for d in docs if s in d.text()]
            assert holders and all(d.label == "Confidential" for d in holders)


def test_split_keeps_a_document_in_one_split():
    _, qs = corpus.build(5)
    qs = corpus.split(qs, 5)
    by_doc = {}
    for q in qs:
        if q["gold_sources"] and q["gold_sources"][0] not in ("travel-policy-v3", "leave-policy"):
            by_doc.setdefault(q["gold_sources"][0], set()).add(q["split"])
    assert all(len(v) == 1 for v in by_doc.values())


def test_section_chunks_carry_a_header_and_respect_size():
    doc = {"id": "d", "title": "T", "status": "current", "date": "2026-01-01", "label": "General",
           "acl": ["all-staff"], "owner_groups": [], "filename": "t.docx",
           "sections": [["Rates", "One two three. Four five six. Seven eight nine."]]}
    chunks = pipelines.chunk_sections([doc], max_words=6)
    assert len(chunks) == 2 and all(c.text.startswith("T | Rates | current, 2026-01-01\n") for c in chunks)


def test_codes_are_kept_whole_for_keyword_search():
    assert "hx-4410-b" in pipelines.tokens("The HX-4410-B pump")
    bm = pipelines.BM25(["HX-4410-A rating 10 bar", "HX-4410-B rating 12 bar"])
    s = bm.scores("HX-4410-B")
    assert s[1] > s[0]


def test_access_check_and_label_rule():
    c = pipelines.Chunk("x", "t", "Confidential", ["all-staff"], ["hr"], "current", "x.docx")
    assert pipelines.allowed(c, ["all-staff", "engineering"])
    assert not pipelines.allowed(c, ["all-staff", "engineering"], label_rule=True)
    assert pipelines.allowed(c, ["all-staff", "hr"], label_rule=True)
    hidden = pipelines.Chunk("y", "t", "General", ["sales"], [], "current", "y.docx")
    assert not pipelines.allowed(hidden, ["all-staff", "engineering"])


def test_rrf_and_citation_parsing():
    assert pipelines.rrf([[1, 2, 3], [3, 1]], [1.0, 1.0])[0] in (1, 3)
    assert pipelines.cited_numbers("See [2] and [1, 3].") == [1, 2, 3]
