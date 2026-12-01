from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from PIL import Image

from app.config import GEMINI_API_KEY, GEMINI_MODEL

try:
    from google import genai
    from google.genai import types
    GENAI_SDK_AVAILABLE = True
except Exception:
    GENAI_SDK_AVAILABLE = False


class GeminiService:
    def __init__(self) -> None:
        self.api_key = GEMINI_API_KEY
        self.model_name = GEMINI_MODEL
        self.last_error: Optional[str] = None
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key) and GENAI_SDK_AVAILABLE

    def _get_client(self):
        if not self.is_configured:
            return None
        if self._client is None:
            self._client = genai.Client(
                api_key=self.api_key,
                http_options=types.HttpOptions(
                    timeout=18000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        return self._client

    def generate_json(
        self, prompt: str, images: Optional[list[Path]] = None
    ) -> tuple[Optional[dict[str, Any]], Optional[str]]:
        """
        Invoke Gemini with optional images and return (parsed_json, error_message).
        Never raises to callers so workflows can fall back gracefully.
        """
        client = self._get_client()
        if client is None:
            return None, "GEMINI_API_KEY not configured or google-genai unavailable"

        contents: list[Any] = []
        if images:
            for img_path in images[:3]:
                if img_path.exists():
                    try:
                        img = Image.open(img_path).convert("RGB")
                        img.thumbnail((1024, 1024))
                        contents.append(img)
                    except Exception:
                        pass
        contents.append(prompt)

        fallback_models = [
            self.model_name,
            "gemini-3.5-flash-lite",
            "gemini-3.1-flash-lite",
            "gemini-3.7-flash",
        ]
        # Preserve order without duplicates
        tried: list[str] = []
        candidates = [m for m in fallback_models if not (m in tried or tried.append(m))]

        last_err: Optional[str] = None
        for model_candidate in candidates:
            try:
                response = client.models.generate_content(
                    model=model_candidate,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )
                raw_text = (response.text or "").strip()
                if not raw_text:
                    last_err = f"Gemini ({model_candidate}) returned an empty response"
                    continue
                if raw_text.startswith("```"):
                    lines = raw_text.splitlines()
                    if lines and lines[0].startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].startswith("```"):
                        lines = lines[:-1]
                    raw_text = "\n".join(lines).strip()
                parsed = json.loads(raw_text)
                self.last_error = None
                return parsed, None
            except Exception as exc:
                last_err = f"Gemini API call failed on {model_candidate} ({type(exc).__name__}): {exc}"
                self.last_error = last_err
                # Retry next candidate on transient 5xx/404/429/timeout errors
                err_str = str(exc).upper()
                if any(
                    code in err_str
                    for code in ("404", "503", "504", "429", "UNAVAILABLE", "NOT_FOUND", "DEADLINE", "TIMED OUT", "TIMEOUT")
                ):
                    continue
                return None, last_err

        return None, last_err

    def test_connection(self) -> dict[str, Any]:
        if not self.is_configured:
            return {
                "configured": False,
                "reachable": False,
                "model": self.model_name,
                "message": "GEMINI_API_KEY missing or SDK unavailable",
            }
        data, err = self.generate_json(
            'Respond with JSON: {"status": "ok", "service": "gemini"}'
        )
        if data is not None:
            return {
                "configured": True,
                "reachable": True,
                "model": self.model_name,
                "message": "Gemini API verified",
            }
        return {
            "configured": True,
            "reachable": False,
            "model": self.model_name,
            "message": err or "Verification failed",
        }


gemini_service = GeminiService()
