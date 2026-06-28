#!/usr/bin/env python3
from __future__ import annotations

import json
import re
import sqlite3
from threading import Lock, Thread
from dataclasses import asdict
from pathlib import Path

from flask import Flask, jsonify, request

try:
    from embeddings import (
        EmbeddingConfigError,
        cosine_similarity,
        embed_text,
        get_embedding_config,
        unpack_embedding,
    )
    from embed_chunks import backfill_embeddings
    from embed_ideas import backfill_idea_embeddings
    from ingest import SUPPORTED_EXTENSIONS, connect, init_db, run_ingest
    from ingest import utc_now
    from workers import (
        DEFAULT_SUMMARIZER_DESCRIPTION,
        DEFAULT_SUMMARIZER_TEMPLATE,
        GenerationConfig,
        GenerationConfigError,
        SYSTEM_MESSAGE,
        WORKER_NAME_SUMMARIZER,
        extract_json_object,
        fill_document_template,
        get_generation_config,
        output_json_dumps,
        parse_summary_output,
        run_generation,
    )
except ImportError:
    from .embeddings import (
        EmbeddingConfigError,
        cosine_similarity,
        embed_text,
        get_embedding_config,
        unpack_embedding,
    )
    from .embed_chunks import backfill_embeddings
    from .embed_ideas import backfill_idea_embeddings
    from .ingest import SUPPORTED_EXTENSIONS, connect, init_db, run_ingest
    from .ingest import utc_now
    from .workers import (
        DEFAULT_SUMMARIZER_DESCRIPTION,
        DEFAULT_SUMMARIZER_TEMPLATE,
        GenerationConfig,
        GenerationConfigError,
        SYSTEM_MESSAGE,
        WORKER_NAME_SUMMARIZER,
        extract_json_object,
        fill_document_template,
        get_generation_config,
        output_json_dumps,
        parse_summary_output,
        run_generation,
    )


APP_DIR = Path(__file__).resolve().parent
ARCHIVE_ROOT = APP_DIR.parent
DB_PATH = APP_DIR / "archive.db"
SCHEMA_PATH = APP_DIR / "schema.sql"
SYSTEM_RUNTIME_PATH = ARCHIVE_ROOT / "system_runtime.md"

app = Flask(__name__)
db_init_lock = Lock()
db_initialized = False
idea_extraction_lock = Lock()

FALLBACK_SYSTEM_RUNTIME = """You are a local archival analysis engine.

Analyze supplied archive material carefully and conservatively.
Do not invent facts.
Do not add outside knowledge unless explicitly asked.
Preserve uncertainty.
Prefer concise, structured output.
Return durable archive metadata, not conversational commentary."""

IDEA_SYSTEM_PROMPT = """You are a local archival idea extraction engine.

Your job is to extract durable, reusable ideas from supplied archive chunks.

Only extract ideas actually present in the chunk.

Do not invent facts.

Do not add outside knowledge.

Preserve uncertainty.

Prefer fewer, better ideas over noisy extraction.

Return valid JSON only."""

IDEA_USER_TEMPLATE = """Task:
Extract durable idea candidates from this archive chunk.

Idea types may include:

* concept
* observation
* metaphor
* theory
* project
* project_execution
* question
* distinction
* claim
* pattern
* quote_candidate

Return JSON in this shape:

{
  "ideas": [
    {
      "title": "",
      "idea_type": "",
      "short_description": "",
      "source_text_excerpt": "",
      "why_it_matters": "",
      "confidence": 0.0,
      "open_questions": [],
      "possible_related_terms": []
    }
  ]
}

Rules:

* Return an empty ideas array if the chunk contains no reusable idea candidates.
* Do not summarize the whole chunk.
* Extract only reusable ideas, metaphors, projects, project execution patterns, concepts, theories, distinctions, claims, questions, patterns, or quote candidates.
* Keep source_text_excerpt short.
* confidence should be between 0 and 1.

Chunk:
{{chunk_text}}"""

IDEA_TYPES = {
    "concept",
    "observation",
    "metaphor",
    "theory",
    "project",
    "project_execution",
    "question",
    "distinction",
    "claim",
    "pattern",
    "quote_candidate",
}

GRAPH_EDGE_TYPES = {
    "supports",
    "contradicts",
    "develops",
    "echoes",
    "applies_to",
    "emerged_from",
    "refines",
    "reframes",
    "depends_on",
    "example_of",
    "related_to",
}
SUGGESTED_EDGE_TYPES = GRAPH_EDGE_TYPES | {"possible_duplicate"}
RELATION_SUGGESTION_STATUSES = {"candidate", "accepted", "rejected", "ignored"}
CONCEPT_STATUSES = {"active", "archived"}
CONCEPT_MEMBER_RELATIONSHIP_TYPES = {
    "rendering_of",
    "example_of",
    "supports",
    "develops",
    "application_of",
    "tension_with",
    "related_to",
}
CONCEPT_SUGGESTION_STATUSES = {"candidate", "accepted", "rejected", "ignored"}

RELATION_SYSTEM_PROMPT = """You are a local archival relation suggestion engine.

Your job is to compare extracted idea candidates and suggest possible relationships between them.

Only suggest a relationship if it is supported by the supplied idea text.

Do not invent outside context.

Preserve uncertainty.

Prefer fewer, better suggestions.

Return valid JSON only."""

RELATION_USER_TEMPLATE = """Task:
Compare these two extracted ideas.

Decide whether they appear meaningfully related.

Allowed relationship types:

* supports
* contradicts
* develops
* echoes
* applies_to
* emerged_from
* refines
* reframes
* depends_on
* example_of
* related_to
* possible_duplicate
* none

Return JSON:

{
  "relationship": "",
  "rationale": "",
  "confidence": 0.0
}

Rules:

* Use "none" if no meaningful relationship is present.
* Use "possible_duplicate" if the two ideas appear to be versions of the same underlying idea.
* Confidence should be between 0 and 1.
* Keep rationale short.

Idea A:
{{idea_a}}

Idea B:
{{idea_b}}"""


def ensure_db() -> None:
    global db_initialized
    if db_initialized and schema_exists():
        return
    with db_init_lock:
        if db_initialized and schema_exists():
            return
        with connect(DB_PATH) as connection:
            init_db(connection, SCHEMA_PATH)
            seed_default_worker_definition(connection)
        db_initialized = True


def schema_exists() -> bool:
    try:
        with connect(DB_PATH) as connection:
            row = connection.execute(
                "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'raw_files'"
            ).fetchone()
            return row is not None
    except sqlite3.Error:
        return False


def db() -> sqlite3.Connection:
    ensure_db()
    return connect(DB_PATH)


def count(connection: sqlite3.Connection, query: str, params: tuple = ()) -> int:
    row = connection.execute(query, params).fetchone()
    return int(row[0] or 0)


def pagination_args(default_limit: int = 50, max_limit: int = 200) -> tuple[int, int]:
    try:
        limit = max(1, min(max_limit, int(request.args.get("limit", default_limit))))
        offset = max(0, int(request.args.get("offset", 0)))
    except (TypeError, ValueError):
        raise ValueError("limit and offset must be integers")
    return limit, offset


def paginated_payload(items: list, total: int, limit: int, offset: int) -> dict:
    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def like_pattern(query: str) -> str:
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def snippet(text: str | None, query: str, context: int = 90) -> str:
    if not text:
        return ""

    lower_text = text.lower()
    lower_query = query.lower()
    index = lower_text.find(lower_query)
    if index < 0:
        words = [word for word in lower_query.split() if word]
        indexes = [lower_text.find(word) for word in words if lower_text.find(word) >= 0]
        index = min(indexes) if indexes else 0

    start = max(0, index - context)
    end = min(len(text), index + len(query) + context)
    prefix = "..." if start else ""
    suffix = "..." if end < len(text) else ""
    return f"{prefix}{text[start:end].strip()}{suffix}"


def parse_metadata(metadata_json: str | None) -> dict:
    if not metadata_json:
        return {}
    try:
        metadata = json.loads(metadata_json)
    except json.JSONDecodeError:
        return {}
    return metadata if isinstance(metadata, dict) else {}


def parse_json_object(json_text: str | None) -> dict:
    if not json_text:
        return {}
    try:
        value = json.loads(json_text)
    except json.JSONDecodeError:
        return {}
    return value if isinstance(value, dict) else {}


def load_system_runtime() -> str:
    try:
        text = SYSTEM_RUNTIME_PATH.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return FALLBACK_SYSTEM_RUNTIME
    except OSError:
        return FALLBACK_SYSTEM_RUNTIME
    return text or FALLBACK_SYSTEM_RUNTIME


