from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


WORKER_NAME_SUMMARIZER = "document_summarizer"
MAX_DOCUMENT_CHARS = 24_000

DEFAULT_SUMMARIZER_DESCRIPTION = "Summarizes a document for future retrieval and archive navigation."

SYSTEM_MESSAGE = """You are a local archival analysis worker.

Your job is to analyze supplied archive material carefully and conservatively.

Do not invent facts.
Do not add outside knowledge unless explicitly asked.
Preserve uncertainty.
Prefer concise, structured output.
If the input does not contain enough information, say so.

You are not chatting with the user.
You are producing durable archive metadata."""

DEFAULT_SUMMARIZER_TEMPLATE = """Task:
Summarize this document for future retrieval.

Return only valid JSON. Do not wrap it in markdown. Do not include commentary before or after the JSON.

JSON schema:
{
  "summary": "one concise paragraph",
  "key_ideas": ["idea 1", "idea 2"],
  "notable_terms": ["term 1", "term 2"],
  "open_questions": ["question 1", "question 2"],
  "possible_related_concepts": ["concept 1", "concept 2"]
}

Rules:
- Use only strings and arrays of strings.
- If a section has no support in the document, return an empty array for that section.
- Do not invent facts.
- Preserve uncertainty.

Title:
{{document_title}}

Source:
{{source_path}}

Document:
{{document_text}}"""


@dataclass(frozen=True)
class GenerationConfig:
    model_path: str
    model_name: str


class GenerationConfigError(RuntimeError):
    pass


def get_generation_config() -> GenerationConfig:
    model_path = os.environ.get("GENERATION_MODEL_PATH", "").strip()
    model_name = os.environ.get("GENERATION_MODEL_NAME", "").strip()

    if not model_path:
        raise GenerationConfigError("GENERATION_MODEL_PATH must point to a valid GGUF generation model.")
    if not model_name:
        raise GenerationConfigError("GENERATION_MODEL_NAME must be set for worker run storage.")
    if not Path(model_path).is_file():
        raise GenerationConfigError(
            f"GENERATION_MODEL_PATH must point to a valid GGUF generation model. Not found: {model_path}"
        )

    return GenerationConfig(model_path=model_path, model_name=model_name)


@lru_cache(maxsize=1)
def load_generation_model(model_path: str):
    try:
        from llama_cpp import Llama
    except ImportError as exc:
        raise RuntimeError("Worker runs require llama-cpp-python. Install it with: pip install llama-cpp-python") from exc

    return Llama(
        model_path=model_path,
        n_ctx=8192,
        verbose=False,
        n_gpu_layers=10
    )


def build_summary_prompt(document_text: str) -> str:
    return fill_document_template(
        DEFAULT_SUMMARIZER_TEMPLATE,
        document_title="",
        source_path="",
        document_text=document_text,
    )


def fill_document_template(
    template: str,
    *,
    document_title: str,
    source_path: str,
    document_text: str,
) -> str:
    input_text = document_text
    truncation_note = ""
    if len(document_text) > MAX_DOCUMENT_CHARS:
        input_text = document_text[:MAX_DOCUMENT_CHARS]
        truncation_note = (
            f"\n\nNote: The document was truncated to the first {MAX_DOCUMENT_CHARS} characters "
            "for this worker run."
        )

    return (
        template.replace("{{document_title}}", document_title)
        .replace("{{source_path}}", source_path)
        .replace("{{document_text}}", f"{input_text}{truncation_note}")
    )


def run_generation(system_message: str, user_message: str, config: GenerationConfig | None = None) -> str:
    config = config or get_generation_config()
    model = load_generation_model(config.model_path)
    response = model.create_chat_completion(
        messages=[
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_message},
        ],
        temperature=0.2,
        max_tokens=2000,
        repeat_penalty=1.1,
        response_format={"type": "json_object"},
    )
    return str(response["choices"][0]["message"]["content"]).strip()


def parse_summary_output(output_text: str) -> dict:
    sections = {
        "summary": "",
        "key_ideas": [],
        "notable_terms": [],
        "open_questions": [],
        "possible_related_concepts": [],
    }

    normalized = output_text.strip()
    if not normalized:
        return sections

    parsed_json = extract_json_object(normalized)
    if parsed_json:
        sections["summary"] = clean_text(str(parsed_json.get("summary", "")))
        for key in ("key_ideas", "notable_terms", "open_questions", "possible_related_concepts"):
            value = parsed_json.get(key, [])
            if isinstance(value, list):
                sections[key] = [clean_text(str(item)) for item in value if clean_text(str(item))]
            elif isinstance(value, str) and clean_text(value):
                sections[key] = [clean_text(value)]
        return sections

    summary_match = re.search(
        r"(?:one paragraph summary|summary)\s*:?\s*(.*?)(?=\n\s*(?:key ideas|notable terms|open questions|possible related concepts)\b|$)",
        normalized,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if summary_match:
        sections["summary"] = clean_text(summary_match.group(1))
    else:
        sections["summary"] = clean_text(normalized.splitlines()[0])

    section_patterns = {
        "key_ideas": r"key ideas",
        "notable_terms": r"notable terms",
        "open_questions": r"open questions",
        "possible_related_concepts": r"possible related concepts",
    }
    for key, label in section_patterns.items():
        match = re.search(
            rf"{label}\s*:?\s*(.*?)(?=\n\s*(?:key ideas|notable terms|open questions|possible related concepts|summary)\b|$)",
            normalized,
            flags=re.IGNORECASE | re.DOTALL,
        )
        if match:
            sections[key] = parse_list_items(match.group(1))

    return sections


def extract_json_object(text: str) -> dict | None:
    candidates = [text]
    fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.IGNORECASE | re.DOTALL)
    if fenced:
        candidates.insert(0, fenced.group(1))

    first_brace = text.find("{")
    last_brace = text.rfind("}")
    if first_brace >= 0 and last_brace > first_brace:
        candidates.insert(0, text[first_brace : last_brace + 1])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def parse_list_items(text: str) -> list[str]:
    items = []
    for line in text.splitlines():
        item = re.sub(r"^\s*[-*]\s*", "", line).strip()
        item = re.sub(r"^\s*\d+[.)]\s*", "", item).strip()
        if item:
            items.append(item)
    if items:
        return items
    cleaned = clean_text(text)
    return [cleaned] if cleaned else []


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip(" -*:\n\t")


def output_json_dumps(output_text: str) -> str:
    return json.dumps(parse_summary_output(output_text), sort_keys=True)
