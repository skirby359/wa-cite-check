"""Tests for citation component parsing and short-form resolution."""

from __future__ import annotations

from wacite.normalize import normalize_cite
from wacite.parse.citations import parse_citations
from wacite.parse.shortform import expand_shortforms


def test_parses_full_case_cite_components():
    cits = parse_citations("See State v. Smith, 199 Wn.2d 1, 5 (2022).")
    case = [c for c in cits if c.kind == "case"]
    assert len(case) == 1
    c = case[0]
    assert c.name == "State v. Smith"
    assert c.volume == "199"
    assert c.reporter == "Wn.2d"
    assert c.page == "1"
    assert c.pincite == "5"
    assert c.year == 2022
    assert c.lookup_key == "199 Wn.2d 1"


def test_supreme_court_reporter_forms_normalize_alike():
    from wacite.normalize import normalize_cite

    assert normalize_cite("501 U. S. 11") == normalize_cite("501 U.S. 11") == "501 u.s. 11"
    assert normalize_cite("111 S.Ct. 2222") == normalize_cite("111 S. Ct. 2222") == "111 s. ct. 2222"
    assert normalize_cite("115 L.Ed.2d 33") == "115 l. ed. 2d 33"


def test_name_stops_at_a_statute_code_ending_the_sentence_before():
    # 2026-12-05: "... chapter 46.71 RCW. State v. Pike, ..." gave the name "RCW. State v. Pike".
    for lead in ("governed by chapter 46.71 RCW. ", "See 42 U.S.C. ", "Under 40 C.F.R. ", "per WAC. See "):
        text = lead + "State v. Able, 118 Wn.2d 585, 591 (1992)."
        c = [c for c in parse_citations(text) if c.kind == "case"][0]
        assert c.name == "State v. Able", lead
        assert c.raw.startswith("State v. Able"), lead
    # A period inside a real name is not a sentence end.
    c = [c for c in parse_citations("Pacific Ins. Co. v. Baker Corp., 42 Wn. App. 195 (1985).")
         if c.kind == "case"][0]
    assert c.name == "Pacific Ins. Co. v. Baker Corp."


def test_parallel_cite_not_swallowed_as_pincite():
    cits = parse_citations("State v. Smith, 199 Wn.2d 1, 502 P.3d 1 (2022).")
    c = [c for c in cits if c.kind == "case"][0]
    assert c.pincite is None
    assert c.parallel == ["502 P.3d 1"]


def test_parses_rcw_with_subsection():
    cits = parse_citations("Under RCW 9A.52.070(1)(a), trespass is...")
    rcw = [c for c in cits if c.kind == "rcw"][0]
    assert rcw.raw == "RCW 9A.52.070(1)(a)"
    assert rcw.pincite == "(1)(a)"
    assert rcw.lookup_key == "RCW 9A.52.070"


def test_parses_court_rule_and_const():
    cits = parse_citations("Per CR 56 and Const. art. I, § 7, the motion fails.")
    kinds = {c.kind for c in cits}
    assert "rule" in kinds
    assert "const" in kinds


def test_reporter_normalization_folds_wash_and_wn():
    assert normalize_cite("199 Wash. 2d 1") == normalize_cite("199 Wn.2d 1")
    assert normalize_cite("199 Wn. App. 2d 5") == normalize_cite("199 Wash. App. 2d 5")


def test_court_of_appeals_and_supp_forms_normalize_alike():
    # 2026-12-05: "app\.?\b" left the period behind, so a brief's "42 Wn. App. 195" became
    # "42 wn. app.. 195" and the stored "42 Wash. App. 195" "42 wn. app... 195": no match.
    want = "42 wn. app. 195"
    for form in ("42 Wn. App. 195", "42 Wash. App. 195", "42 Wn.App. 195", "42 Wn App 195",
                 "42 Washington App. 195"):
        assert normalize_cite(form) == want, form
    assert normalize_cite(want) == want
    assert normalize_cite("5 Wn. App. 2d 9") == normalize_cite("5 Wash. App. 2d 9") == "5 wn. app. 2d 9"
    for form in ("100 F. Supp. 5", "100 F.Supp. 5", "100 F Supp 5"):
        assert normalize_cite(form) == "100 f. supp. 5", form
    assert normalize_cite("100 F. Supp. 2d 5") == normalize_cite("100 F.Supp.2d 5") == "100 f. supp. 2d 5"
    assert normalize_cite("100 F. Supp. 3d 5") == "100 f. supp. 3d 5"


