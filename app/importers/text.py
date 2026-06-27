from pathlib import Path


def extract_text(path: Path) -> tuple[str, dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    return text, {"encoding": "utf-8"}
