#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

try:
    from importers import extract_code, extract_pdf, extract_text
except ImportError:
    from .importers import extract_code, extract_pdf, extract_text


SUPPORTED_EXTENSIONS = {
    ".md",
    ".txt",
    ".pdf",
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
}

TEXT_EXTENSIONS = {".md", ".txt"}
CODE_EXTENSIONS = {".py", ".js", ".jsx", ".ts", ".tsx", ".html", ".css"}
SKIP_DIRS = {
    ".git",
    ".idea",
    ".codex",
    ".agents",
    ".venv",
    "venv",
    "env",
    "__pycache__",
    "node_modules",
    "dist",
    "build",
    ".vite",
    ".next",
    ".nuxt",
    ".cache",
    ".pytest_cache",
}
CHUNK_SIZE = 4_000
CHUNK_OVERLAP = 400


@dataclass(frozen=True)
class Importer:
    name: str
    source_type: str
    extract: Callable[[Path], tuple[str, dict]]


@dataclass(frozen=True)
class IngestResult:
    target: str
    files_seen: int
    totals: dict[str, int]
    files: list[dict[str, str]]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def token_estimate(text: str) -> int:
    return max(1, len(text) // 4)


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[tuple[int, str, int, int]]:
    if not text:
        return []
    if size <= overlap:
        raise ValueError("chunk size must be greater than overlap")

    chunks: list[tuple[int, str, int, int]] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        hard_end = min(start + size, text_len)
        end = hard_end

        if hard_end < text_len:
            paragraph_break = text.rfind("\n\n", start, hard_end)
            sentence_break = max(text.rfind(". ", start, hard_end), text.rfind("\n", start, hard_end))
            candidate = max(paragraph_break, sentence_break)
            if candidate > start + size // 2:
                end = candidate + (2 if candidate == paragraph_break else 1)

        chunk = text[start:end].strip()
        if chunk:
            chunks.append((len(chunks), chunk, start, end))

        if end >= text_len:
            break
        start = max(0, end - overlap)

    return chunks


def importer_for(path: Path) -> Importer:
    extension = path.suffix.lower()
    if extension in TEXT_EXTENSIONS:
        return Importer("text", extension.lstrip("."), extract_text)
    if extension in CODE_EXTENSIONS:
        return Importer("code", "code", extract_code)
    if extension == ".pdf":
        return Importer("pdf", "pdf", extract_pdf)
    raise ValueError(f"unsupported extension: {extension}")


def iter_supported_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root] if root.suffix.lower() in SUPPORTED_EXTENSIONS else []

    files: list[Path] = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS:
            files.append(path)
    return sorted(files)