def seed_default_worker_definition(connection: sqlite3.Connection) -> None:
    existing = connection.execute(
        "SELECT id, model_name, model_path FROM worker_definitions WHERE name = ?",
        (WORKER_NAME_SUMMARIZER,),
    ).fetchone()
    if existing:
        if existing["model_name"] and existing["model_path"]:
            return
        try:
            config = get_generation_config()
        except GenerationConfigError:
            return
        connection.execute(
            """
            UPDATE worker_definitions
            SET
                model_name = CASE WHEN model_name = '' THEN ? ELSE model_name END,
                model_path = CASE WHEN model_path = '' THEN ? ELSE model_path END,
                updated_at = ?
            WHERE id = ?
            """,
            (config.model_name, config.model_path, utc_now(), existing["id"]),
        )
        connection.commit()
        return

    try:
        config = get_generation_config()
        model_name = config.model_name
        model_path = config.model_path
    except GenerationConfigError:
        model_name = ""
        model_path = ""

    now = utc_now()
    connection.execute(
        """
        INSERT INTO worker_definitions (
            name, description, input_type, system_prompt, user_prompt_template,
            model_name, model_path, enabled, created_at, updated_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            WORKER_NAME_SUMMARIZER,
            DEFAULT_SUMMARIZER_DESCRIPTION,
            "document",
            SYSTEM_MESSAGE,
            DEFAULT_SUMMARIZER_TEMPLATE,
            model_name,
            model_path,
            now,
            now,
        ),
    )
    connection.commit()


def worker_definition_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["enabled"] = bool(item["enabled"])
    return item


def worker_run_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["output_json"] = parse_json_object(item.get("output_json"))
    return item


def document_summary_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["key_ideas"] = parse_json_array(item.pop("key_ideas_json", None))
    item["notable_terms"] = parse_json_array(item.pop("notable_terms_json", None))
    item["open_questions"] = parse_json_array(item.pop("open_questions_json", None))
    item["possible_related_concepts"] = parse_json_array(item.pop("possible_related_concepts_json", None))
    return item


def embedding_counts(connection: sqlite3.Connection) -> dict:
    total_embeddings = count(connection, "SELECT COUNT(*) FROM chunk_embeddings")
    payload = {
        "chunk_embeddings": total_embeddings,
        "idea_embeddings": count(connection, "SELECT COUNT(*) FROM idea_embeddings"),
        "missing_idea_embeddings": None,
        "missing_embeddings": None,
        "embedding_model_configured": False,
        "embedding_model_name": None,
    }

    try:
        config = get_embedding_config()
    except EmbeddingConfigError:
        return payload

    missing = count(
        connection,
        """
        SELECT COUNT(*)
        FROM chunks
        LEFT JOIN chunk_embeddings ON chunk_embeddings.chunk_id = chunks.id
            AND chunk_embeddings.model_name = ?
            AND chunk_embeddings.model_path = ?
        WHERE chunk_embeddings.id IS NULL
        """,
        (config.model_name, config.model_path),
    )
    missing_ideas = count(
        connection,
        """
        SELECT COUNT(*)
        FROM ideas
        LEFT JOIN idea_embeddings ON idea_embeddings.idea_id = ideas.id
            AND idea_embeddings.model_name = ?
            AND idea_embeddings.model_path = ?
        WHERE idea_embeddings.id IS NULL
        """,
        (config.model_name, config.model_path),
    )
    configured_idea_embeddings = count(
        connection,
        """
        SELECT COUNT(*)
        FROM idea_embeddings
        WHERE model_name = ?
          AND model_path = ?
        """,
        (config.model_name, config.model_path),
    )
    configured_embeddings = count(
        connection,
        """
        SELECT COUNT(*)
        FROM chunk_embeddings
        WHERE model_name = ?
          AND model_path = ?
        """,
        (config.model_name, config.model_path),
    )

    payload.update(
        {
            "chunk_embeddings": configured_embeddings,
            "idea_embeddings": configured_idea_embeddings,
            "missing_idea_embeddings": missing_ideas,
            "missing_embeddings": missing,
            "embedding_model_configured": True,
            "embedding_model_name": config.model_name,
        }
    )
    return payload


def parse_json_array(json_text: str | None) -> list:
    if not json_text:
        return []
    try:
        value = json.loads(json_text)
    except json.JSONDecodeError:
        return []
    return value if isinstance(value, list) else []


def idea_run_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["cancel_requested"] = bool(item["cancel_requested"])
    return item


def idea_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["open_questions"] = parse_json_array(item.pop("open_questions_json", None))
    item["possible_related_terms"] = parse_json_array(item.pop("possible_related_terms_json", None))
    return item


def graph_edge_payload(row: sqlite3.Row) -> dict:
    return dict(row)


def graph_visual_node(
    node_type: str,
    raw_id: int,
    title: str,
    *,
    connection_count: int = 0,
    metadata: dict | None = None,
) -> dict:
    return {
        "id": f"{node_type}:{raw_id}",
        "type": node_type,
        "raw_id": raw_id,
        "label": title,
        "title": title,
        "connection_count": connection_count,
        "metadata": metadata or {},
    }


def graph_visual_edge(
    edge_id: str,
    source: str,
    target: str,
    edge_type: str,
    *,
    label: str | None = None,
    metadata: dict | None = None,
) -> dict:
    return {
        "id": edge_id,
        "source": source,
        "target": target,
        "type": edge_type,
        "label": label or edge_type,
        "metadata": metadata or {},
    }


def relation_suggestion_payload(row: sqlite3.Row) -> dict:
    return dict(row)


def concept_payload(row: sqlite3.Row) -> dict:
    return dict(row)


def concept_member_payload(row: sqlite3.Row) -> dict:
    return dict(row)


def concept_suggestion_payload(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["idea_ids"] = parse_json_array(item.pop("idea_ids_json", None))
    return item


def normalize_graph_confidence(value) -> float:
    if value in ("", None):
        return 1.0
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        raise ValueError("confidence must be a number between 0 and 1")
    if confidence < 0 or confidence > 1:
        raise ValueError("confidence must be between 0 and 1")
    return confidence


def normalize_suggestion_confidence(value) -> float:
    return normalize_graph_confidence(value)


def normalize_concept_confidence(value) -> float:
    return normalize_graph_confidence(value)


def validate_graph_node(connection: sqlite3.Connection, node_type: str, node_id: int) -> None:
    if node_type != "idea":
        raise ValueError("v0 graph only supports node type: idea")
    row = connection.execute("SELECT 1 FROM ideas WHERE id = ?", (node_id,)).fetchone()
    if row is None:
        raise ValueError(f"idea not found: {node_id}")


def idea_relation_text(row: sqlite3.Row) -> str:
    parts = [
        f"Title: {row['title']}",
        f"Type: {row['idea_type']}",
        f"Description: {row['short_description']}",
    ]
    if row["source_text_excerpt"]:
        parts.append(f"Source excerpt: {row['source_text_excerpt']}")
    if row["why_it_matters"]:
        parts.append(f"Why it matters: {row['why_it_matters']}")
    open_questions = parse_json_array(row["open_questions_json"])
    if open_questions:
        parts.append(f"Open questions: {'; '.join(open_questions[:4])}")
    related_terms = parse_json_array(row["possible_related_terms_json"])
    if related_terms:
        parts.append(f"Possible related terms: {'; '.join(related_terms[:8])}")
    return "\n".join(parts)


def relation_candidate_text(row: sqlite3.Row) -> str:
    return " ".join(
        str(value or "")
        for value in (
            row["title"],
            row["idea_type"],
            row["short_description"],
            row["source_text_excerpt"],
            row["why_it_matters"],
            " ".join(parse_json_array(row["possible_related_terms_json"])),
        )
    )


def idea_embedding_text_from_row(row: sqlite3.Row) -> str:
    related_terms = parse_json_array(row["possible_related_terms_json"])
    parts = [
        row["title"],
        row["idea_type"],
        row["short_description"],
        row["why_it_matters"],
        " ".join(str(term) for term in related_terms),
    ]
    return "\n".join(str(part or "").strip() for part in parts if str(part or "").strip())


def relation_tokens(text: str) -> set[str]:
    words = {
        word
        for word in re.findall(r"[a-z0-9_]{4,}", text.lower())
        if word
        not in {
            "this",
            "that",
            "with",
            "from",
            "into",
            "about",
            "which",
            "their",
            "there",
            "would",
            "could",
            "should",
            "because",
        }
    }
    return words


def lexical_relation_score(left: sqlite3.Row, right: sqlite3.Row) -> float:
    left_tokens = relation_tokens(relation_candidate_text(left))
    right_tokens = relation_tokens(relation_candidate_text(right))
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    union = len(left_tokens | right_tokens)
    score = overlap / union
    if left["idea_type"] == right["idea_type"]:
        score += 0.04
    return score


def relation_pair_exists(connection: sqlite3.Connection, source_id: int, target_id: int) -> bool:
    row = connection.execute(
        """
        SELECT 1
        FROM graph_edges
        WHERE source_type = 'idea'
          AND target_type = 'idea'
          AND (
            (source_id = ? AND target_id = ?)
            OR (source_id = ? AND target_id = ?)
          )
        LIMIT 1
        """,
        (source_id, target_id, target_id, source_id),
    ).fetchone()
    if row is not None:
        return True

    row = connection.execute(
        """
        SELECT 1
        FROM idea_relation_suggestions
        WHERE (
            (source_idea_id = ? AND target_idea_id = ?)
            OR (source_idea_id = ? AND target_idea_id = ?)
        )
        LIMIT 1
        """,
        (source_id, target_id, target_id, source_id),
    ).fetchone()
    return row is not None


def get_relation_candidate_pairs(
    connection: sqlite3.Connection,
    *,
    scope: str,
    idea_id: int | None,
    limit: int,
) -> list[tuple[sqlite3.Row, sqlite3.Row]]:
    if scope == "idea":
        selected = connection.execute(
            "SELECT * FROM ideas WHERE id = ?",
            (idea_id,),
        ).fetchone()
        if selected is None:
            raise ValueError("idea not found")
        rows = connection.execute(
            """
            SELECT *
            FROM ideas
            WHERE id <> ?
              AND status IN ('candidate', 'accepted', 'developed')
            ORDER BY updated_at DESC, id DESC
            LIMIT 160
            """,
            (idea_id,),
        ).fetchall()
        candidates = [
            (lexical_relation_score(selected, row), selected, row)
            for row in rows
            if not relation_pair_exists(connection, selected["id"], row["id"])
        ]
    else:
        rows = connection.execute(
            """
            SELECT *
            FROM ideas
            WHERE status IN ('candidate', 'accepted', 'developed')
            ORDER BY updated_at DESC, id DESC
            LIMIT 80
            """
        ).fetchall()
        candidates = []
        for index, left in enumerate(rows):
            for right in rows[index + 1 :]:
                if relation_pair_exists(connection, left["id"], right["id"]):
                    continue
                candidates.append((lexical_relation_score(left, right), left, right))

    candidates.sort(key=lambda item: item[0], reverse=True)
    return [(left, right) for score, left, right in candidates if score > 0][:limit]


def get_embedding_relation_candidate_pairs(
    connection: sqlite3.Connection,
    *,
    idea_id: int,
    limit: int,
) -> list[tuple[sqlite3.Row, sqlite3.Row]] | None:
    try:
        config = get_embedding_config()
    except EmbeddingConfigError:
        return None

    selected = connection.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
    if selected is None:
        raise ValueError("idea not found")

    selected_embedding = connection.execute(
        """
        SELECT dimensions, embedding
        FROM idea_embeddings
        WHERE idea_id = ?
          AND model_name = ?
          AND model_path = ?
        """,
        (idea_id, config.model_name, config.model_path),
    ).fetchone()
    if selected_embedding is None:
        return None

    selected_vector = unpack_embedding(selected_embedding["embedding"])
    rows = connection.execute(
        """
        SELECT
            ideas.*,
            idea_embeddings.dimensions,
            idea_embeddings.embedding
        FROM ideas
        JOIN idea_embeddings ON idea_embeddings.idea_id = ideas.id
            AND idea_embeddings.model_name = ?
            AND idea_embeddings.model_path = ?
        WHERE ideas.id <> ?
          AND ideas.status IN ('candidate', 'accepted', 'developed')
        """,
        (config.model_name, config.model_path, idea_id),
    ).fetchall()

    candidates = []
    for row in rows:
        if relation_pair_exists(connection, selected["id"], row["id"]):
            continue
        vector = unpack_embedding(row["embedding"])
        if row["dimensions"] != selected_embedding["dimensions"] or len(vector) != len(selected_vector):
            continue
        candidates.append((cosine_similarity(selected_vector, vector), selected, row))

    candidates.sort(key=lambda item: item[0], reverse=True)
    return [(left, right) for score, left, right in candidates if score > 0][:limit]


def generate_relation_suggestions_for_pairs(
    pairs: list[tuple[sqlite3.Row, sqlite3.Row]],
    config: GenerationConfig,
) -> tuple[list[dict], int]:
    created = []
    skipped = 0
    for source_idea, target_idea in pairs:
        try:
            output_text = run_generation(
                load_system_runtime(),
                build_relation_prompt(source_idea, target_idea),
                config,
            )
            suggestion = parse_relation_suggestion_output(output_text)
        except Exception:
            raise

        if not suggestion:
            skipped += 1
            continue

        now = utc_now()
        try:
            with db() as connection:
                if relation_pair_exists(connection, source_idea["id"], target_idea["id"]):
                    skipped += 1
                    continue
                cursor = connection.execute(
                    """
                    INSERT INTO idea_relation_suggestions (
                        source_idea_id, target_idea_id, suggested_edge_type,
                        rationale, confidence, status, created_at, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, 'candidate', ?, ?)
                    """,
                    (
                        source_idea["id"],
                        target_idea["id"],
                        suggestion["suggested_edge_type"],
                        suggestion["rationale"],
                        suggestion["confidence"],
                        now,
                        now,
                    ),
                )
                connection.commit()
                row = connection.execute(
                    """
                    SELECT
                        idea_relation_suggestions.*,
                        source_ideas.title AS source_title,
                        source_ideas.idea_type AS source_idea_type,
                        source_ideas.short_description AS source_short_description,
                        target_ideas.title AS target_title,
                        target_ideas.idea_type AS target_idea_type,
                        target_ideas.short_description AS target_short_description
                    FROM idea_relation_suggestions
                    JOIN ideas AS source_ideas ON source_ideas.id = idea_relation_suggestions.source_idea_id
                    JOIN ideas AS target_ideas ON target_ideas.id = idea_relation_suggestions.target_idea_id
                    WHERE idea_relation_suggestions.id = ?
                    """,
                    (int(cursor.lastrowid),),
                ).fetchone()
                created.append(relation_suggestion_payload(row))
        except sqlite3.IntegrityError:
            skipped += 1

    return created, skipped


def build_relation_prompt(source_idea: sqlite3.Row, target_idea: sqlite3.Row) -> str:
    return (
        RELATION_USER_TEMPLATE.replace("{{idea_a}}", idea_relation_text(source_idea))
        .replace("{{idea_b}}", idea_relation_text(target_idea))
    )


def parse_relation_suggestion_output(output_text: str) -> dict | None:
    parsed = extract_json_object(output_text)
    if not parsed:
        return None
    relationship = clean_idea_text(parsed.get("relationship")).lower()
    if relationship == "none" or relationship not in SUGGESTED_EDGE_TYPES:
        return None
    rationale = clean_idea_text(parsed.get("rationale"))
    confidence = normalize_confidence(parsed.get("confidence"))
    if confidence <= 0:
        return None
    return {
        "suggested_edge_type": relationship,
        "rationale": rationale,
        "confidence": confidence,
    }


def get_unprocessed_chunk_rows(
    connection: sqlite3.Connection,
    scope_type: str,
    scope_id: int | None,
) -> list[sqlite3.Row]:
    params: list[int] = []
    document_clause = ""
    if scope_type == "document":
        document_clause = "AND documents.id = ?"
        params.append(int(scope_id))

    return connection.execute(
        f"""
        SELECT
            chunks.id AS chunk_id,
            chunks.document_id,
            chunks.chunk_index,
            chunks.text,
            documents.raw_file_id,
            documents.title,
            raw_files.original_path
        FROM chunks
        JOIN documents ON documents.id = chunks.document_id
        JOIN raw_files ON raw_files.id = documents.raw_file_id
        WHERE NOT EXISTS (
            SELECT 1
            FROM idea_sources
            WHERE idea_sources.chunk_id = chunks.id
        )
        {document_clause}
        ORDER BY documents.id, chunks.chunk_index
        """,
        tuple(params),
    ).fetchall()


def build_idea_prompt(chunk_text: str) -> str:
    return IDEA_USER_TEMPLATE.replace("{{chunk_text}}", chunk_text)


def clean_idea_text(value) -> str:
    return " ".join(str(value or "").split()).strip()


def clean_idea_list(value) -> list[str]:
    if isinstance(value, list):
        return [clean_idea_text(item) for item in value if clean_idea_text(item)]
    if isinstance(value, str) and clean_idea_text(value):
        return [clean_idea_text(value)]
    return []


def normalize_confidence(value) -> float:
    try:
        confidence = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, confidence))


def parse_ideas_output(output_text: str) -> list[dict]:
    parsed = extract_json_object(output_text)
    if not parsed:
        return []
    raw_ideas = parsed.get("ideas", [])
    if not isinstance(raw_ideas, list):
        return []

    ideas = []
    for raw in raw_ideas:
        if not isinstance(raw, dict):
            continue
        title = clean_idea_text(raw.get("title"))
        description = clean_idea_text(raw.get("short_description"))
        excerpt = clean_idea_text(raw.get("source_text_excerpt"))
        if not title or not description or not excerpt:
            continue
        idea_type = clean_idea_text(raw.get("idea_type")).lower()
        if idea_type not in IDEA_TYPES:
            idea_type = "observation"
        ideas.append(
            {
                "title": title,
                "idea_type": idea_type,
                "short_description": description,
                "source_text_excerpt": excerpt,
                "why_it_matters": clean_idea_text(raw.get("why_it_matters")),
                "confidence": normalize_confidence(raw.get("confidence")),
                "open_questions": clean_idea_list(raw.get("open_questions")),
                "possible_related_terms": clean_idea_list(raw.get("possible_related_terms")),
            }
        )
    return ideas


def save_extracted_ideas(
    connection: sqlite3.Connection,
    *,
    run_id: int,
    chunk_row: sqlite3.Row,
    ideas: list[dict],
) -> None:
    now = utc_now()
    for idea in ideas:
        cursor = connection.execute(
            """
            INSERT INTO ideas (
                title, idea_type, short_description, source_text_excerpt,
                why_it_matters, confidence, status, open_questions_json,
                possible_related_terms_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'candidate', ?, ?, ?, ?)
            """,
            (
                idea["title"],
                idea["idea_type"],
                idea["short_description"],
                idea["source_text_excerpt"],
                idea["why_it_matters"],
                idea["confidence"],
                json.dumps(idea["open_questions"], sort_keys=True),
                json.dumps(idea["possible_related_terms"], sort_keys=True),
                now,
                now,
            ),
        )
        idea_id = int(cursor.lastrowid)
        connection.execute(
            """
            INSERT INTO idea_sources (
                idea_id, extraction_run_id, raw_file_id, document_id, chunk_id, source_path, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                idea_id,
                run_id,
                chunk_row["raw_file_id"],
                chunk_row["document_id"],
                chunk_row["chunk_id"],
                chunk_row["original_path"],
                now,
            ),
        )


