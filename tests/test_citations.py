"""Tests for the second round of fixes, based on a real run (09.12.2026 22:18).

In that run the Writer cited sources as '(1)' and '(2, 5)' instead of '(Source [n])',
so the code checks could not see which source a sentence used, and the search engine
returned ad / redirect links as sources.
"""

import json
from pathlib import Path

from src.review import (
    normalize_citations,
    polish_report,
    split_claims,
    triage_issues,
    unsupported_numbers,
)
from src.search import is_usable_result, source_text

FIXTURE = Path(__file__).parent / "fixtures" / "loose_citations_bloated_revision.json"


def _run():
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    data["texts"] = [source_text(s) for s in data["sources"]]
    return data


def test_loose_citation_forms_are_normalised():
    text = (
        "A (1). B (2, 5). C (Source 3). D (Kaynak: 4 ve 6). E (sources 1 & 2)."
    )
    out = normalize_citations(text, 6, "English")
    assert out == (
        "A (Source [1]). B (Source [2, 5]). C (Source [3]). D (Source [4, 6]). E (Source [1, 2])."
    )
    assert normalize_citations("Bulgu (2).", 6, "Turkish") == "Bulgu (Kaynak [2])."


def test_non_citations_are_left_alone():
    text = "Published (2025). Score (45). Steps (7). Already cited (Source [2])."
    assert normalize_citations(text, 6, "English") == text


def test_polish_report_normalises_only_with_source_count():
    report = "## Findings\n1. **A**: Finding text here. (2)"
    assert "(2)" in polish_report(report, "English")
    assert "(Source [2])" in polish_report(report, "English", n_sources=6)


def test_real_run_citations_become_checkable():
    run = _run()
    before = [c for _, c in split_claims(run["body"]) if c]
    body = normalize_citations(run["body"], len(run["sources"]), run["language"])
    after = [c for _, c in split_claims(body) if c]
    assert not before          # eski biçimde hiçbir cümlenin kaynağı bulunamıyordu
    assert len(after) >= 6     # şimdi her bulgunun kaynağı belli

    # "21% to 45%" cümlesi [5]'te birebir geçiyor: sayı kontrolü temiz
    assert unsupported_numbers(body, run["texts"], run["topic"], run["language"]) == []

    # Critic'in "ölçülmemiş" diye işaretlediği, kaynakta neredeyse birebir geçen 3 cümle elenir
    kept, dismissed = triage_issues(run["issue_list"], body, run["texts"], run["language"])
    assert len(dismissed) == 3 and len(kept) == 2


def test_ads_and_relative_links_are_filtered():
    run = _run()
    usable = [is_usable_result(s) for s in run["sources"]]
    assert usable.count(False) == 3  # iki '/go/v1/...' ve bir bing.com/aclick
    assert is_usable_result({"href": "https://arxiv.org/html/2410.12071v1"})
    assert not is_usable_result({"href": ""})
    assert not is_usable_result({"href": "https://www.bing.com/aclick?ld=abc"})
