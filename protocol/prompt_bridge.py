"""Universal Prompt Bridge — build copy-paste prompts for free chatbots."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from protocol.validator import discover_capabilities

INTEGRATIONS_ROOT = Path(__file__).resolve().parent.parent / "integrations"

ASSISTANT_FILES = {
    "chatgpt": INTEGRATIONS_ROOT / "chatgpt" / "CHATGPT.md",
    "claude": INTEGRATIONS_ROOT / "claude" / "SKILL.md",
    "gemini": INTEGRATIONS_ROOT / "gemini" / "GEMINI.md",
    "grok": INTEGRATIONS_ROOT / "grok" / "GROK.md",
    "cursor": INTEGRATIONS_ROOT / "cursor" / "rules" / "paramedit.mdc",
}


def load_assistant_instructions(assistant: str) -> str:
    key = assistant.lower().strip()
    path = ASSISTANT_FILES.get(key)
    if path and path.exists():
        return path.read_text(encoding="utf-8")
    # Fallback to ChatGPT instructions — same PEP contract.
    fallback = ASSISTANT_FILES["chatgpt"]
    if fallback.exists():
        return fallback.read_text(encoding="utf-8")
    return (
        "You are a ParamEdit Protocol generator. "
        "Reply with ONLY valid PEP JSON version 1.0."
    )


def build_bridge_prompt(
    *,
    user_instruction: str,
    file_info: dict[str, Any] | None = None,
    selected_path: str | None = None,
    assistant: str = "chatgpt",
    include_full_instructions: bool = True,
) -> str:
    """Generate a prompt the user can paste into a free AI chatbot."""
    caps = discover_capabilities()
    parts: list[str] = []

    if include_full_instructions:
        parts.append(load_assistant_instructions(assistant))
        parts.append("\n---\n")

    parts.append("# Current editing task\n")
    parts.append(
        "You must respond with a single ParamEdit Protocol (PEP) JSON document "
        '(version "1.0"). Do not include markdown commentary outside a ```json fence '
        "unless the host forbids fences — then emit raw JSON only.\n"
    )

    if selected_path:
        parts.append(f"\nSelected file path (use input: \"selected_file\"): `{selected_path}`\n")
    if file_info:
        parts.append("\n## File metadata\n```json\n")
        parts.append(json.dumps(file_info, indent=2, default=str))
        parts.append("\n```\n")

    parts.append("\n## User request\n")
    parts.append(user_instruction.strip())
    parts.append("\n\n## Capability summary\n```json\n")
    parts.append(json.dumps(caps, indent=2))
    parts.append("\n```\n")
    parts.append(
        "\n## Constraints\n"
        "- Local files only; never suggest uploading the file.\n"
        "- No shell commands, no scripts, no API keys.\n"
        "- Prefer non-destructive edits (overwrite=false).\n"
        "- Use only listed modules/actions.\n"
        "- If the request cannot be done with ParamEdit, return JSON with "
        'operations that explain via meta.summary and an empty-safe no-op is NOT allowed — '
        "instead use meta.summary describing the limitation and operations: [] is invalid; "
        "ask for clarification by setting meta.summary to a clarifying question and "
        "operations to a single dry-compatible inspect-like safe action only if applicable.\n"
    )
    return "".join(parts)


def bridge_response_help(assistant: str = "chatgpt") -> dict[str, str]:
    return {
        "assistant": assistant,
        "steps": (
            "1. Open ParamEdit and select a local file.\n"
            "2. Describe the edit in natural language.\n"
            "3. Click Copy AI Prompt and paste into the free chatbot.\n"
            "4. Copy the JSON reply from the chatbot.\n"
            "5. Paste into ParamEdit → Import AI Commands.\n"
            "6. Preview (dry-run), approve, then Execute.\n"
            "7. Export the edited file."
        ),
        "note": (
            "No API key, ChatGPT Plus, Claude Pro, or paid subscription is required "
            "for Free chatbot mode."
        ),
    }