def run_idea_extraction(run_id: int) -> None:
    with idea_extraction_lock:
        status = "success"
        error_message = None
        try:
            config = get_generation_config()
            with connect(DB_PATH) as connection:
                init_db(connection, SCHEMA_PATH)
                run = connection.execute(
                    "SELECT scope_type, scope_id FROM idea_extraction_runs WHERE id = ?",
                    (run_id,),
                ).fetchone()
                if run is None:
                    return
                chunk_rows = get_unprocessed_chunk_rows(connection, run["scope_type"], run["scope_id"])

            for chunk_row in chunk_rows:
                with connect(DB_PATH) as connection:
                    cancel_row = connection.execute(
                        "SELECT cancel_requested FROM idea_extraction_runs WHERE id = ?",
                        (run_id,),
                    ).fetchone()
                    if cancel_row and cancel_row["cancel_requested"]:
                        status = "canceled"
                        break

                output_text = run_generation(
                    load_system_runtime(),
                    build_idea_prompt(chunk_row["text"]),
                    config,
                )
                ideas = parse_ideas_output(output_text)

                with connect(DB_PATH) as connection:
                    save_extracted_ideas(connection, run_id=run_id, chunk_row=chunk_row, ideas=ideas)
                    connection.execute(
                        """
                        UPDATE idea_extraction_runs
                        SET processed_chunks = processed_chunks + 1
                        WHERE id = ?
                        """,
                        (run_id,),
                    )
                    connection.commit()
        except Exception as exc:
            status = "failure"
            error_message = str(exc)

        with connect(DB_PATH) as connection:
            connection.execute(
                """
                UPDATE idea_extraction_runs
                SET status = ?, error_message = ?, finished_at = ?
                WHERE id = ?
                """,
                (status, error_message, utc_now(), run_id),
            )
            connection.commit()


@app.get("/stats")
def stats():
    with db() as connection:
        payload = {
            "raw_files": count(connection, "SELECT COUNT(*) FROM raw_files"),
            "documents": count(connection, "SELECT COUNT(*) FROM documents"),
            "chunks": count(connection, "SELECT COUNT(*) FROM chunks"),
            "processing_runs": count(connection, "SELECT COUNT(*) FROM processing_runs"),
            "failed_runs": count(
                connection,
                "SELECT COUNT(*) FROM processing_runs WHERE status = ?",
                ("failure",),
            ),
            "duplicates_skipped": count(
                connection,
                "SELECT COUNT(*) FROM processing_runs WHERE status = ?",
                ("skipped_duplicate",),
            ),
            "ideas": count(connection, "SELECT COUNT(*) FROM ideas"),
            "idea_extraction_runs": count(connection, "SELECT COUNT(*) FROM idea_extraction_runs"),
            "graph_edges": count(connection, "SELECT COUNT(*) FROM graph_edges"),
            "relation_suggestions": count(connection, "SELECT COUNT(*) FROM idea_relation_suggestions"),
            "concepts": count(connection, "SELECT COUNT(*) FROM concepts"),
        }
        payload.update(embedding_counts(connection))
    return jsonify(payload)


@app.post("/embeddings/backfill")
def embeddings_backfill():
    body = request.get_json(silent=True) or {}
    limit = body.get("limit")
    if limit in ("", None):
        limit = None
    else:
        try:
            limit = max(1, int(limit))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "limit must be an integer"}), 400

    try:
        result = backfill_embeddings(
            db_path=DB_PATH,
            schema_path=SCHEMA_PATH,
            limit=limit,
            verbose=False,
        )
    except EmbeddingConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    with db() as connection:
        stats_payload = embedding_counts(connection)

    return jsonify({"ok": True, "result": result.to_dict(), "stats": stats_payload})


@app.post("/ideas/embeddings/backfill")
def ideas_embeddings_backfill():
    body = request.get_json(silent=True) or {}
    limit = body.get("limit")
    if limit in ("", None):
        limit = None
    else:
        try:
            limit = max(1, int(limit))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "limit must be an integer"}), 400

    try:
        result = backfill_idea_embeddings(
            db_path=DB_PATH,
            schema_path=SCHEMA_PATH,
            limit=limit,
            verbose=False,
        )
    except EmbeddingConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    with db() as connection:
        stats_payload = embedding_counts(connection)

    return jsonify({"ok": True, "result": result.to_dict(), "stats": stats_payload})


@app.get("/files")
def files():
    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                raw_files.id AS raw_file_id,
                raw_files.filename,
                raw_files.extension,
                raw_files.original_path,
                raw_files.imported_at,
                documents.id AS document_id,
                documents.title,
                documents.source_type,
                documents.metadata_json,
                COUNT(chunks.id) AS chunk_count,
                (
                    SELECT COUNT(*)
                    FROM document_summaries
                    WHERE document_summaries.document_id = documents.id
                ) AS summary_count,
                (
                    SELECT COUNT(*)
                    FROM idea_sources
                    WHERE idea_sources.document_id = documents.id
                ) AS idea_count,
                (
                    SELECT COUNT(*)
                    FROM graph_edges
                    WHERE graph_edges.source_type = 'idea'
                      AND graph_edges.source_id IN (
                        SELECT idea_id FROM idea_sources WHERE document_id = documents.id
                      )
                ) + (
                    SELECT COUNT(*)
                    FROM graph_edges
                    WHERE graph_edges.target_type = 'idea'
                      AND graph_edges.target_id IN (
                        SELECT idea_id FROM idea_sources WHERE document_id = documents.id
                      )
                ) AS graph_connection_count,
                (
                    SELECT COUNT(*)
                    FROM concept_members
                    WHERE concept_members.idea_id IN (
                        SELECT idea_id FROM idea_sources WHERE document_id = documents.id
                    )
                ) AS concept_membership_count,
                (
                    SELECT processing_runs.status
                    FROM processing_runs
                    WHERE processing_runs.raw_file_id = raw_files.id
                    ORDER BY processing_runs.finished_at DESC, processing_runs.id DESC
                    LIMIT 1
                ) AS status
            FROM raw_files
            LEFT JOIN documents ON documents.raw_file_id = raw_files.id
            LEFT JOIN chunks ON chunks.document_id = documents.id
            GROUP BY raw_files.id, documents.id
            ORDER BY raw_files.imported_at DESC, raw_files.id DESC
            """
        ).fetchall()

    payload = []
    for row in rows:
        item = dict(row)
        metadata = parse_metadata(item.pop("metadata_json", None))
        item["metadata"] = metadata
        item["pdf_low_text"] = item.get("source_type") == "pdf" and bool(metadata.get("low_text"))
        item["pdf_warning"] = metadata.get("warning") if item["pdf_low_text"] else None
        item["pdf_page_count"] = metadata.get("page_count") if item.get("source_type") == "pdf" else None
        item["pdf_extracted_char_count"] = (
            metadata.get("extracted_char_count") if item.get("source_type") == "pdf" else None
        )
        payload.append(item)

    return jsonify(payload)


@app.post("/workers/summarize-document")
def summarize_document():
    body = request.get_json(silent=True) or {}
    try:
        document_id = int(body.get("document_id"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "document_id is required"}), 400

    with db() as connection:
        definition = connection.execute(
            "SELECT id FROM worker_definitions WHERE name = ?",
            (WORKER_NAME_SUMMARIZER,),
        ).fetchone()
    if definition is None:
        return jsonify({"ok": False, "error": "default summarizer worker definition not found"}), 404

    return run_worker_definition(definition["id"], "document", document_id)


@app.get("/workers/definitions")
def worker_definitions():
    input_type = request.args.get("input_type")
    enabled = request.args.get("enabled")
    query = "SELECT * FROM worker_definitions"
    clauses = []
    params = []
    if input_type:
        clauses.append("input_type = ?")
        params.append(input_type)
    if enabled in {"0", "1"}:
        clauses.append("enabled = ?")
        params.append(int(enabled))
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY enabled DESC, name"

    with db() as connection:
        seed_default_worker_definition(connection)
        rows = connection.execute(query, params).fetchall()

    return jsonify([worker_definition_payload(row) for row in rows])


@app.post("/workers/definitions")
def create_worker_definition():
    body = request.get_json(silent=True) or {}
    required = ["name", "input_type", "system_prompt", "user_prompt_template"]
    missing = [field for field in required if not str(body.get(field, "")).strip()]
    if missing:
        return jsonify({"ok": False, "error": f"missing required fields: {', '.join(missing)}"}), 400

    now = utc_now()
    try:
        with db() as connection:
            cursor = connection.execute(
                """
                INSERT INTO worker_definitions (
                    name, description, input_type, system_prompt, user_prompt_template,
                    model_name, model_path, enabled, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(body["name"]).strip(),
                    str(body.get("description", "")).strip(),
                    str(body["input_type"]).strip(),
                    str(body["system_prompt"]).strip(),
                    str(body["user_prompt_template"]).strip(),
                    str(body.get("model_name", "")).strip(),
                    str(body.get("model_path", "")).strip(),
                    1 if body.get("enabled", True) else 0,
                    now,
                    now,
                ),
            )
            connection.commit()
            row = connection.execute(
                "SELECT * FROM worker_definitions WHERE id = ?",
                (int(cursor.lastrowid),),
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "worker_definition": worker_definition_payload(row)})


@app.put("/workers/definitions/<int:definition_id>")
def update_worker_definition(definition_id: int):
    body = request.get_json(silent=True) or {}
    allowed = [
        "name",
        "description",
        "input_type",
        "system_prompt",
        "user_prompt_template",
        "model_name",
        "model_path",
        "enabled",
    ]
    updates = []
    params = []
    for field in allowed:
        if field not in body:
            continue
        updates.append(f"{field} = ?")
        if field == "enabled":
            params.append(1 if body[field] else 0)
        else:
            params.append(str(body[field]).strip())
    if not updates:
        return jsonify({"ok": False, "error": "no fields to update"}), 400

    updates.append("updated_at = ?")
    params.append(utc_now())
    params.append(definition_id)

    try:
        with db() as connection:
            cursor = connection.execute(
                f"UPDATE worker_definitions SET {', '.join(updates)} WHERE id = ?",
                params,
            )
            if cursor.rowcount == 0:
                return jsonify({"ok": False, "error": "worker definition not found"}), 404
            connection.commit()
            row = connection.execute(
                "SELECT * FROM worker_definitions WHERE id = ?",
                (definition_id,),
            ).fetchone()
    except sqlite3.IntegrityError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "worker_definition": worker_definition_payload(row)})


