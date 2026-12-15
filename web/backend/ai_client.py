"""Optional Local AI / API mode clients — never required for Free chatbot bridge."""

from __future__ import annotations

import json
from typing import Any

import httpx

from protocol.prompt_bridge import build_bridge_prompt
from protocol.validator import extract_json_payload, validate_protocol


async def complete_openai_compatible(
    *,
    base_url: str,
    model: str,
    prompt: str,
    api_key: str | None = None,
    timeout: float = 120.0,
) -> str:
    """Call an OpenAI-compatible chat completions endpoint (Ollama, LM Studio, etc.)."""
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a ParamEdit Protocol generator. "
                    "Reply with ONLY valid PEP JSON version 1.0."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.1,
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f"Unexpected AI response shape: {json.dumps(data)[:500]}") from exc


async def generate_pep_via_ai(
    *,
    user_instruction: str,
    file_info: dict[str, Any] | None,
    selected_path: str | None,
    assistant: str,
    base_url: str,
    model: str,
    api_key: str | None,
) -> dict[str, Any]:
    prompt = build_bridge_prompt(
        user_instruction=user_instruction,
        file_info=file_info,
        selected_path=selected_path,
        assistant=assistant,
        include_full_instructions=True,
    )
    raw = await complete_openai_compatible(
        base_url=base_url,
        model=model,
        prompt=prompt,
        api_key=api_key,
    )
    try:
        doc = extract_json_payload(raw)
    except Exception as exc:
        return {
            "success": False,
            "error": f"AI did not return valid JSON: {exc}",
            "raw": raw[:8000],
        }
    validation = validate_protocol(doc, selected_file=selected_path)
    return {
        "success": validation.ok,
        "document": doc,
        "validation": validation.to_dict(),
        "raw": raw[:8000],
    }
