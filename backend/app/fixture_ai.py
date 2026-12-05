import json
import os

import httpx
from fastapi import HTTPException


async def recommend_seed_order(entrants: list[dict[str, object]]) -> list[str]:
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(503, "AI fixtures are not configured. Set OPENAI_API_KEY on the backend.")

    references = [str(entrant["ref"]) for entrant in entrants]
    request_body = {
        "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
        "store": False,
        "max_output_tokens": 400,
        "instructions": (
            "Create a strongest-to-weakest seed recommendation for this table-tennis tournament. "
            "Use the supplied rank first (a smaller rank is stronger), then ranking_points (larger is stronger). "
            "Do not invent information or change entrant references. For exact ties, use reference order. "
            "Return every reference exactly once."
        ),
        "input": json.dumps({"entrants": entrants}, separators=(",", ":")),
        "text": {
            "format": {
                "type": "json_schema",
                "name": "tournament_seed_order",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "seed_order": {
                            "type": "array",
                            "items": {"type": "string", "enum": references},
                        }
                    },
                    "required": ["seed_order"],
                    "additionalProperties": False,
                },
            }
        },
    }

    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=5.0)) as client:
            response = await client.post(
                "https://api.openai.com/v1/responses",
                headers={"Authorization": f"Bearer {api_key}"},
                json=request_body,
            )
    except httpx.TimeoutException as error:
        raise HTTPException(504, "The AI fixture request timed out. No fixtures were changed.") from error
    except httpx.HTTPError as error:
        raise HTTPException(502, "The AI fixture service could not be reached. No fixtures were changed.") from error

    if response.is_error:
        raise HTTPException(502, "The AI fixture service rejected the request. No fixtures were changed.")

    try:
        payload = response.json()
    except ValueError as error:
        raise HTTPException(502, "The AI fixture service returned an invalid response. No fixtures were changed.") from error

    if not isinstance(payload, dict):
        raise HTTPException(502, "The AI fixture service returned an invalid response. No fixtures were changed.")
    if payload.get("status") != "completed":
        raise HTTPException(502, "The AI fixture response was incomplete. No fixtures were changed.")

    output_text = None
    output_items = payload.get("output")
    if not isinstance(output_items, list):
        raise HTTPException(502, "The AI fixture response contained no seed order. No fixtures were changed.")
    for item in output_items:
        if not isinstance(item, dict):
            continue
        if item.get("type") != "message":
            continue
        content_items = item.get("content")
        if not isinstance(content_items, list):
            continue
        for content in content_items:
            if not isinstance(content, dict):
                continue
            if content.get("type") == "refusal":
                raise HTTPException(502, "The AI declined to generate seeds. No fixtures were changed.")
            if content.get("type") == "output_text":
                output_text = content.get("text")
                break
        if output_text:
            break

    if not isinstance(output_text, str):
        raise HTTPException(502, "The AI fixture response contained no seed order. No fixtures were changed.")

    try:
        result = json.loads(output_text)
    except ValueError as error:
        raise HTTPException(502, "The AI fixture response was not valid JSON. No fixtures were changed.") from error

    seed_order = result.get("seed_order") if isinstance(result, dict) else None
    if (
        not isinstance(seed_order, list)
        or len(seed_order) != len(references)
        or any(not isinstance(reference, str) for reference in seed_order)
        or set(seed_order) != set(references)
    ):
        raise HTTPException(502, "The AI returned an invalid seed order. No fixtures were changed.")

    return seed_order