@app.get("/workers/runs")
def worker_runs():
    document_id = request.args.get("document_id")
    if not document_id:
        return jsonify({"error": "document_id is required"}), 400
    try:
        input_id = int(document_id)
    except ValueError:
        return jsonify({"error": "document_id must be an integer"}), 400

    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                worker_runs.id, worker_runs.worker_definition_id, worker_runs.worker_name,
                worker_runs.model_name, worker_runs.model_path, worker_runs.input_type,
                worker_runs.input_id, worker_runs.output_text, worker_runs.output_json,
                worker_runs.status, worker_runs.error_message, worker_runs.created_at,
                worker_runs.finished_at, worker_definitions.name AS definition_name
            FROM worker_runs
            LEFT JOIN worker_definitions ON worker_definitions.id = worker_runs.worker_definition_id
            WHERE worker_runs.input_type = 'document'
              AND worker_runs.input_id = ?
            ORDER BY worker_runs.created_at DESC, worker_runs.id DESC
            """,
            (input_id,),
        ).fetchall()

    return jsonify([worker_run_payload(row) for row in rows])


@app.post("/workers/run")
def run_worker():
    body = request.get_json(silent=True) or {}
    try:
        worker_definition_id = int(body.get("worker_definition_id"))
        input_id = int(body.get("input_id"))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "worker_definition_id and input_id are required"}), 400
    input_type = str(body.get("input_type", "")).strip()
    if input_type != "document":
        return jsonify({"ok": False, "error": "only input_type=document is supported"}), 400

    return run_worker_definition(worker_definition_id, input_type, input_id)


def run_worker_definition(worker_definition_id: int, input_type: str, input_id: int):
    if input_type != "document":
        return jsonify({"ok": False, "error": "only input_type=document is supported"}), 400

    with db() as connection:
        definition = connection.execute(
            "SELECT * FROM worker_definitions WHERE id = ?",
            (worker_definition_id,),
        ).fetchone()
        if definition is None:
            return jsonify({"ok": False, "error": "worker definition not found"}), 404
        if not definition["enabled"]:
            return jsonify({"ok": False, "error": "worker definition is disabled"}), 400

        row = connection.execute(
            """
            SELECT documents.id, documents.title, documents.normalized_text, raw_files.original_path
            FROM documents
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE documents.id = ?
            """,
            (input_id,),
        ).fetchone()

    if row is None:
        return jsonify({"ok": False, "error": "document not found"}), 404

    if not definition["model_name"] or not definition["model_path"]:
        return jsonify({"ok": False, "error": "worker definition requires model_name and model_path"}), 400
    if not Path(definition["model_path"]).is_file():
        return jsonify({"ok": False, "error": f"model_path not found: {definition['model_path']}"}), 400

    config = GenerationConfig(model_path=definition["model_path"], model_name=definition["model_name"])
    prompt_user = fill_document_template(
        definition["user_prompt_template"],
        document_title=row["title"],
        source_path=row["original_path"],
        document_text=row["normalized_text"],
    )
    created_at = utc_now()

    try:
        output_text = run_generation(definition["system_prompt"], prompt_user, config)
        output_json = output_json_dumps(output_text)
        status = "success"
        error_message = None
    except Exception as exc:
        output_text = None
        output_json = None
        status = "failure"
        error_message = str(exc)

    finished_at = utc_now()
    with db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO worker_runs (
                worker_definition_id, worker_name, model_name, model_path, input_type, input_id,
                prompt_system, prompt_user, output_text, output_json,
                status, error_message, created_at, finished_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                definition["id"],
                definition["name"],
                config.model_name,
                config.model_path,
                "document",
                input_id,
                definition["system_prompt"],
                prompt_user,
                output_text,
                output_json,
                status,
                error_message,
                created_at,
                finished_at,
            ),
        )
        worker_run_id = int(cursor.lastrowid)
        connection.commit()

    payload = {
        "id": worker_run_id,
        "worker_definition_id": definition["id"],
        "worker_name": definition["name"],
        "model_name": config.model_name,
        "model_path": config.model_path,
        "input_type": "document",
        "input_id": input_id,
        "output_text": output_text,
        "output_json": parse_json_object(output_json),
        "status": status,
        "error_message": error_message,
        "created_at": created_at,
        "finished_at": finished_at,
    }

    if status == "failure":
        return jsonify({"ok": False, "error": error_message, "worker_run": payload}), 500
    return jsonify({"ok": True, "worker_run": payload})


@app.get("/search")
def search():
    query = str(request.args.get("q", "")).strip()
    if not query:
        return jsonify({"query": query, "results": []})

    pattern = like_pattern(query)
    results = []

    with db() as connection:
        file_rows = connection.execute(
            """
            SELECT
                raw_files.id AS raw_file_id,
                raw_files.filename,
                raw_files.original_path,
                documents.id AS document_id
            FROM raw_files
            LEFT JOIN documents ON documents.raw_file_id = raw_files.id
            WHERE raw_files.filename LIKE ? ESCAPE '\\'
               OR raw_files.original_path LIKE ? ESCAPE '\\'
            LIMIT 50
            """,
            (pattern, pattern),
        ).fetchall()

        document_rows = connection.execute(
            """
            SELECT
                documents.id AS document_id,
                documents.raw_file_id,
                documents.title,
                documents.normalized_text,
                raw_files.filename,
                raw_files.original_path
            FROM documents
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE documents.title LIKE ? ESCAPE '\\'
               OR documents.normalized_text LIKE ? ESCAPE '\\'
            LIMIT 50
            """,
            (pattern, pattern),
        ).fetchall()

        chunk_rows = connection.execute(
            """
            SELECT
                chunks.id AS chunk_id,
                chunks.document_id,
                chunks.chunk_index,
                chunks.text,
                documents.raw_file_id,
                documents.title,
                raw_files.filename,
                raw_files.original_path
            FROM chunks
            JOIN documents ON documents.id = chunks.document_id
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE chunks.text LIKE ? ESCAPE '\\'
            LIMIT 100
            """,
            (pattern,),
        ).fetchall()

    for row in file_rows:
        path_matches = query.lower() in row["original_path"].lower()
        results.append(
            {
                "result_type": "file",
                "raw_file_id": row["raw_file_id"],
                "document_id": row["document_id"],
                "chunk_id": None,
                "title": row["filename"],
                "filename": row["filename"],
                "source_path": row["original_path"],
                "snippet": snippet(row["original_path"] if path_matches else row["filename"], query),
                "score": 300 if not path_matches else 240,
            }
        )

    for row in document_rows:
        title_matches = query.lower() in row["title"].lower()
        results.append(
            {
                "result_type": "document",
                "raw_file_id": row["raw_file_id"],
                "document_id": row["document_id"],
                "chunk_id": None,
                "title": row["title"],
                "filename": row["filename"],
                "source_path": row["original_path"],
                "snippet": snippet(row["title"] if title_matches else row["normalized_text"], query),
                "score": 280 if title_matches else 180,
            }
        )

    for row in chunk_rows:
        results.append(
            {
                "result_type": "chunk",
                "raw_file_id": row["raw_file_id"],
                "document_id": row["document_id"],
                "chunk_id": row["chunk_id"],
                "title": f"{row['title']} / chunk {row['chunk_index']}",
                "filename": row["filename"],
                "source_path": row["original_path"],
                "snippet": snippet(row["text"], query),
                "score": 140,
            }
        )

    results.sort(key=lambda result: (-result["score"], result["title"].lower(), result["source_path"]))
    return jsonify({"query": query, "results": results[:100]})


@app.get("/semantic-search")
def semantic_search():
    query = str(request.args.get("q", "")).strip()
    limit_arg = request.args.get("limit", "20")
    try:
        limit = max(1, min(100, int(limit_arg)))
    except ValueError:
        return jsonify({"error": "limit must be an integer"}), 400

    if not query:
        return jsonify({"query": query, "results": []})

    try:
        config = get_embedding_config()
        query_embedding = embed_text(query, config)
    except EmbeddingConfigError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                chunk_embeddings.chunk_id,
                chunk_embeddings.dimensions,
                chunk_embeddings.embedding,
                chunks.document_id,
                chunks.text,
                documents.title,
                raw_files.original_path
            FROM chunk_embeddings
            JOIN chunks ON chunks.id = chunk_embeddings.chunk_id
            JOIN documents ON documents.id = chunks.document_id
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE chunk_embeddings.model_name = ?
              AND chunk_embeddings.model_path = ?
            """,
            (config.model_name, config.model_path),
        ).fetchall()

    results = []
    for row in rows:
        vector = unpack_embedding(row["embedding"])
        if row["dimensions"] != len(query_embedding) or len(vector) != len(query_embedding):
            continue
        similarity = cosine_similarity(query_embedding, vector)
        results.append(
            {
                "chunk_id": row["chunk_id"],
                "document_id": row["document_id"],
                "title": row["title"],
                "source_path": row["original_path"],
                "similarity": similarity,
                "snippet": snippet(row["text"], query),
            }
        )

    results.sort(key=lambda result: result["similarity"], reverse=True)
    return jsonify({"query": query, "results": results[:limit]})


@app.post("/ideas/extract")
def ideas_extract():
    body = request.get_json(silent=True) or {}
    scope_type = str(body.get("scope_type", "")).strip()
    if scope_type not in {"document", "all_unprocessed"}:
        return jsonify({"ok": False, "error": "scope_type must be document or all_unprocessed"}), 400

    scope_id = None
    if scope_type == "document":
        try:
            scope_id = int(body.get("scope_id"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "scope_id is required for scope_type=document"}), 400

    try:
        config = get_generation_config()
    except GenerationConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    with db() as connection:
        active = connection.execute(
            """
            SELECT id
            FROM idea_extraction_runs
            WHERE status = 'running'
            ORDER BY started_at DESC, id DESC
            LIMIT 1
            """
        ).fetchone()
        if active is not None:
            return jsonify({"ok": False, "error": f"idea extraction run {active['id']} is already running"}), 409

        if scope_type == "document":
            document_exists = connection.execute(
                "SELECT 1 FROM documents WHERE id = ?",
                (scope_id,),
            ).fetchone()
            if document_exists is None:
                return jsonify({"ok": False, "error": "document not found"}), 404

        chunk_rows = get_unprocessed_chunk_rows(connection, scope_type, scope_id)
        now = utc_now()
        cursor = connection.execute(
            """
            INSERT INTO idea_extraction_runs (
                scope_type, scope_id, model_name, model_path, status, cancel_requested,
                total_chunks, processed_chunks, error_message, started_at, finished_at
            )
            VALUES (?, ?, ?, ?, ?, 0, ?, 0, NULL, ?, ?)
            """,
            (
                scope_type,
                scope_id,
                config.model_name,
                config.model_path,
                "success" if not chunk_rows else "running",
                len(chunk_rows),
                now,
                now if not chunk_rows else None,
            ),
        )
        run_id = int(cursor.lastrowid)
        connection.commit()
        run_row = connection.execute(
            "SELECT * FROM idea_extraction_runs WHERE id = ?",
            (run_id,),
        ).fetchone()

    if chunk_rows:
        Thread(target=run_idea_extraction, args=(run_id,), daemon=True).start()

    return jsonify({"ok": True, "run": idea_run_payload(run_row)})


@app.get("/ideas/extraction-runs")
def idea_extraction_runs():
    with db() as connection:
        rows = connection.execute(
            """
            SELECT *
            FROM idea_extraction_runs
            ORDER BY started_at DESC, id DESC
            LIMIT 20
            """
        ).fetchall()
    return jsonify([idea_run_payload(row) for row in rows])


@app.post("/ideas/extraction-runs/<int:run_id>/cancel")
def cancel_idea_extraction_run(run_id: int):
    with db() as connection:
        cursor = connection.execute(
            """
            UPDATE idea_extraction_runs
            SET cancel_requested = 1
            WHERE id = ?
              AND status = 'running'
            """,
            (run_id,),
        )
        if cursor.rowcount == 0:
            row = connection.execute(
                "SELECT * FROM idea_extraction_runs WHERE id = ?",
                (run_id,),
            ).fetchone()
            if row is None:
                return jsonify({"ok": False, "error": "idea extraction run not found"}), 404
            return jsonify({"ok": False, "error": f"run is already {row['status']}", "run": idea_run_payload(row)}), 400
        connection.commit()
        row = connection.execute(
            "SELECT * FROM idea_extraction_runs WHERE id = ?",
            (run_id,),
        ).fetchone()
    return jsonify({"ok": True, "run": idea_run_payload(row)})


