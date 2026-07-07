"""Pluggable extraction providers.

An ``Extractor`` takes a normalised PNG and returns a validated
:class:`MTOExtraction`. Two implementations are provided:

- :class:`MockExtractor` — returns the hand-authored sample (no network, no key).
- :class:`GeminiExtractor` — calls Google AI Studio (Gemini) with a strict
  ``response_schema`` so the model is constrained to emit valid JSON. It performs
  one *repair retry* if the first response fails to parse/validate.

The provider is chosen by :func:`get_extractor` from settings. The pipeline layer
is responsible for falling back to the mock if a real provider fails, so the app
"never crashes on the happy path" even with a bad key or a network blip.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from app.config import Settings
from app.errors import ExtractionError
from app.mock.mock_mto import build_mock_extraction
from app.models.mto import MTOExtraction
from app.services.prompt import build_prompt

_REPAIR_HINT = (
    "\n\nYour previous response did not conform to the required JSON schema. "
    "Return ONLY a valid JSON object matching the schema, with no extra text."
)


@runtime_checkable
class Extractor(Protocol):
    name: str

    def extract(self, png_bytes: bytes) -> MTOExtraction: ...


class MockExtractor:
    """Returns the labelled sample extraction; used when no key is configured."""

    name = "mock"

    def extract(self, png_bytes: bytes) -> MTOExtraction:  # noqa: ARG002 - image unused by design
        return build_mock_extraction()


class GeminiExtractor:
    """Vision extraction via Google AI Studio (Gemini) with structured output."""

    name = "gemini"

    def __init__(self, api_key: str, model: str, timeout_ms: int = 60_000) -> None:
        # Imported lazily so the mock path has zero dependency on the SDK.
        from google import genai
        from google.genai import types

        self._types = types
        # A request timeout means a slow/hung model degrades to mock instead of
        # leaving the job stuck in "processing".
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        self._model = model
        self._prompt = build_prompt()

    def extract(self, png_bytes: bytes) -> MTOExtraction:
        result = self._call(png_bytes, self._prompt)
        if result is not None:
            return result
        # One repair retry with an explicit reminder to conform to the schema.
        result = self._call(png_bytes, self._prompt + _REPAIR_HINT)
        if result is not None:
            return result
        raise ExtractionError("Gemini did not return a valid MTO after a repair retry.")

    def _call(self, png_bytes: bytes, prompt: str) -> MTOExtraction | None:
        types = self._types

        # Disable "thinking" (gemini-2.5-flash enables it by default), which
        # otherwise adds large latency on dense visual reasoning. The strong
        # prompt + strict schema carry the accuracy; this keeps responses fast.
        thinking = None
        try:
            thinking = types.ThinkingConfig(thinking_budget=0)
        except Exception:  # noqa: BLE001 - older SDKs may lack ThinkingConfig
            thinking = None

        try:
            response = self._client.models.generate_content(
                model=self._model,
                contents=[
                    types.Part.from_bytes(data=png_bytes, mime_type="image/png"),
                    prompt,
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=MTOExtraction,
                    temperature=0.0,
                    thinking_config=thinking,
                ),
            )
        except Exception as exc:  # noqa: BLE001 - network/API errors -> uniform error
            raise ExtractionError(f"Gemini request failed: {exc}") from exc

        # The SDK parses into the pydantic model when response_schema is a model.
        parsed = getattr(response, "parsed", None)
        if isinstance(parsed, MTOExtraction):
            return parsed

        # Fallback: validate the raw JSON text ourselves.
        text = getattr(response, "text", None)
        if not text:
            return None
        try:
            return MTOExtraction.model_validate_json(text)
        except Exception:  # noqa: BLE001 - triggers repair retry / mock fallback
            return None


def get_extractor(settings: Settings) -> Extractor:
    """Select the provider from settings (real Gemini only if a key is present)."""
    if settings.use_gemini and settings.gemini_api_key.strip():
        return GeminiExtractor(
            settings.gemini_api_key.strip(),
            settings.gemini_model,
            timeout_ms=settings.gemini_timeout_ms,
        )
    return MockExtractor()
