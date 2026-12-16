"""Persistent JSON history storage for completed research runs."""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config import OUTPUTS_DIR

HISTORY_DIR = OUTPUTS_DIR / "history"


def _slugify(text: str) -> str:
    text = text.translate(str.maketrans("çğıöşüÇĞİÖŞÜâîû", "cgiosuCGIOSUaiu"))
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", text.strip()).strip("_").lower()
    return slug[:48] or "research"


def save_history(payload: dict[str, Any], history_dir: Path = HISTORY_DIR) -> Path:
    """Save a completed research output dictionary as a timestamped JSON file."""
    history_dir.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    record = {
        "created_at": now.strftime("%d.%m.%Y %H:%M"),
        "timestamp": now.isoformat(timespec="seconds"),
        **payload,
    }
    filename = f"{now.strftime('%Y%m%d_%H%M%S')}_{_slugify(payload.get('topic', ''))}.json"
    path = history_dir / filename
    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def list_history(limit: int = 12, history_dir: Path = HISTORY_DIR) -> list[dict[str, Any]]:
    """Return recent saved research records sorted newest-first."""
    if not history_dir.is_dir():
        return []

    records: list[dict[str, Any]] = []
    for path in sorted(history_dir.glob("*.json"), reverse=True)[:limit]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            data["_path"] = str(path)
            records.append(data)
        except Exception:
            continue
    return records


def clear_history(history_dir: Path = HISTORY_DIR) -> None:
    """Delete all saved history JSON files."""
    if not history_dir.is_dir():
        return
    for path in history_dir.glob("*.json"):
        path.unlink(missing_ok=True)