@app.get("/ideas")
def ideas():
    try:
        limit, offset = pagination_args(default_limit=200 if request.args.get("document_id") else 50, max_limit=500)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    idea_type = str(request.args.get("idea_type", "")).strip()
    status = str(request.args.get("status", "")).strip()
    document_id = str(request.args.get("document_id", "")).strip()
    query = str(request.args.get("q", "")).strip()
    clauses = []
    params = []
    if idea_type:
        clauses.append("ideas.idea_type = ?")
        params.append(idea_type)
    if status:
        clauses.append("ideas.status = ?")
        params.append(status)
    if document_id:
        try:
            params.append(int(document_id))
        except ValueError:
            return jsonify({"error": "document_id must be an integer"}), 400
        clauses.append("idea_sources.document_id = ?")
    if query:
        pattern = like_pattern(query)
        clauses.append(
            """
            (
                ideas.title LIKE ? ESCAPE '\\'
                OR ideas.short_description LIKE ? ESCAPE '\\'
                OR ideas.source_text_excerpt LIKE ? ESCAPE '\\'
                OR ideas.idea_type LIKE ? ESCAPE '\\'
                OR ideas.why_it_matters LIKE ? ESCAPE '\\'
                OR ideas.possible_related_terms_json LIKE ? ESCAPE '\\'
            )
            """
        )
        params.extend([pattern, pattern, pattern, pattern, pattern, pattern])

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db() as connection:
        total = count(
            connection,
            f"""
            SELECT COUNT(*)
            FROM (
                SELECT ideas.id
                FROM ideas
                LEFT JOIN idea_sources ON idea_sources.idea_id = ideas.id
                {where}
                GROUP BY ideas.id
            )
            """,
            tuple(params),
        )
        rows = connection.execute(
            f"""
            SELECT
                ideas.id, ideas.title, ideas.idea_type, ideas.short_description,
                ideas.source_text_excerpt, ideas.why_it_matters, ideas.confidence,
                ideas.status, ideas.open_questions_json, ideas.possible_related_terms_json,
                ideas.created_at, ideas.updated_at,
                idea_sources.document_id, idea_sources.chunk_id, idea_sources.source_path,
                documents.title AS document_title
            FROM ideas
            LEFT JOIN idea_sources ON idea_sources.idea_id = ideas.id
            LEFT JOIN documents ON documents.id = idea_sources.document_id
            {where}
            GROUP BY ideas.id
            ORDER BY ideas.created_at DESC, ideas.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params + [limit, offset]),
        ).fetchall()
    return jsonify(paginated_payload([idea_payload(row) for row in rows], total, limit, offset))


@app.get("/ideas/semantic-search")
def ideas_semantic_search():
    query = str(request.args.get("q", "")).strip()
    try:
        limit = max(1, min(100, int(request.args.get("limit", 20))))
    except ValueError:
        return jsonify({"error": "limit must be an integer"}), 400
    if not query:
        return jsonify({"query": query, "results": []})

    try:
        config = get_embedding_config()
        query_embedding = embed_text(query, config)
    except EmbeddingConfigError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                ideas.id,
                idea_embeddings.idea_id,
                idea_embeddings.dimensions,
                idea_embeddings.embedding,
                ideas.title, ideas.idea_type, ideas.short_description,
                ideas.source_text_excerpt, ideas.why_it_matters, ideas.confidence,
                ideas.status, ideas.open_questions_json, ideas.possible_related_terms_json,
                ideas.created_at, ideas.updated_at,
                idea_sources.document_id, idea_sources.chunk_id, idea_sources.source_path,
                documents.title AS document_title
            FROM idea_embeddings
            JOIN ideas ON ideas.id = idea_embeddings.idea_id
            LEFT JOIN idea_sources ON idea_sources.idea_id = ideas.id
            LEFT JOIN documents ON documents.id = idea_sources.document_id
            WHERE idea_embeddings.model_name = ?
              AND idea_embeddings.model_path = ?
            GROUP BY ideas.id
            """,
            (config.model_name, config.model_path),
        ).fetchall()

    results = []
    for row in rows:
        vector = unpack_embedding(row["embedding"])
        if row["dimensions"] != len(query_embedding) or len(vector) != len(query_embedding):
            continue
        item = idea_payload(row)
        item["similarity"] = cosine_similarity(query_embedding, vector)
        results.append(item)

    results.sort(key=lambda item: item["similarity"], reverse=True)
    return jsonify({"query": query, "results": results[:limit]})


@app.get("/ideas/<int:idea_id>")
def idea_detail(idea_id: int):
    with db() as connection:
        row = connection.execute(
            """
            SELECT
                ideas.id, ideas.title, ideas.idea_type, ideas.short_description,
                ideas.source_text_excerpt, ideas.why_it_matters, ideas.confidence,
                ideas.status, ideas.open_questions_json, ideas.possible_related_terms_json,
                ideas.created_at, ideas.updated_at
            FROM ideas
            WHERE ideas.id = ?
            """,
            (idea_id,),
        ).fetchone()
        if row is None:
            return jsonify({"error": "idea not found"}), 404
        source_rows = connection.execute(
            """
            SELECT
                idea_sources.id, idea_sources.extraction_run_id, idea_sources.raw_file_id,
                idea_sources.document_id, idea_sources.chunk_id, idea_sources.source_path,
                idea_sources.created_at, documents.title AS document_title,
                chunks.chunk_index, chunks.text AS chunk_text
            FROM idea_sources
            JOIN documents ON documents.id = idea_sources.document_id
            JOIN chunks ON chunks.id = idea_sources.chunk_id
            WHERE idea_sources.idea_id = ?
            ORDER BY idea_sources.created_at DESC, idea_sources.id DESC
            """,
            (idea_id,),
        ).fetchall()
        suggestion_rows = connection.execute(
            """
            SELECT
                idea_relation_suggestions.*,
                source_ideas.title AS source_title,
                source_ideas.short_description AS source_short_description,
                target_ideas.title AS target_title,
                target_ideas.short_description AS target_short_description
            FROM idea_relation_suggestions
            JOIN ideas AS source_ideas ON source_ideas.id = idea_relation_suggestions.source_idea_id
            JOIN ideas AS target_ideas ON target_ideas.id = idea_relation_suggestions.target_idea_id
            WHERE idea_relation_suggestions.source_idea_id = ?
               OR idea_relation_suggestions.target_idea_id = ?
            ORDER BY
                CASE idea_relation_suggestions.status
                    WHEN 'candidate' THEN 0
                    WHEN 'ignored' THEN 1
                    WHEN 'accepted' THEN 2
                    ELSE 3
                END,
                idea_relation_suggestions.updated_at DESC,
                idea_relation_suggestions.id DESC
            LIMIT 50
            """,
            (idea_id, idea_id),
        ).fetchall()
        concept_rows = connection.execute(
            """
            SELECT
                concept_members.*,
                concepts.title AS concept_title,
                concepts.description AS concept_description,
                concepts.concept_type,
                concepts.status AS concept_status
            FROM concept_members
            JOIN concepts ON concepts.id = concept_members.concept_id
            WHERE concept_members.idea_id = ?
            ORDER BY concept_members.updated_at DESC, concept_members.id DESC
            """,
            (idea_id,),
        ).fetchall()

    payload = idea_payload(row)
    payload["sources"] = [dict(source_row) for source_row in source_rows]
    payload["relation_suggestions"] = [relation_suggestion_payload(source_row) for source_row in suggestion_rows]
    payload["concept_memberships"] = [concept_member_payload(concept_row) for concept_row in concept_rows]
    return jsonify(payload)


@app.post("/ideas/suggest-relations")
def suggest_relations():
    body = request.get_json(silent=True) or {}
    scope = str(body.get("scope", "all")).strip()
    if scope not in {"all", "idea"}:
        return jsonify({"ok": False, "error": "scope must be all or idea"}), 400

    idea_id = None
    if scope == "idea":
        try:
            idea_id = int(body.get("idea_id"))
        except (TypeError, ValueError):
            return jsonify({"ok": False, "error": "idea_id is required when scope=idea"}), 400

    try:
        limit = max(1, min(100, int(body.get("limit", 20))))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "limit must be an integer"}), 400

    try:
        config = get_generation_config()
    except GenerationConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    try:
        with db() as connection:
            pairs = get_relation_candidate_pairs(connection, scope=scope, idea_id=idea_id, limit=limit)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404

    try:
        created, skipped = generate_relation_suggestions_for_pairs(pairs, config)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc), "created": [], "skipped": 0}), 500

    return jsonify({"ok": True, "created": created, "created_count": len(created), "skipped_count": skipped})


@app.post("/ideas/<int:idea_id>/scan-related")
def scan_related_ideas(idea_id: int):
    body = request.get_json(silent=True) or {}
    try:
        limit = max(1, min(50, int(body.get("limit", 12))))
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "limit must be an integer"}), 400

    try:
        config = get_generation_config()
    except GenerationConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    try:
        with db() as connection:
            pairs = get_embedding_relation_candidate_pairs(connection, idea_id=idea_id, limit=limit)
            if pairs is None:
                pairs = get_relation_candidate_pairs(connection, scope="idea", idea_id=idea_id, limit=limit)
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 404

    try:
        created, skipped = generate_relation_suggestions_for_pairs(pairs, config)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc), "created": [], "skipped": 0}), 500

    with db() as connection:
        rows = connection.execute(
            """
            SELECT
                idea_relation_suggestions.*,
                source_ideas.title AS source_title,
                source_ideas.short_description AS source_short_description,
                target_ideas.title AS target_title,
                target_ideas.short_description AS target_short_description
            FROM idea_relation_suggestions
            JOIN ideas AS source_ideas ON source_ideas.id = idea_relation_suggestions.source_idea_id
            JOIN ideas AS target_ideas ON target_ideas.id = idea_relation_suggestions.target_idea_id
            WHERE idea_relation_suggestions.source_idea_id = ?
               OR idea_relation_suggestions.target_idea_id = ?
            ORDER BY idea_relation_suggestions.updated_at DESC, idea_relation_suggestions.id DESC
            LIMIT 50
            """,
            (idea_id, idea_id),
        ).fetchall()

    return jsonify(
        {
            "ok": True,
            "created": created,
            "created_count": len(created),
            "skipped_count": skipped,
            "suggestions": [relation_suggestion_payload(row) for row in rows],
        }
    )


@app.get("/concepts")
def concepts():
    try:
        limit, offset = pagination_args(default_limit=50, max_limit=200)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with db() as connection:
        total = count(connection, "SELECT COUNT(*) FROM concepts")
        rows = connection.execute(
            """
            SELECT
                concepts.*,
                COUNT(concept_members.id) AS member_count
            FROM concepts
            LEFT JOIN concept_members ON concept_members.concept_id = concepts.id
            GROUP BY concepts.id
            ORDER BY concepts.updated_at DESC, concepts.id DESC
            LIMIT ? OFFSET ?
            """
            ,
            (limit, offset),
        ).fetchall()
    return jsonify(paginated_payload([concept_payload(row) for row in rows], total, limit, offset))


@app.post("/concepts")
def create_concept():
    body = request.get_json(silent=True) or {}
    title = str(body.get("title", "")).strip()
    if not title:
        return jsonify({"ok": False, "error": "title is required"}), 400
    status = str(body.get("status", "active")).strip() or "active"
    if status not in CONCEPT_STATUSES:
        return jsonify({"ok": False, "error": "unsupported concept status"}), 400

    now = utc_now()
    with db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO concepts (title, description, concept_type, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                str(body.get("description", "")).strip(),
                str(body.get("concept_type", "concept")).strip() or "concept",
                status,
                now,
                now,
            ),
        )
        connection.commit()
        row = connection.execute("SELECT * FROM concepts WHERE id = ?", (int(cursor.lastrowid),)).fetchone()
    return jsonify({"ok": True, "concept": concept_payload(row)})


@app.get("/concepts/<int:concept_id>")
def concept_detail(concept_id: int):
    with db() as connection:
        row = connection.execute("SELECT * FROM concepts WHERE id = ?", (concept_id,)).fetchone()
        if row is None:
            return jsonify({"error": "concept not found"}), 404
        member_rows = connection.execute(
            """
            SELECT
                concept_members.*,
                ideas.title AS idea_title,
                ideas.idea_type,
                ideas.short_description,
                ideas.source_text_excerpt,
                idea_sources.document_id,
                idea_sources.source_path,
                documents.title AS document_title
            FROM concept_members
            JOIN ideas ON ideas.id = concept_members.idea_id
            LEFT JOIN idea_sources ON idea_sources.idea_id = ideas.id
            LEFT JOIN documents ON documents.id = idea_sources.document_id
            WHERE concept_members.concept_id = ?
            GROUP BY concept_members.id
            ORDER BY concept_members.updated_at DESC, concept_members.id DESC
            """,
            (concept_id,),
        ).fetchall()

    payload = concept_payload(row)
    payload["members"] = [concept_member_payload(member_row) for member_row in member_rows]
    return jsonify(payload)