def connect(db_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def init_db(connection: sqlite3.Connection, schema_path: Path) -> None:
    ensure_schema_migrations(connection)
    connection.executescript(schema_path.read_text(encoding="utf-8"))
    ensure_schema_migrations(connection)
    connection.commit()


def ensure_schema_migrations(connection: sqlite3.Connection) -> None:
    worker_run_columns = {
        row["name"]
        for row in connection.execute("PRAGMA table_info(worker_runs)").fetchall()
    }
    if worker_run_columns and "worker_definition_id" not in worker_run_columns:
        connection.execute("ALTER TABLE worker_runs ADD COLUMN worker_definition_id INTEGER")


def run_ingest(target: Path, db_path: Path, schema_path: Path) -> IngestResult:
    target = target.resolve()
    if not target.exists():
        raise FileNotFoundError(f"Path does not exist: {target}")

    db_path.parent.mkdir(parents=True, exist_ok=True)
    files = iter_supported_files(target)
    totals = {"success": 0, "failure": 0, "skipped_duplicate": 0}
    file_results: list[dict[str, str]] = []

    with connect(db_path) as connection:
        init_db(connection, schema_path)

        for path in files:
            resolved_path = path.resolve()
            status = ingest_file(connection, resolved_path)
            totals[status] += 1
            file_results.append({"path": str(resolved_path), "status": status})

    return IngestResult(
        target=str(target),
        files_seen=len(files),
        totals=totals,
        files=file_results,
    )


def insert_processing_run(
    connection: sqlite3.Connection,
    *,
    raw_file_id: int | None,
    input_path: Path,
    importer_name: str,
    status: str,
    error_message: str | None,
    started_at: str,
    finished_at: str,
) -> None:
    connection.execute(
        """
        INSERT INTO processing_runs (
            raw_file_id, input_path, importer_name, status, error_message, started_at, finished_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            raw_file_id,
            str(input_path),
            importer_name,
            status,
            error_message,
            started_at,
            finished_at,
        ),
    )


def ingest_file(connection: sqlite3.Connection, path: Path) -> str:
    started_at = utc_now()
    importer = importer_for(path)
    file_hash = sha256_file(path)
    stat = path.stat()
    modified_at = datetime.fromtimestamp(stat.st_mtime, timezone.utc).replace(microsecond=0).isoformat()

    existing = connection.execute(
        """
        SELECT raw_files.id, documents.id AS document_id
        FROM raw_files
        LEFT JOIN documents ON documents.raw_file_id = raw_files.id
        WHERE raw_files.sha256 = ?
        """,
        (file_hash,),
    ).fetchone()
    if existing and existing["document_id"]:
        insert_processing_run(
            connection,
            raw_file_id=existing["id"],
            input_path=path,
            importer_name=importer.name,
            status="skipped_duplicate",
            error_message=None,
            started_at=started_at,
            finished_at=utc_now(),
        )
        connection.commit()
        return "skipped_duplicate"

    if existing:
        raw_file_id = int(existing["id"])
    else:
        with connection:
            cursor = connection.execute(
                """
                INSERT INTO raw_files (
                    original_path, filename, extension, size_bytes, modified_at, sha256, imported_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(path),
                    path.name,
                    path.suffix.lower(),
                    stat.st_size,
                    modified_at,
                    file_hash,
                    utc_now(),
                ),
            )
            raw_file_id = int(cursor.lastrowid)

    try:
        raw_text, metadata = importer.extract(path)
        normalized_text = normalize_text(raw_text)
        if not normalized_text:
            raise ValueError("extracted text is empty")

        with connection:
            document_cursor = connection.execute(
                """
                INSERT INTO documents (
                    raw_file_id, title, source_type, normalized_text, metadata_json, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    raw_file_id,
                    path.stem,
                    importer.source_type,
                    normalized_text,
                    json.dumps(metadata, sort_keys=True),
                    utc_now(),
                ),
            )
            document_id = int(document_cursor.lastrowid)

            connection.executemany(
                """
                INSERT INTO chunks (
                    document_id, chunk_index, text, start_char, end_char, token_estimate
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                [
                    (document_id, index, chunk, start, end, token_estimate(chunk))
                    for index, chunk, start, end in chunk_text(normalized_text)
                ],
            )

            insert_processing_run(
                connection,
                raw_file_id=raw_file_id,
                input_path=path,
                importer_name=importer.name,
                status="success",
                error_message=None,
                started_at=started_at,
                finished_at=utc_now(),
            )

        return "success"
    except Exception as exc:
        insert_processing_run(
            connection,
            raw_file_id=raw_file_id,
            input_path=path,
            importer_name=importer.name,
            status="failure",
            error_message=str(exc),
            started_at=started_at,
            finished_at=utc_now(),
        )
        connection.commit()
        return "failure"


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest local archive files into SQLite.")
    parser.add_argument("path", type=Path, help="File or folder to scan recursively.")
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(__file__).with_name("archive.db"),
        help="SQLite database path. Defaults to app/archive.db.",
    )
    parser.add_argument(
        "--schema",
        type=Path,
        default=Path(__file__).with_name("schema.sql"),
        help="Schema SQL path. Defaults to app/schema.sql.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    try:
        result = run_ingest(args.path, args.db, args.schema)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    for file_result in result.files:
        print(f"{file_result['status']}: {file_result['path']}")

    print(
        "Summary: "
        f"{result.totals['success']} imported, "
        f"{result.totals['skipped_duplicate']} duplicates skipped, "
        f"{result.totals['failure']} failed, "
        f"{result.files_seen} files seen."
    )
    return 1 if result.totals["failure"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
