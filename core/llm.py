"""Thin wrapper around the Claude API for schema-validated extraction and reasoning."""
from __future__ import annotations

import base64
import os
from dataclasses import dataclass, field
from typing import TypeVar

import anthropic
from pydantic import BaseModel

MODEL = os.environ.get("CLAUDE_MODEL", "claude-opus-5-5")
FALLBACK_BETA = "server-side-fallback-2026-07-01"

T = TypeVar("T", bound=BaseModel)


class LLMError(RuntimeError):
    pass


@dataclass
class Usage:
    """Per-run accounting; also carries an optional per-run API key supplied by the user."""
    api_key: str | None = field(default=None, repr=False)
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    log: list[str] = field(default_factory=list)

    def add(self, label: str, resp) -> None:
        self.calls += 1
        self.input_tokens += resp.usage.input_tokens or 0
        self.output_tokens += resp.usage.output_tokens or 0
        self.log.append(f"{label}: {resp.usage.input_tokens} in / {resp.usage.output_tokens} out ({resp.model})")

    @property
    def cost_usd(self) -> float:
        # Claude Opus 5.5 list price: $4 / $20 per million tokens
        return self.input_tokens * 4 / 1e6 + self.output_tokens * 20 / 1e6


_clients: dict[str | None, anthropic.Anthropic] = {}


def get_client(api_key: str | None = None) -> anthropic.Anthropic:
    if api_key not in _clients:
        # With no key given, resolves ANTHROPIC_API_KEY / `ant auth login` profile from the environment.
        kw = {"api_key": api_key} if api_key else {}
        _clients[api_key] = anthropic.Anthropic(max_retries=3, timeout=300, **kw)
    return _clients[api_key]


def pdf_block(data: bytes, title: str) -> dict:
    return {
        "type": "document",
        "source": {"type": "base64", "media_type": "application/pdf", "data": base64.b64encode(data).decode()},
        "title": title,
    }


def text_block(text: str) -> dict:
    return {"type": "text", "text": text}


def structured(
    *,
    label: str,
    system: str,
    content: list[dict],
    schema: type[T],
    usage: Usage | None = None,
    effort: str = "medium",
    max_tokens: int = 16000,
) -> T:
    """One Claude call whose answer is validated against a Pydantic schema."""
    try:
        resp = get_client(usage.api_key if usage else None).beta.messages.parse(
            model=MODEL,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": content}],
            output_format=schema,
            output_config={"effort": effort},
            # If a safety classifier declines, the API retries on a suitable model inside the same call.
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as e:
        raise LLMError("Claude API key is missing or invalid. Set ANTHROPIC_API_KEY.") from e
    except anthropic.RateLimitError as e:
        raise LLMError("Rate limited by the Claude API - wait a minute and retry.") from e
    except anthropic.APIStatusError as e:
        raise LLMError(f"Claude API error {e.status_code} during '{label}': {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LLMError(f"Could not reach the Claude API during '{label}'.") from e

    if usage is not None:
        usage.add(label, resp)
    if resp.stop_reason == "refusal":
        raise LLMError(f"Claude declined the '{label}' step.")
    if resp.stop_reason == "max_tokens":
        raise LLMError(f"'{label}' output was cut off at max_tokens; document may be too long.")
    if resp.parsed_output is None:
        raise LLMError(f"'{label}' did not return valid structured output.")
    return resp.parsed_output