@app.put("/concepts/<int:concept_id>")
def update_concept(concept_id: int):
    body = request.get_json(silent=True) or {}
    allowed = ["title", "description", "concept_type", "status"]
    updates = []
    params = []
    for field in allowed:
        if field not in body:
            continue
        value = str(body.get(field, "")).strip()
        if field == "title" and not value:
            return jsonify({"ok": False, "error": "title is required"}), 400
        if field == "status" and value not in CONCEPT_STATUSES:
            return jsonify({"ok": False, "error": "unsupported concept status"}), 400
        updates.append(f"{field} = ?")
        params.append(value)
    if not updates:
        return jsonify({"ok": False, "error": "no fields to update"}), 400

    updates.append("updated_at = ?")
    params.append(utc_now())
    params.append(concept_id)
    with db() as connection:
        cursor = connection.execute(f"UPDATE concepts SET {', '.join(updates)} WHERE id = ?", params)
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "concept not found"}), 404
        connection.commit()
        row = connection.execute("SELECT * FROM concepts WHERE id = ?", (concept_id,)).fetchone()
    return jsonify({"ok": True, "concept": concept_payload(row)})


@app.delete("/concepts/<int:concept_id>")
def delete_concept(concept_id: int):
    with db() as connection:
        row = connection.execute("SELECT * FROM concepts WHERE id = ?", (concept_id,)).fetchone()
        if row is None:
            return jsonify({"ok": False, "error": "concept not found"}), 404
        connection.execute("DELETE FROM concepts WHERE id = ?", (concept_id,))
        connection.commit()
    return jsonify({"ok": True, "deleted": concept_payload(row)})


@app.post("/concepts/<int:concept_id>/members")
def add_concept_member(concept_id: int):
    body = request.get_json(silent=True) or {}
    try:
        idea_id = int(body.get("idea_id"))
        confidence = normalize_concept_confidence(body.get("confidence", 1.0))
    except (TypeError, ValueError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    relationship_type = str(body.get("relationship_type", "rendering_of")).strip() or "rendering_of"
    if relationship_type not in CONCEPT_MEMBER_RELATIONSHIP_TYPES:
        return jsonify({"ok": False, "error": "unsupported relationship_type"}), 400

    now = utc_now()
    try:
        with db() as connection:
            if connection.execute("SELECT 1 FROM concepts WHERE id = ?", (concept_id,)).fetchone() is None:
                return jsonify({"ok": False, "error": "concept not found"}), 404
            if connection.execute("SELECT 1 FROM ideas WHERE id = ?", (idea_id,)).fetchone() is None:
                return jsonify({"ok": False, "error": "idea not found"}), 404
            cursor = connection.execute(
                """
                INSERT INTO concept_members (
                    concept_id, idea_id, relationship_type, note, confidence, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    concept_id,
                    idea_id,
                    relationship_type,
                    str(body.get("note", "")).strip(),
                    confidence,
                    now,
                    now,
                ),
            )
            connection.execute("UPDATE concepts SET updated_at = ? WHERE id = ?", (now, concept_id))
            connection.commit()
            row = connection.execute("SELECT * FROM concept_members WHERE id = ?", (int(cursor.lastrowid),)).fetchone()
    except sqlite3.IntegrityError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "member": concept_member_payload(row)})


@app.put("/concepts/<int:concept_id>/members/<int:member_id>")
def update_concept_member(concept_id: int, member_id: int):
    body = request.get_json(silent=True) or {}
    updates = []
    params = []
    if "relationship_type" in body:
        relationship_type = str(body.get("relationship_type", "")).strip()
        if relationship_type not in CONCEPT_MEMBER_RELATIONSHIP_TYPES:
            return jsonify({"ok": False, "error": "unsupported relationship_type"}), 400
        updates.append("relationship_type = ?")
        params.append(relationship_type)
    if "note" in body:
        updates.append("note = ?")
        params.append(str(body.get("note", "")).strip())
    if "confidence" in body:
        try:
            confidence = normalize_concept_confidence(body.get("confidence"))
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        updates.append("confidence = ?")
        params.append(confidence)
    if not updates:
        return jsonify({"ok": False, "error": "no fields to update"}), 400

    now = utc_now()
    updates.append("updated_at = ?")
    params.extend([now, member_id, concept_id])
    with db() as connection:
        cursor = connection.execute(
            f"UPDATE concept_members SET {', '.join(updates)} WHERE id = ? AND concept_id = ?",
            params,
        )
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "concept member not found"}), 404
        connection.execute("UPDATE concepts SET updated_at = ? WHERE id = ?", (now, concept_id))
        connection.commit()
        row = connection.execute("SELECT * FROM concept_members WHERE id = ?", (member_id,)).fetchone()
    return jsonify({"ok": True, "member": concept_member_payload(row)})


@app.delete("/concepts/<int:concept_id>/members/<int:member_id>")
def delete_concept_member(concept_id: int, member_id: int):
    with db() as connection:
        row = connection.execute(
            "SELECT * FROM concept_members WHERE id = ? AND concept_id = ?",
            (member_id, concept_id),
        ).fetchone()
        if row is None:
            return jsonify({"ok": False, "error": "concept member not found"}), 404
        connection.execute("DELETE FROM concept_members WHERE id = ?", (member_id,))
        connection.execute("UPDATE concepts SET updated_at = ? WHERE id = ?", (utc_now(), concept_id))
        connection.commit()
    return jsonify({"ok": True, "deleted": concept_member_payload(row)})


@app.post("/ideas/<int:idea_id>/promote-to-concept")
def promote_idea_to_concept(idea_id: int):
    body = request.get_json(silent=True) or {}
    now = utc_now()
    try:
        with db() as connection:
            idea = connection.execute("SELECT * FROM ideas WHERE id = ?", (idea_id,)).fetchone()
            if idea is None:
                return jsonify({"ok": False, "error": "idea not found"}), 404
            cursor = connection.execute(
                """
                INSERT INTO concepts (title, description, concept_type, status, created_at, updated_at)
                VALUES (?, ?, ?, 'active', ?, ?)
                """,
                (
                    str(body.get("title", "")).strip() or idea["title"],
                    str(body.get("description", "")).strip() or idea["short_description"],
                    str(body.get("concept_type", "")).strip() or idea["idea_type"] or "concept",
                    now,
                    now,
                ),
            )
            concept_id = int(cursor.lastrowid)
            member_cursor = connection.execute(
                """
                INSERT INTO concept_members (
                    concept_id, idea_id, relationship_type, note, confidence, created_at, updated_at
                )
                VALUES (?, ?, 'rendering_of', ?, ?, ?, ?)
                """,
                (
                    concept_id,
                    idea_id,
                    "Promoted from source-grounded idea.",
                    idea["confidence"],
                    now,
                    now,
                ),
            )
            connection.commit()
            concept = connection.execute("SELECT * FROM concepts WHERE id = ?", (concept_id,)).fetchone()
            member = connection.execute("SELECT * FROM concept_members WHERE id = ?", (int(member_cursor.lastrowid),)).fetchone()
    except sqlite3.IntegrityError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "concept": concept_payload(concept), "member": concept_member_payload(member)})


@app.get("/concept-suggestions")
def concept_suggestions():
    try:
        limit, offset = pagination_args(default_limit=50, max_limit=200)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    status = str(request.args.get("status", "")).strip()
    clauses = []
    params = []
    if status:
        if status not in CONCEPT_SUGGESTION_STATUSES:
            return jsonify({"error": "unsupported status"}), 400
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db() as connection:
        total = count(
            connection,
            f"SELECT COUNT(*) FROM concept_suggestions {where}",
            tuple(params),
        )
        rows = connection.execute(
            f"""
            SELECT *
            FROM concept_suggestions
            {where}
            ORDER BY updated_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params + [limit, offset]),
        ).fetchall()
    return jsonify(paginated_payload([concept_suggestion_payload(row) for row in rows], total, limit, offset))


@app.post("/concept-suggestions")
def create_concept_suggestion():
    body = request.get_json(silent=True) or {}
    title = str(body.get("title", "")).strip()
    if not title:
        return jsonify({"ok": False, "error": "title is required"}), 400
    try:
        confidence = normalize_concept_confidence(body.get("confidence", 0))
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    raw_idea_ids = body.get("idea_ids", [])
    if not isinstance(raw_idea_ids, list):
        return jsonify({"ok": False, "error": "idea_ids must be an array"}), 400
    try:
        idea_ids = [int(idea_id) for idea_id in raw_idea_ids]
    except (TypeError, ValueError):
        return jsonify({"ok": False, "error": "idea_ids must contain integers"}), 400

    now = utc_now()
    with db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO concept_suggestions (
                title, description, suggested_concept_type, idea_ids_json,
                rationale, confidence, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'candidate', ?, ?)
            """,
            (
                title,
                str(body.get("description", "")).strip(),
                str(body.get("suggested_concept_type", "concept")).strip() or "concept",
                json.dumps(idea_ids, sort_keys=True),
                str(body.get("rationale", "")).strip(),
                confidence,
                now,
                now,
            ),
        )
        connection.commit()
        row = connection.execute("SELECT * FROM concept_suggestions WHERE id = ?", (int(cursor.lastrowid),)).fetchone()
    return jsonify({"ok": True, "suggestion": concept_suggestion_payload(row)})


@app.post("/concept-suggestions/<int:suggestion_id>/accept")
def accept_concept_suggestion(suggestion_id: int):
    now = utc_now()
    try:
        with db() as connection:
            suggestion = connection.execute("SELECT * FROM concept_suggestions WHERE id = ?", (suggestion_id,)).fetchone()
            if suggestion is None:
                return jsonify({"ok": False, "error": "concept suggestion not found"}), 404
            idea_ids = [int(idea_id) for idea_id in parse_json_array(suggestion["idea_ids_json"])]
            cursor = connection.execute(
                """
                INSERT INTO concepts (title, description, concept_type, status, created_at, updated_at)
                VALUES (?, ?, ?, 'active', ?, ?)
                """,
                (
                    suggestion["title"],
                    suggestion["description"],
                    suggestion["suggested_concept_type"],
                    now,
                    now,
                ),
            )
            concept_id = int(cursor.lastrowid)
            for idea_id in idea_ids:
                connection.execute(
                    """
                    INSERT OR IGNORE INTO concept_members (
                        concept_id, idea_id, relationship_type, note, confidence, created_at, updated_at
                    )
                    VALUES (?, ?, 'rendering_of', ?, ?, ?, ?)
                    """,
                    (
                        concept_id,
                        idea_id,
                        suggestion["rationale"],
                        suggestion["confidence"],
                        now,
                        now,
                    ),
                )
            connection.execute(
                "UPDATE concept_suggestions SET status = 'accepted', updated_at = ? WHERE id = ?",
                (now, suggestion_id),
            )
            connection.commit()
            concept = connection.execute("SELECT * FROM concepts WHERE id = ?", (concept_id,)).fetchone()
            updated_suggestion = connection.execute("SELECT * FROM concept_suggestions WHERE id = ?", (suggestion_id,)).fetchone()
    except sqlite3.IntegrityError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify(
        {
            "ok": True,
            "concept": concept_payload(concept),
            "suggestion": concept_suggestion_payload(updated_suggestion),
        }
    )


@app.post("/concept-suggestions/<int:suggestion_id>/reject")
def reject_concept_suggestion(suggestion_id: int):
    with db() as connection:
        cursor = connection.execute(
            "UPDATE concept_suggestions SET status = 'rejected', updated_at = ? WHERE id = ?",
            (utc_now(), suggestion_id),
        )
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "concept suggestion not found"}), 404
        connection.commit()
        row = connection.execute("SELECT * FROM concept_suggestions WHERE id = ?", (suggestion_id,)).fetchone()
    return jsonify({"ok": True, "suggestion": concept_suggestion_payload(row)})


@app.get("/ideas/relation-suggestions")
def relation_suggestions():
    try:
        limit, offset = pagination_args(default_limit=50, max_limit=300)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    allowed_filters = {
        "status": str,
        "suggested_edge_type": str,
        "source_idea_id": int,
        "target_idea_id": int,
    }
    clauses = []
    params = []
    for field, caster in allowed_filters.items():
        value = request.args.get(field)
        if value in (None, ""):
            continue
        try:
            cast_value = caster(value)
        except ValueError:
            return jsonify({"error": f"{field} must be an integer"}), 400
        if field == "status" and cast_value not in RELATION_SUGGESTION_STATUSES:
            return jsonify({"error": "unsupported status"}), 400
        if field == "suggested_edge_type" and cast_value not in SUGGESTED_EDGE_TYPES:
            return jsonify({"error": "unsupported suggested_edge_type"}), 400
        clauses.append(f"idea_relation_suggestions.{field} = ?")
        params.append(cast_value)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with db() as connection:
        total = count(
            connection,
            f"SELECT COUNT(*) FROM idea_relation_suggestions {where}",
            tuple(params),
        )
        rows = connection.execute(
            f"""
            SELECT
                idea_relation_suggestions.*,
                source_ideas.title AS source_title,
                source_ideas.idea_type AS source_idea_type,
                source_ideas.short_description AS source_short_description,
                target_ideas.title AS target_title,
                target_ideas.idea_type AS target_idea_type,
                target_ideas.short_description AS target_short_description
            FROM idea_relation_suggestions
            JOIN ideas AS source_ideas ON source_ideas.id = idea_relation_suggestions.source_idea_id
            JOIN ideas AS target_ideas ON target_ideas.id = idea_relation_suggestions.target_idea_id
            {where}
            ORDER BY
                CASE idea_relation_suggestions.status
                    WHEN 'candidate' THEN 0
                    WHEN 'ignored' THEN 1
                    WHEN 'accepted' THEN 2
                    ELSE 3
                END,
                idea_relation_suggestions.updated_at DESC,
                idea_relation_suggestions.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params + [limit, offset]),
        ).fetchall()
    return jsonify(paginated_payload([relation_suggestion_payload(row) for row in rows], total, limit, offset))