def test_id_after_a_reporter_short_form_follows_the_short_form():
    # 2026-12-05: "Id. at 594-95" after "118 Wn.2d at 594" (case A) was tied to case B,
    # the last full cite before it.
    text = ("Able v. Baker, 118 Wn.2d 580 (1992). Cole v. Dunn, 42 Wn. App. 195 (1985). "
            "As the court said, 118 Wn.2d at 594. Id. at 594–95.")
    full = parse_citations(text)
    short = expand_shortforms(text, full)
    ids = [s for s in short if s.raw.startswith("Id.")]
    assert len(ids) == 1
    assert ids[0].lookup_key == "118 Wn.2d 580"
    assert ids[0].pincite == "594–95"


def test_reporter_short_form_goes_to_the_case_holding_the_page():
    # Two cited cases in one volume: page 594 is in the case starting at 585, not the
    # later-cited one starting at 577 (2026-12-05).
    text = ("Able v. Baker, 118 Wn.2d 585 (1992). Cole v. Dunn, 118 Wn.2d 577 (1992). "
            "See 118 Wn.2d at 594. But see 118 Wn.2d at 580. And 118 Wn.2d at 500.")
    full = parse_citations(text)
    got = [(s.pincite, s.lookup_key) for s in expand_shortforms(text, full)]
    assert got == [("594", "118 Wn.2d 585"), ("580", "118 Wn.2d 577"), ("500", "118 Wn.2d 577")]


def test_paragraph_pin_is_not_a_page():
    c = [c for c in parse_citations("Cole v. Dunn, 139 Wn. App. 348, ¶ 20, 161 P.3d 1 (2007).")
         if c.kind == "case"][0]
    assert c.pincite == "¶ 20" and c.parallel == ["161 P.3d 1"]
    c = [c for c in parse_citations("Cole v. Dunn, 139 Wn. App. 348, ¶¶ 12–15 (2007).")
         if c.kind == "case"][0]
    assert c.pincite == "¶¶ 12–15"


def test_id_follows_an_earlier_id_and_a_name_short_form():
    text = ("Able v. Baker, 118 Wn.2d 580 (1992). Cole v. Dunn, 42 Wn. App. 195 (1985). "
            "Able v. Baker at 590. Id. at 591. Id. at 592.")
    full = parse_citations(text)
    ids = [s for s in expand_shortforms(text, full) if s.raw.startswith("Id.")]
    assert [(s.lookup_key, s.pincite) for s in ids] == [("118 Wn.2d 580", "591"), ("118 Wn.2d 580", "592")]


def test_id_after_a_statute_names_no_case():
    text = "Able v. Baker, 118 Wn.2d 580 (1992). The statute, RCW 46.71.041, governs. Id."
    full = parse_citations(text)
    assert not [s for s in expand_shortforms(text, full) if s.raw.startswith("Id.")]


def test_shortform_id_resolves_to_antecedent():
    text = "State v. Smith, 199 Wn.2d 1 (2022). Id. at 7."
    full = parse_citations(text)
    short = expand_shortforms(text, full)
    assert len(short) == 1
    assert short[0].from_shortform
    assert short[0].lookup_key == "199 Wn.2d 1"
    assert short[0].pincite == "7"


def test_shortform_reporter_at_resolves():
    text = "State v. Smith, 199 Wn.2d 1 (2022). Later, 199 Wn.2d at 9."
    full = parse_citations(text)
    short = expand_shortforms(text, full)
    assert any(s.lookup_key == "199 Wn.2d 1" and s.pincite == "9" for s in short)


def test_washington_reports_third_series():
    # Added 2026-11-29: "3 Wn.3d 718" was dropped and "2 Wash. 3d 100" read as "2 Wash. 3".
    cits = [c for c in parse_citations(
        "See State v. Doe, 3 Wn.3d 718, 722, 540 P.3d 1 (2024); In re Roe, 2 Wash. 3d 100 (2023).")
        if c.kind == "case"]
    keys = {(c.volume, c.reporter, c.page) for c in cits}
    assert ("3", "Wn.3d", "718") in keys
    assert ("2", "Wash. 3d", "100") in keys
    assert not any(c.reporter.strip() in ("Wn.", "Wash.") for c in cits)
    assert normalize_cite("3 Wash. 3d 718") == normalize_cite("3 Wn.3d 718") == normalize_cite("3 Wn. 3d 718")
    assert normalize_cite("3 Wn.3d 718") != normalize_cite("3 Wn.2d 718")
