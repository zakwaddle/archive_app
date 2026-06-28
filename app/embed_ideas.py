#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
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
class IdeaBackfillResult:
    model_name: str
    model_path: str
    ideas_needed: int
    embedded: int

    def to_dict(self) -> dict:
        return asdict(self)


def parse_json_array(json_text: str | None) -> list:
    if not json_text:
        return []
    try:
        value = json.loads(json_text)
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else []


def idea_embedding_text(row) -> str:
    related_terms = parse_json_array(row["possible_related_terms_json"])
    parts = [
        row["title"],
        row["idea_type"],
        row["short_description"],
        row["why_it_matters"],
        " ".join(str(term) for term in related_terms),
    ]
    return "\n".join(str(part or "").strip() for part in parts if str(part or "").strip())


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Backfill idea embeddings into SQLite.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH, help="SQLite database path.")
    parser.add_argument("--schema", type=Path, default=DEFAULT_SCHEMA_PATH, help="Schema SQL path.")
    parser.add_argument("--limit", type=int, default=None, help="Maximum ideas to embed in this run.")
    return parser.parse_args(argv)


def backfill_idea_embeddings(
    *,
    db_path: Path = DEFAULT_DB_PATH,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    limit: int | None = None,
    verbose: bool = True,
) -> IdeaBackfillResult:
    config = get_embedding_config()

    with connect(db_path) as connection:
        init_db(connection, schema_path)
        rows = connection.execute(
            """
            SELECT
                ideas.id, ideas.title, ideas.idea_type, ideas.short_description,
                ideas.why_it_matters, ideas.possible_related_terms_json
            FROM ideas
            LEFT JOIN idea_embeddings ON idea_embeddings.idea_id = ideas.id
                AND idea_embeddings.model_name = ?
                AND idea_embeddings.model_path = ?
            WHERE idea_embeddings.id IS NULL
            ORDER BY ideas.id
            LIMIT COALESCE(?, -1)
            """,
            (config.model_name, config.model_path, limit),
        ).fetchall()

        if not rows:
            if verbose:
                print(f"No ideas need embeddings for {config.model_name}.")
            return IdeaBackfillResult(
                model_name=config.model_name,
                model_path=config.model_path,
                ideas_needed=0,
                embedded=0,
            )

        if verbose:
            print(f"Embedding {len(rows)} ideas with {config.model_name} from {config.model_path}")

        embedded = 0
        for index, row in enumerate(rows, start=1):
            text = idea_embedding_text(row)
            if not text:
                continue
            vector = embed_text(text, config)
            connection.execute(
                """
                INSERT OR REPLACE INTO idea_embeddings (
                    idea_id, model_name, model_path, dimensions, embedding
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
            embedded += 1
            if verbose:
                print(f"[{index}/{len(rows)}] embedded idea {row['id']} ({row['title']})")

    if verbose:
        print("Idea embedding backfill complete.")
    return IdeaBackfillResult(
        model_name=config.model_name,
        model_path=config.model_path,
        ideas_needed=len(rows),
        embedded=embedded,
    )


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    backfill_idea_embeddings(db_path=args.db, schema_path=args.schema, limit=args.limit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
