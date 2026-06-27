#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

try:
    from embeddings import embed_text, get_embedding_config, pack_embedding
    from ingest import connect, init_db
except ImportError:
    from .embeddings import embed_text, get_embedding_config, pack_embedding
    from .ingest import connect, init_db


APP_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = APP_DIR / "archive.db"
DEFAULT_SCHEMA_PATH = APP_DIR / "schema.sql"


@dataclass(frozen=True)
class BackfillResult:
    model_name: str
    model_path: str
    chunks_needed: int
    embedded: int

    def to_dict(self) -> dict:
        return asdict(self)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill chunk embeddings into SQLite.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path.")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH, help="Schema SQL path.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum chunks to embed in this run.")
    return parser.parse_args(argv)


def backfill_embeddings(
    *,
    db_path: Path = DEFAULT_DB_PATH,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    limit: int | None = None,
    verbose: bool = True,
) -> BackfillResult:
    config = get_embedding_config()

    with connect(db_path) as connection:
        init_db(connection, schema_path)

        rows = connection.execute(
            """
            SELECT chunks.id, chunks.text, documents.title
            FROM chunks
            JOIN documents ON documents.id = chunks.document_id
            LEFT JOIN chunk_embeddings ON chunk_embeddings.chunk_id = chunks.id
                AND chunk_embeddings.model_name = ?
                AND chunk_embeddings.model_path = ?
            WHERE chunk_embeddings.id IS NULL
            ORDER BY chunks.id
            LIMIT COALESCE(?, -1)
            """,
            (config.model_name, config.model_path, limit),
        ).fetchall()

        if not rows:
            if verbose:
                print(f"No chunks need embeddings for {config.model_name}.")
            return BackfillResult(
                model_name=config.model_name,
                model_path=config.model_path,
                chunks_needed=0,
                embedded=0,
            )

        if verbose:
            print(
                f"Embedding {len(rows)} chunks with {config.model_name} "
                f"from {config.model_path}"
            )

        for index, row in enumerate(rows, start=1):
            vector = embed_text(row["text"], config)
            connection.execute(
                """
                INSERT OR REPLACE INTO chunk_embeddings (
                    chunk_id, model_name, model_path, dimensions, embedding
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    row["id"],
                    config.model_name,
                    config.model_path,
                    len(vector),
                    pack_embedding(vector),
                ),
            )
            connection.commit()
            if verbose:
                print(f"[{index}/{len(rows)}] embedded chunk {row['id']} ({row['title']})")

    if verbose:
        print("Embedding backfill complete.")
    return BackfillResult(
        model_name=config.model_name,
        model_path=config.model_path,
        chunks_needed=len(rows),
        embedded=len(rows),
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    backfill_embeddings(db_path=args.db, schema_path=args.schema, limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