@app.put("/ideas/relation-suggestions/<int:suggestion_id>")
def update_relation_suggestion(suggestion_id: int):
    body = request.get_json(silent=True) or {}
    updates = []
    params = []

    if "suggested_edge_type" in body:
        edge_type = str(body.get("suggested_edge_type", "")).strip()
        if edge_type not in SUGGESTED_EDGE_TYPES:
            return jsonify({"ok": False, "error": "unsupported suggested_edge_type"}), 400
        updates.append("suggested_edge_type = ?")
        params.append(edge_type)
    if "rationale" in body:
        updates.append("rationale = ?")
        params.append(str(body.get("rationale", "")).strip())
    if "confidence" in body:
        try:
            confidence = normalize_suggestion_confidence(body.get("confidence"))
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        updates.append("confidence = ?")
        params.append(confidence)
    if "status" in body:
        status = str(body.get("status", "")).strip()
        if status not in RELATION_SUGGESTION_STATUSES:
            return jsonify({"ok": False, "error": "unsupported status"}), 400
        updates.append("status = ?")
        params.append(status)

    if not updates:
        return jsonify({"ok": False, "error": "no fields to update"}), 400

    updates.append("updated_at = ?")
    params.append(utc_now())
    params.append(suggestion_id)
    with db() as connection:
        cursor = connection.execute(
            f"UPDATE idea_relation_suggestions SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "relation suggestion not found"}), 404
        connection.commit()
        row = connection.execute(
            "SELECT * FROM idea_relation_suggestions WHERE id = ?",
            (suggestion_id,),
        ).fetchone()
    return jsonify({"ok": True, "suggestion": relation_suggestion_payload(row)})


@app.post("/ideas/relation-suggestions/<int:suggestion_id>/reject")
def reject_relation_suggestion(suggestion_id: int):
    with db() as connection:
        cursor = connection.execute(
            """
            UPDATE idea_relation_suggestions
            SET status = 'rejected', updated_at = ?
            WHERE id = ?
            """,
            (utc_now(), suggestion_id),
        )
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "relation suggestion not found"}), 404
        connection.commit()
        row = connection.execute(
            "SELECT * FROM idea_relation_suggestions WHERE id = ?",
            (suggestion_id,),
        ).fetchone()
    return jsonify({"ok": True, "suggestion": relation_suggestion_payload(row)})


@app.post("/ideas/relation-suggestions/<int:suggestion_id>/accept")
def accept_relation_suggestion(suggestion_id: int):
    body = request.get_json(silent=True) or {}
    override_edge_type = str(body.get("edge_type", "")).strip()
    now = utc_now()
    with db() as connection:
        suggestion = connection.execute(
            "SELECT * FROM idea_relation_suggestions WHERE id = ?",
            (suggestion_id,),
        ).fetchone()
        if suggestion is None:
            return jsonify({"ok": False, "error": "relation suggestion not found"}), 404

        edge_type = override_edge_type or suggestion["suggested_edge_type"]
        if edge_type == "possible_duplicate":
            edge_type = "related_to"
        if edge_type not in GRAPH_EDGE_TYPES:
            return jsonify({"ok": False, "error": "unsupported edge_type"}), 400

        cursor = connection.execute(
            """
            INSERT INTO graph_edges (
                source_type, source_id, target_type, target_id, edge_type,
                note, confidence, created_at, updated_at
            )
            VALUES ('idea', ?, 'idea', ?, ?, ?, ?, ?, ?)
            """,
            (
                suggestion["source_idea_id"],
                suggestion["target_idea_id"],
                edge_type,
                suggestion["rationale"],
                suggestion["confidence"],
                now,
                now,
            ),
        )
        connection.execute(
            """
            UPDATE idea_relation_suggestions
            SET status = 'accepted', updated_at = ?
            WHERE id = ?
            """,
            (now, suggestion_id),
        )
        connection.commit()
        edge = connection.execute(
            "SELECT * FROM graph_edges WHERE id = ?",
            (int(cursor.lastrowid),),
        ).fetchone()
        updated_suggestion = connection.execute(
            "SELECT * FROM idea_relation_suggestions WHERE id = ?",
            (suggestion_id,),
        ).fetchone()
    return jsonify(
        {
            "ok": True,
            "edge": graph_edge_payload(edge),
            "suggestion": relation_suggestion_payload(updated_suggestion),
        }
    )


@app.get("/graph/edges")
def graph_edges():
    try:
        limit, offset = pagination_args(default_limit=50, max_limit=500)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    allowed_filters = {
        "source_type": str,
        "source_id": int,
        "target_type": str,
        "target_id": int,
        "edge_type": str,
    }
    clauses = []
    params = []
    for field, caster in allowed_filters.items():
        value = request.args.get(field)
        if value in (None, ""):
            continue
        try:
            params.append(caster(value))
        except ValueError:
            return jsonify({"error": f"{field} must be an integer"}), 400
        clauses.append(f"graph_edges.{field} = ?")
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""

    with db() as connection:
        total = count(connection, f"SELECT COUNT(*) FROM graph_edges {where}", tuple(params))
        rows = connection.execute(
            f"""
            SELECT
                graph_edges.*,
                source_ideas.title AS source_title,
                source_ideas.idea_type AS source_idea_type,
                target_ideas.title AS target_title,
                target_ideas.idea_type AS target_idea_type
            FROM graph_edges
            LEFT JOIN ideas AS source_ideas
                ON graph_edges.source_type = 'idea'
               AND source_ideas.id = graph_edges.source_id
            LEFT JOIN ideas AS target_ideas
                ON graph_edges.target_type = 'idea'
               AND target_ideas.id = graph_edges.target_id
            {where}
            ORDER BY graph_edges.updated_at DESC, graph_edges.id DESC
            LIMIT ? OFFSET ?
            """,
            tuple(params + [limit, offset]),
        ).fetchall()
    return jsonify(paginated_payload([graph_edge_payload(row) for row in rows], total, limit, offset))


