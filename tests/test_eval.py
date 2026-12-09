"""Smoke test for eval/run_eval.py with the fake LLM from test_pipeline (no Ollama, no internet)."""

import csv

import src.crew as crew
from eval import run_eval
from tests.test_pipeline import NEW_SOURCE, SOURCES, fake_agent


def test_eval_run_and_summarize(monkeypatch, tmp_path):
    monkeypatch.setattr(crew, "_run_single_agent", fake_agent)
    monkeypatch.setattr(crew, "search_web", lambda q, max_results=6: [dict(NEW_SOURCE)] if "ödev" in q else [dict(s) for s in SOURCES])
    monkeypatch.setattr(crew, "enrich_with_page_text", lambda results, top_n=3, max_chars=1800: [dict(r) for r in results])
    topics = tmp_path / "topics.txt"
    topics.write_text("# yorum\nYapay zekanın yükseköğretime etkileri\n", encoding="utf-8")

    run_eval.main(["run", "--topics", str(topics), "--configs", "no_critic,critic", "--out", str(tmp_path / "res")])
    result_dir = next((tmp_path / "res").iterdir())

    rows = run_eval._read_csv(result_dir / "summary.csv")
    by_config = {r["config"]: r for r in rows}
    assert by_config["no_critic"]["unsupported_numbers_final"] == "1"   # %50 duruyor
    assert by_config["critic"]["unsupported_numbers_final"] == "0"      # kodla silindi

    labels_path = result_dir / "claims_to_label.csv"
    labels = run_eval._read_csv(labels_path)
    assert labels and all(r["supported"] == "" for r in labels)
    for r in labels:
        r["supported"] = "yes"
    with labels_path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=run_eval.LABEL_FIELDS, delimiter=";")
        w.writeheader()
        w.writerows(labels)

    run_eval.main(["summarize", str(result_dir)])
    table = (result_dir / "summary.md").read_text(encoding="utf-8")
    assert "| critic |" in table and "%100" in table
