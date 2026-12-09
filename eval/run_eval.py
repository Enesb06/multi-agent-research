"""Değerlendirme betiği: aynı konuları farklı yapılandırmalarla çalıştırıp ölçer.

Kullanım (proje klasöründe, Ollama açıkken):

    # 1) Çalıştır: her konu x her yapılandırma
    python -m eval.run_eval run
    python -m eval.run_eval run --configs critic --tag qwen7b   # farklı model için (aşağıya bakın)

    # 2) Ekipçe etiketle: eval/results/<zaman>/claims_to_label.csv dosyasındaki
    #    "supported" sütununu yes / partial / no ile doldurun.

    # 3) Özetle: otomatik ölçümler + etiketlenen iddiaların doğruluk oranı
    python -m eval.run_eval summarize eval/results/<zaman>

Yapılandırmalar:
    baseline       app.py'deki standart mod (Researcher -> Analyst -> Writer, Critic yok)
    no_critic      Pixel akışı, Critic kapalı
    critic         Pixel akışı, Critic + kod kontrolleri + geri besleme döngüsü
    critic_noloop  Pixel akışı, Critic açık ama Critic -> Researcher döngüsü kapalı

Farklı model denemek için ortam değişkenleriyle ayrı bir çalıştırma yapın ve --tag verin:
    PowerShell:  $env:OLLAMA_MODEL="ollama/qwen2.5:7b"; python -m eval.run_eval run --configs critic --tag qwen7b
    bash:        OLLAMA_MODEL=ollama/qwen2.5:7b python -m eval.run_eval run --configs critic --tag qwen7b
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
import time
import traceback
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config import CRITIC_MODEL, OLLAMA_MODEL, WRITER_MODEL  # noqa: E402
from src.crew import run_research  # noqa: E402
from src.review import invalid_citations, split_claims, unsupported_numbers  # noqa: E402
from src.search import count_fetched, source_text  # noqa: E402

CONFIGS = {
    "baseline": dict(mode="standard"),
    "no_critic": dict(mode="pixel", use_critic=False),
    "critic": dict(mode="pixel", use_critic=True, use_followup=True),
    "critic_noloop": dict(mode="pixel", use_critic=True, use_followup=False),
}

SUMMARY_FIELDS = [
    "run_id", "config", "tag", "topic", "language", "ok", "error", "duration_s", "words",
    "sources", "pages_read", "invalid_citations", "unsupported_numbers_draft",
    "unsupported_numbers_final", "critic_issues", "critic_dismissed", "critic_unresolved",
    "auto_removed", "followup_sources",
]
LABEL_FIELDS = ["run_id", "config", "tag", "topic", "claim", "cited", "source_excerpt", "supported", "note"]


def _read_topics(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [ln.strip() for ln in lines if ln.strip() and not ln.lstrip().startswith("#")]


def _metrics(run_id: str, config: str, tag: str, topic: str, out) -> dict:
    texts = [source_text(s) for s in out.sources]
    review = out.review or {}
    draft = review.get("draft") or out.body
    if config == "baseline":
        bad_cites = len(invalid_citations(out.body, len(out.sources)))
    else:
        bad_cites = len(review.get("removed_citations") or []) + len(invalid_citations(out.body, len(out.sources)))
    return {
        "run_id": run_id,
        "config": config,
        "tag": tag,
        "topic": topic,
        "language": out.language,
        "ok": True,
        "error": "",
        "duration_s": round(out.duration_seconds, 1),
        "words": len(out.body.split()),
        "sources": len(out.sources),
        "pages_read": count_fetched(out.sources),
        "invalid_citations": bad_cites,
        "unsupported_numbers_draft": len(unsupported_numbers(draft, texts, topic, out.language)),
        "unsupported_numbers_final": len(unsupported_numbers(out.body, texts, topic, out.language)),
        "critic_issues": review.get("issues", ""),
        "critic_dismissed": len(review.get("dismissed") or []) if review else "",
        "critic_unresolved": len(review.get("unresolved") or []) if review else "",
        "auto_removed": len(review.get("auto_removed") or []) if review else "",
        "followup_sources": review.get("followup_sources", "") if review else "",
    }


def _claims_for_labelling(run_id, config, tag, topic, out, rng, per_run: int) -> list[dict]:
    """Pick random cited claims from the report with the text of the sources they cite."""
    cited = [(s, c) for s, c in split_claims(out.body) if c]
    rng.shuffle(cited)
    rows = []
    for sentence, cites in cited[:per_run]:
        excerpt = " || ".join(
            f"[{n}] {source_text(out.sources[n - 1])[:600]}"
            for n in cites if 1 <= n <= len(out.sources)
        )
        rows.append({
            "run_id": run_id, "config": config, "tag": tag, "topic": topic,
            "claim": sentence, "cited": " ".join(f"[{n}]" for n in cites),
            "source_excerpt": excerpt, "supported": "", "note": "",
        })
    return rows


def cmd_run(args: argparse.Namespace) -> None:
    topics = _read_topics(Path(args.topics))
    configs = [c.strip() for c in args.configs.split(",") if c.strip()]
    unknown = [c for c in configs if c not in CONFIGS]
    if unknown:
        raise SystemExit(f"Bilinmeyen yapılandırma: {unknown}. Seçenekler: {list(CONFIGS)}")

    out_dir = Path(args.out) / (datetime.now().strftime("%Y%m%d_%H%M%S") + (f"_{args.tag}" if args.tag else ""))
    (out_dir / "runs").mkdir(parents=True, exist_ok=True)
    (out_dir / "meta.json").write_text(json.dumps({
        "started": datetime.now().isoformat(timespec="seconds"),
        "tag": args.tag, "configs": configs, "topics": topics,
        "models": {"default": OLLAMA_MODEL, "writer": WRITER_MODEL, "critic": CRITIC_MODEL},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    rng = random.Random(args.seed)
    summary, labels = [], []
    total = len(topics) * len(configs)
    for i, topic in enumerate(topics):
        for j, config in enumerate(configs):
            run_id = f"{i + 1:02d}_{config}"
            print(f"[{i * len(configs) + j + 1}/{total}] {config:<14} {topic}", flush=True)
            t0 = time.perf_counter()
            try:
                out = run_research(topic, **CONFIGS[config])
            except Exception as exc:  # bir çalıştırmanın hatası diğerlerini durdurmasın
                summary.append({**{k: "" for k in SUMMARY_FIELDS}, "run_id": run_id, "config": config,
                                "tag": args.tag, "topic": topic, "ok": False, "error": str(exc)[:300],
                                "duration_s": round(time.perf_counter() - t0, 1)})
                (out_dir / "runs" / f"{run_id}.error.txt").write_text(traceback.format_exc(), encoding="utf-8")
                print(f"    HATA: {exc}", flush=True)
                continue
            (out_dir / "runs" / f"{run_id}.json").write_text(
                json.dumps(asdict(out), ensure_ascii=False, indent=2), encoding="utf-8"
            )
            row = _metrics(run_id, config, args.tag, topic, out)
            summary.append(row)
            labels.extend(_claims_for_labelling(run_id, config, args.tag, topic, out, rng, args.claims_per_run))
            print(f"    {row['duration_s']} sn, {row['sources']} kaynak ({row['pages_read']} tam metin), "
                  f"kaynakta olmayan sayı: {row['unsupported_numbers_final']}", flush=True)

    _write_csv(out_dir / "summary.csv", SUMMARY_FIELDS, summary)
    _write_csv(out_dir / "claims_to_label.csv", LABEL_FIELDS, labels)
    print(f"\nSonuçlar: {out_dir}")
    print("Sıradaki adım: claims_to_label.csv içindeki 'supported' sütununu yes / partial / no ile doldurun,")
    print(f"sonra: python -m eval.run_eval summarize {out_dir}")


def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    # utf-8-sig: Excel Türkçe karakterleri doğru açsın
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerows(rows)


def _read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        sample = f.read(2048)
        f.seek(0)
        delimiter = ";" if sample.count(";") >= sample.count(",") else ","
        return list(csv.DictReader(f, delimiter=delimiter))


def _num(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def cmd_summarize(args: argparse.Namespace) -> None:
    dirs = [Path(d) for d in args.result_dirs]
    summary = [r for d in dirs for r in _read_csv(d / "summary.csv")]
    labels = [r for d in dirs if (d / "claims_to_label.csv").exists() for r in _read_csv(d / "claims_to_label.csv")]

    def key(row):
        return f"{row['config']}" + (f" ({row['tag']})" if row.get("tag") else "")

    groups: dict[str, list[dict]] = {}
    for row in summary:
        groups.setdefault(key(row), []).append(row)

    def avg(rows, field):
        vals = [_num(r.get(field)) for r in rows if str(r.get("ok")) == "True"]
        vals = [v for v in vals if v is not None]
        return f"{sum(vals) / len(vals):.1f}" if vals else "-"

    lab_groups: dict[str, list[str]] = {}
    for row in labels:
        value = (row.get("supported") or "").strip().lower()
        if value:
            lab_groups.setdefault(key(row), []).append(value)

    lines = [
        "| Yapılandırma | Çalıştırma | Ort. süre (sn) | Ort. kelime | Ort. tam metin okunan kaynak "
        "| Ort. geçersiz atıf | Ort. kaynakta olmayan sayı (son rapor) | Etiketli iddia | Destekleniyor | Kısmen | Desteklenmiyor |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for name, rows in sorted(groups.items()):
        ok = sum(1 for r in rows if str(r.get("ok")) == "True")
        labs = lab_groups.get(name, [])
        n = len(labs)

        def pct(values):
            return f"%{100 * sum(1 for v in labs if v in values) / n:.0f}" if n else "-"

        lines.append(
            f"| {name} | {ok}/{len(rows)} | {avg(rows, 'duration_s')} | {avg(rows, 'words')} | "
            f"{avg(rows, 'pages_read')} | {avg(rows, 'invalid_citations')} | "
            f"{avg(rows, 'unsupported_numbers_final')} | {n} | {pct({'yes', 'evet', 'y'})} | "
            f"{pct({'partial', 'kismen', 'kısmen', 'p'})} | {pct({'no', 'hayir', 'hayır', 'n'})} |"
        )
    table = "\n".join(lines)
    print(table)
    target = dirs[0] / "summary.md"
    target.write_text(table + "\n", encoding="utf-8")
    print(f"\nTablo kaydedildi: {target} (README'ye kopyalayabilirsiniz)")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Multi-Agent Research Assistant değerlendirmesi")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Konuları yapılandırmalarla çalıştır")
    run.add_argument("--topics", default=str(ROOT / "eval" / "topics.txt"))
    run.add_argument("--configs", default="baseline,no_critic,critic")
    run.add_argument("--tag", default="", help="Ör. model adı: qwen3b, qwen7b")
    run.add_argument("--out", default=str(ROOT / "eval" / "results"))
    run.add_argument("--claims-per-run", type=int, default=3,
                     help="Etiketlemek için her rapordan seçilecek iddia sayısı (8 konu x 3 = 24)")
    run.add_argument("--seed", type=int, default=42)
    run.set_defaults(func=cmd_run)

    summ = sub.add_parser("summarize", help="Sonuçları ve etiketleri tabloya dök")
    summ.add_argument("result_dirs", nargs="+", help="Bir veya daha fazla sonuç klasörü")
    summ.set_defaults(func=cmd_summarize)

    args = parser.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