@app.post("/graph/edges")
def create_graph_edge():
    body = request.get_json(silent=True) or {}
    try:
        source_type = str(body.get("source_type", "idea")).strip()
        target_type = str(body.get("target_type", "idea")).strip()
        source_id = int(body.get("source_id"))
        target_id = int(body.get("target_id"))
        edge_type = str(body.get("edge_type", "")).strip()
        confidence = normalize_graph_confidence(body.get("confidence", 1.0))
    except (TypeError, ValueError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    note = str(body.get("note", "")).strip()
    if edge_type not in GRAPH_EDGE_TYPES:
        return jsonify({"ok": False, "error": "unsupported edge_type"}), 400
    if source_type == target_type and source_id == target_id:
        return jsonify({"ok": False, "error": "source and target must be different"}), 400

    now = utc_now()
    try:
        with db() as connection:
            validate_graph_node(connection, source_type, source_id)
            validate_graph_node(connection, target_type, target_id)
            cursor = connection.execute(
                """
                INSERT INTO graph_edges (
                    source_type, source_id, target_type, target_id, edge_type,
                    note, confidence, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (source_type, source_id, target_type, target_id, edge_type, note, confidence, now, now),
            )
            connection.commit()
            row = connection.execute(
                """
                SELECT graph_edges.*
                FROM graph_edges
                WHERE id = ?
                """,
                (int(cursor.lastrowid),),
            ).fetchone()
    except ValueError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    return jsonify({"ok": True, "edge": graph_edge_payload(row)})


@app.put("/graph/edges/<int:edge_id>")
def update_graph_edge(edge_id: int):
    body = request.get_json(silent=True) or {}
    updates = []
    params = []

    if "edge_type" in body:
        edge_type = str(body.get("edge_type", "")).strip()
        if edge_type not in GRAPH_EDGE_TYPES:
            return jsonify({"ok": False, "error": "unsupported edge_type"}), 400
        updates.append("edge_type = ?")
        params.append(edge_type)
    if "note" in body:
        updates.append("note = ?")
        params.append(str(body.get("note", "")).strip())
    if "confidence" in body:
        try:
            confidence = normalize_graph_confidence(body.get("confidence"))
        except ValueError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 400
        updates.append("confidence = ?")
        params.append(confidence)

    if not updates:
        return jsonify({"ok": False, "error": "no fields to update"}), 400

    updates.append("updated_at = ?")
    params.append(utc_now())
    params.append(edge_id)

    with db() as connection:
        cursor = connection.execute(
            f"UPDATE graph_edges SET {', '.join(updates)} WHERE id = ?",
            tuple(params),
        )
        if cursor.rowcount == 0:
            return jsonify({"ok": False, "error": "graph edge not found"}), 404
        connection.commit()
        row = connection.execute("SELECT * FROM graph_edges WHERE id = ?", (edge_id,)).fetchone()
    return jsonify({"ok": True, "edge": graph_edge_payload(row)})


@app.delete("/graph/edges/<int:edge_id>")
def delete_graph_edge(edge_id: int):
    with db() as connection:
        row = connection.execute("SELECT * FROM graph_edges WHERE id = ?", (edge_id,)).fetchone()
        if row is None:
            return jsonify({"ok": False, "error": "graph edge not found"}), 404
        connection.execute("DELETE FROM graph_edges WHERE id = ?", (edge_id,))
        connection.commit()
    return jsonify({"ok": True, "deleted": graph_edge_payload(row)})


@app.get("/graph/ideas/<int:idea_id>")
def graph_idea(idea_id: int):
    with db() as connection:
        idea_row = connection.execute(
            """
            SELECT
                ideas.id, ideas.title, ideas.idea_type, ideas.short_description,
                ideas.source_text_excerpt, ideas.why_it_matters, ideas.confidence,
                ideas.status, ideas.open_questions_json, ideas.possible_related_terms_json,
                ideas.created_at, ideas.updated_at
            FROM ideas
            WHERE ideas.id = ?
            """,
            (idea_id,),
        ).fetchone()
        if idea_row is None:
            return jsonify({"error": "idea not found"}), 404
        outgoing = connection.execute(
            """
            SELECT
                graph_edges.*,
                target_ideas.title AS linked_title,
                target_ideas.idea_type AS linked_idea_type,
                target_ideas.short_description AS linked_short_description
            FROM graph_edges
            JOIN ideas AS target_ideas ON target_ideas.id = graph_edges.target_id
            WHERE graph_edges.source_type = 'idea'
              AND graph_edges.source_id = ?
              AND graph_edges.target_type = 'idea'
            ORDER BY graph_edges.edge_type, graph_edges.updated_at DESC
            """,
            (idea_id,),
        ).fetchall()
        incoming = connection.execute(
            """
            SELECT
                graph_edges.*,
                source_ideas.title AS linked_title,
                source_ideas.idea_type AS linked_idea_type,
                source_ideas.short_description AS linked_short_description
            FROM graph_edges
            JOIN ideas AS source_ideas ON source_ideas.id = graph_edges.source_id
            WHERE graph_edges.target_type = 'idea'
              AND graph_edges.target_id = ?
              AND graph_edges.source_type = 'idea'
            ORDER BY graph_edges.edge_type, graph_edges.updated_at DESC
            """,
            (idea_id,),
        ).fetchall()

    return jsonify(
        {
            "idea": idea_payload(idea_row),
            "outgoing": [graph_edge_payload(row) for row in outgoing],
            "incoming": [graph_edge_payload(row) for row in incoming],
        }
    )


@app.get("/graph/visual")
def graph_visual():
    node_type_filter = str(request.args.get("node_type", "")).strip()
    edge_type_filter = str(request.args.get("edge_type", "")).strip()
    focus_type = str(request.args.get("focus_type", "")).strip()
    focus_id_arg = str(request.args.get("focus_id", "")).strip()
    try:
        limit = max(1, min(500, int(request.args.get("limit", 120))))
        depth = max(0, min(2, int(request.args.get("depth", 1))))
    except (TypeError, ValueError):
        return jsonify({"error": "limit and depth must be integers"}), 400

    if node_type_filter and node_type_filter not in {"idea", "concept"}:
        return jsonify({"error": "node_type must be idea or concept"}), 400
    if focus_type and focus_type not in {"idea", "concept"}:
        return jsonify({"error": "focus_type must be idea or concept"}), 400
    focus_node_id = None
    if focus_type or focus_id_arg:
        if not focus_type or not focus_id_arg:
            return jsonify({"error": "focus_type and focus_id must be supplied together"}), 400
        try:
            focus_node_id = f"{focus_type}:{int(focus_id_arg)}"
        except ValueError:
            return jsonify({"error": "focus_id must be an integer"}), 400

    if edge_type_filter and edge_type_filter not in (GRAPH_EDGE_TYPES | CONCEPT_MEMBER_RELATIONSHIP_TYPES):
        return jsonify({"error": "unsupported edge_type"}), 400

    nodes: dict[str, dict] = {}
    edges = []
    connection_counts: dict[str, int] = {}

    def touch_node(node_id: str) -> None:
        connection_counts[node_id] = connection_counts.get(node_id, 0) + 1

    with db() as connection:
        idea_rows = connection.execute(
            """
            SELECT id, title, idea_type, status, confidence
            FROM ideas
            ORDER BY updated_at DESC, id DESC
            LIMIT 1000
            """
        ).fetchall()
        concept_rows = connection.execute(
            """
            SELECT id, title, concept_type, status
            FROM concepts
            ORDER BY updated_at DESC, id DESC
            LIMIT 1000
            """
        ).fetchall()

        for row in idea_rows:
            nodes[f"idea:{row['id']}"] = graph_visual_node(
                "idea",
                row["id"],
                row["title"],
                metadata={
                    "idea_type": row["idea_type"],
                    "status": row["status"],
                    "confidence": row["confidence"],
                },
            )
        for row in concept_rows:
            nodes[f"concept:{row['id']}"] = graph_visual_node(
                "concept",
                row["id"],
                row["title"],
                metadata={
                    "concept_type": row["concept_type"],
                    "status": row["status"],
                },
            )

        graph_edge_rows = connection.execute(
            """
            SELECT id, source_type, source_id, target_type, target_id, edge_type, note, confidence
            FROM graph_edges
            WHERE source_type = 'idea'
              AND target_type = 'idea'
            ORDER BY updated_at DESC, id DESC
            LIMIT 2000
            """
        ).fetchall()
        concept_member_rows = connection.execute(
            """
            SELECT id, concept_id, idea_id, relationship_type, note, confidence
            FROM concept_members
            ORDER BY updated_at DESC, id DESC
            LIMIT 2000
            """
        ).fetchall()

    for row in graph_edge_rows:
        if edge_type_filter and row["edge_type"] != edge_type_filter:
            continue
        source = f"idea:{row['source_id']}"
        target = f"idea:{row['target_id']}"
        if source not in nodes or target not in nodes:
            continue
        edges.append(
            graph_visual_edge(
                f"edge:{row['id']}",
                source,
                target,
                row["edge_type"],
                metadata={"note": row["note"], "confidence": row["confidence"], "source_table": "graph_edges"},
            )
        )
        touch_node(source)
        touch_node(target)

    for row in concept_member_rows:
        if edge_type_filter and row["relationship_type"] != edge_type_filter:
            continue
        source = f"concept:{row['concept_id']}"
        target = f"idea:{row['idea_id']}"
        if source not in nodes or target not in nodes:
            continue
        edges.append(
            graph_visual_edge(
                f"concept_member:{row['id']}",
                source,
                target,
                row["relationship_type"],
                metadata={"note": row["note"], "confidence": row["confidence"], "source_table": "concept_members"},
            )
        )
        touch_node(source)
        touch_node(target)

    for node_id, node in nodes.items():
        node["connection_count"] = connection_counts.get(node_id, 0)

    visible_node_ids = set(nodes.keys())
    if focus_node_id:
        if focus_node_id not in nodes:
            return jsonify({"error": "focus node not found"}), 404
        visible_node_ids = {focus_node_id}
        frontier = {focus_node_id}
        for _ in range(depth):
            next_frontier = set()
            for edge in edges:
                if edge["source"] in frontier:
                    next_frontier.add(edge["target"])
                if edge["target"] in frontier:
                    next_frontier.add(edge["source"])
            visible_node_ids |= next_frontier
            frontier = next_frontier

    if node_type_filter:
        visible_node_ids = {node_id for node_id in visible_node_ids if nodes[node_id]["type"] == node_type_filter}

    visible_edges = [
        edge for edge in edges if edge["source"] in visible_node_ids and edge["target"] in visible_node_ids
    ]
    ordered_nodes = sorted(
        (nodes[node_id] for node_id in visible_node_ids),
        key=lambda node: (-node["connection_count"], node["type"], node["title"].lower(), node["raw_id"]),
    )
    limited_nodes = ordered_nodes[:limit]
    limited_node_ids = {node["id"] for node in limited_nodes}
    limited_edges = [
        edge for edge in visible_edges if edge["source"] in limited_node_ids and edge["target"] in limited_node_ids
    ]
    isolated_count = sum(1 for node in limited_nodes if node["connection_count"] == 0)
    top_connected = limited_nodes[:10]

    return jsonify(
        {
            "nodes": limited_nodes,
            "edges": limited_edges,
            "metadata": {
                "total_nodes": len(ordered_nodes),
                "returned_nodes": len(limited_nodes),
                "total_edges": len(visible_edges),
                "returned_edges": len(limited_edges),
                "isolated_nodes": isolated_count,
                "top_connected": top_connected,
                "filters": {
                    "node_type": node_type_filter,
                    "edge_type": edge_type_filter,
                    "focus_type": focus_type,
                    "focus_id": int(focus_id_arg) if focus_id_arg else None,
                    "depth": depth,
                    "limit": limit,
                },
            },
        }
    )


@app.get("/browse")
def browse():
    requested_path = str(request.args.get("path", "")).strip()
    path = Path(requested_path).expanduser() if requested_path else Path.home()

    try:
        path = path.resolve()
    except Exception as exc:
        return jsonify({"error": str(exc)}), 400

    if not path.exists():
        return jsonify({"error": f"path does not exist: {path}"}), 404

    current = path if path.is_dir() else path.parent
    entries = []

    try:
        for child in sorted(current.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower())):
            if child.name.startswith("."):
                continue
            is_dir = child.is_dir()
            is_supported_file = child.is_file() and child.suffix.lower() in SUPPORTED_EXTENSIONS
            if is_dir or is_supported_file:
                entries.append(
                    {
                        "name": child.name,
                        "path": str(child),
                        "type": "directory" if is_dir else "file",
                        "selectable": True,
                    }
                )
    except PermissionError as exc:
        return jsonify({"error": str(exc)}), 403

    return jsonify(
        {
            "current_path": str(current),
            "parent_path": str(current.parent) if current.parent != current else None,
            "entries": entries,
        }
    )


@app.delete("/files/<int:raw_file_id>")
def delete_file(raw_file_id: int):
    with db() as connection:
        row = connection.execute(
            "SELECT id, filename FROM raw_files WHERE id = ?",
            (raw_file_id,),
        ).fetchone()
        if row is None:
            return jsonify({"ok": False, "error": "file record not found"}), 404

        connection.execute("DELETE FROM raw_files WHERE id = ?", (raw_file_id,))
        connection.commit()

    return jsonify({"ok": True, "deleted": dict(row)})


@app.get("/documents/<int:document_id>/summary")
def document_summary(document_id: int):
    with db() as connection:
        row = connection.execute(
            """
            SELECT *
            FROM document_summaries
            WHERE document_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (document_id,),
        ).fetchone()
    if row is None:
        return jsonify({"summary": None})
    return jsonify({"summary": document_summary_payload(row)})


@app.get("/documents/<int:document_id>/summaries")
def document_summaries(document_id: int):
    try:
        limit, offset = pagination_args(default_limit=20, max_limit=100)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    with db() as connection:
        total = count(
            connection,
            "SELECT COUNT(*) FROM document_summaries WHERE document_id = ?",
            (document_id,),
        )
        rows = connection.execute(
            """
            SELECT *
            FROM document_summaries
            WHERE document_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ? OFFSET ?
            """,
            (document_id, limit, offset),
        ).fetchall()
    return jsonify(paginated_payload([document_summary_payload(row) for row in rows], total, limit, offset))


@app.post("/documents/<int:document_id>/summarize")
def summarize_document_first_class(document_id: int):
    try:
        config = get_generation_config()
    except GenerationConfigError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400

    with db() as connection:
        row = connection.execute(
            """
            SELECT documents.id, documents.title, documents.normalized_text, raw_files.original_path
            FROM documents
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE documents.id = ?
            """,
            (document_id,),
        ).fetchone()
    if row is None:
        return jsonify({"ok": False, "error": "document not found"}), 404

    prompt_system = load_system_runtime()
    prompt_user = fill_document_template(
        DEFAULT_SUMMARIZER_TEMPLATE,
        document_title=row["title"],
        source_path=row["original_path"],
        document_text=row["normalized_text"],
    )

    try:
        output_text = run_generation(prompt_system, prompt_user, config)
        parsed = parse_summary_output(output_text)
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    now = utc_now()
    with db() as connection:
        cursor = connection.execute(
            """
            INSERT INTO document_summaries (
                document_id, model_name, model_path, summary_text, key_ideas_json,
                notable_terms_json, open_questions_json, possible_related_concepts_json,
                prompt_system, prompt_user, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                config.model_name,
                config.model_path,
                parsed.get("summary", ""),
                json.dumps(parsed.get("key_ideas", []), sort_keys=True),
                json.dumps(parsed.get("notable_terms", []), sort_keys=True),
                json.dumps(parsed.get("open_questions", []), sort_keys=True),
                json.dumps(parsed.get("possible_related_concepts", []), sort_keys=True),
                prompt_system,
                prompt_user,
                now,
                now,
            ),
        )
        connection.commit()
        saved = connection.execute(
            "SELECT * FROM document_summaries WHERE id = ?",
            (int(cursor.lastrowid),),
        ).fetchone()

    return jsonify({"ok": True, "summary": document_summary_payload(saved)})


@app.get("/documents/<int:document_id>")
def document(document_id: int):
    with db() as connection:
        row = connection.execute(
            """
            SELECT
                documents.id,
                documents.raw_file_id,
                documents.title,
                documents.source_type,
                documents.normalized_text,
                documents.metadata_json,
                documents.created_at,
                raw_files.filename,
                raw_files.original_path
            FROM documents
            JOIN raw_files ON raw_files.id = documents.raw_file_id
            WHERE documents.id = ?
            """,
            (document_id,),
        ).fetchone()

        if row is None:
            return jsonify({"error": "document not found"}), 404

        chunk_rows = connection.execute(
            """
            SELECT id, chunk_index, text, start_char, end_char, token_estimate
            FROM chunks
            WHERE document_id = ?
            ORDER BY chunk_index
            LIMIT 20
            """,
            (document_id,),
        ).fetchall()

        worker_rows = connection.execute(
            """
            SELECT
                worker_runs.id, worker_runs.worker_definition_id, worker_runs.worker_name,
                worker_runs.model_name, worker_runs.model_path, worker_runs.input_type,
                worker_runs.input_id, worker_runs.output_text, worker_runs.output_json,
                worker_runs.status, worker_runs.error_message, worker_runs.created_at,
                worker_runs.finished_at, worker_definitions.name AS definition_name
            FROM worker_runs
            LEFT JOIN worker_definitions ON worker_definitions.id = worker_runs.worker_definition_id
            WHERE worker_runs.input_type = 'document'
              AND worker_runs.input_id = ?
            ORDER BY worker_runs.created_at DESC, worker_runs.id DESC
            LIMIT 20
            """,
            (document_id,),
        ).fetchall()
        summary_row = connection.execute(
            """
            SELECT *
            FROM document_summaries
            WHERE document_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (document_id,),
        ).fetchone()
        summary_rows = connection.execute(
            """
            SELECT *
            FROM document_summaries
            WHERE document_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 10
            """,
            (document_id,),
        ).fetchall()

    payload = dict(row)
    metadata = parse_metadata(payload.get("metadata_json"))
    payload["metadata"] = metadata
    payload["pdf_low_text"] = payload.get("source_type") == "pdf" and bool(metadata.get("low_text"))
    payload["pdf_warning"] = metadata.get("warning") if payload["pdf_low_text"] else None
    payload["chunks"] = [dict(chunk) for chunk in chunk_rows]
    payload["latest_summary"] = document_summary_payload(summary_row) if summary_row else None
    payload["summaries"] = [document_summary_payload(row) for row in summary_rows]
    payload["worker_runs"] = [
        {
            **dict(worker_row),
            "output_json": parse_json_object(worker_row["output_json"]),
        }
        for worker_row in worker_rows
    ]
    return jsonify(payload)


@app.post("/ingest")
def ingest():
    body = request.get_json(silent=True) or {}
    folder_path = str(body.get("folder_path", "")).strip()
    if not folder_path:
        return jsonify({"ok": False, "error": "folder_path is required"}), 400

    try:
        result = run_ingest(Path(folder_path), DB_PATH, SCHEMA_PATH)
    except FileNotFoundError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    return jsonify({"ok": True, "result": asdict(result)})


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
