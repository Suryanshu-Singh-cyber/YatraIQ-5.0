"""Sarvam AI service adapter (chat, speech-to-text, text-to-speech).

Uses the official Sarvam REST APIs with the ``SARVAM_API_KEY`` environment
variable sent as the ``api-subscription-key`` header:

- Chat: POST {base}/v2/chat/completions (OpenAI-compatible, model default
  ``sarvam-105b-conversations``)
- Speech-to-text: POST {base}/speech-to-text (multipart, model default
  ``saaras:v4``)
- Text-to-speech: POST {base}/text-to-speech (JSON, model default ``bulbul:v3``)

When the key is missing, callers fall back to the local grounded conversational
engine and browser voice tools. No key is ever sent to the frontend.
"""
from __future__ import annotations

import re
from typing import Any, Iterator, Optional

import httpx

from backend.config import settings

LANGUAGE_BCP47: dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "hinglish": "hi-IN",
    "bn": "bn-IN",
    "gu": "gu-IN",
    "kn": "kn-IN",
    "ml": "ml-IN",
    "mr": "mr-IN",
    "od": "od-IN",
    "pa": "pa-IN",
    "ta": "ta-IN",
    "te": "te-IN",
}

TTS_SUPPORTED_LANGUAGES = {"bn", "en", "gu", "hi", "hinglish", "kn", "ml", "mr", "od", "pa", "ta", "te"}


class SarvamError(RuntimeError):
    """Raised when a Sarvam AI API call fails."""


def sarvam_configured() -> bool:
    return bool(settings.sarvam_api_key)


def bcp47_for(language: str) -> str:
    return LANGUAGE_BCP47.get((language or "en").strip().lower(), "en-IN")


def check_sarvam_status() -> dict[str, Any]:
    configured = sarvam_configured()
    return {
        "configured": configured,
        "model": settings.sarvam_chat_model,
        "chat_endpoint": f"{settings.sarvam_base_url}/v2/chat/completions",
        "stt_model": settings.sarvam_stt_model,
        "stt_endpoint": f"{settings.sarvam_base_url}/speech-to-text",
        "tts_model": settings.sarvam_tts_model,
        "tts_speaker": settings.sarvam_tts_speaker,
        "tts_endpoint": f"{settings.sarvam_base_url}/text-to-speech",
        "note": (
            "Sarvam AI key configured: conversational chat, speech-to-text and text-to-speech are active."
            if configured
            else "SARVAM_API_KEY not set — using the local grounded conversational engine and browser voice tools."
        ),
    }


def _headers() -> dict[str, str]:
    return {
        "api-subscription-key": settings.sarvam_api_key,
        "Content-Type": "application/json",
    }


def _error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        err = body.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err.get("code") or body)
        if err:
            return str(err)
        for key in ("detail", "message"):
            if body.get(key):
                return str(body[key])
    except Exception:
        pass
    return f"Sarvam API returned HTTP {resp.status_code}"


def _extract_content(data: dict[str, Any]) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "".join(
            str(part.get("text", "")) for part in content if isinstance(part, dict)
        ).strip()
    return ""


def chat_completion(
    messages: list[dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.4,
    max_tokens: int = 900,
    session_id: Optional[str] = None,
) -> str:
    """Run one non-streaming Sarvam chat completion and return assistant text."""
    if not sarvam_configured():
        raise SarvamError("SARVAM_API_KEY is not configured.")
    headers = _headers()
    if session_id:
        headers["x-session-affinity"] = session_id
    payload = {
        "model": model or settings.sarvam_chat_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    try:
        with httpx.Client(timeout=settings.sarvam_timeout_seconds) as client:
            resp = client.post(f"{settings.sarvam_base_url}/v2/chat/completions", headers=headers, json=payload)
        if resp.status_code >= 400:
            raise SarvamError(_error_detail(resp))
        text = _extract_content(resp.json())
    except SarvamError:
        raise
    except Exception as exc:
        raise SarvamError(f"Sarvam chat request failed: {exc}") from exc
    if not text:
        raise SarvamError("Sarvam chat returned an empty response.")
    return text


def stream_chat_completion(
    messages: list[dict[str, str]],
    model: Optional[str] = None,
    temperature: float = 0.4,
    max_tokens: int = 900,
    session_id: Optional[str] = None,
) -> Iterator[str]:
    """Yield assistant text deltas from a streaming Sarvam chat completion."""
    if not sarvam_configured():
        raise SarvamError("SARVAM_API_KEY is not configured.")
    headers = _headers()
    if session_id:
        headers["x-session-affinity"] = session_id
    payload = {
        "model": model or settings.sarvam_chat_model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": True,
    }
    try:
        with httpx.Client(timeout=settings.sarvam_timeout_seconds) as client:
            with client.stream(
                "POST", f"{settings.sarvam_base_url}/v2/chat/completions", headers=headers, json=payload
            ) as resp:
                if resp.status_code >= 400:
                    resp.read()
                    raise SarvamError(_error_detail(resp))
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = httpx.Response(200, content=data).json()
                    except Exception:
                        continue
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = choices[0].get("delta") or {}
                    text = delta.get("content")
                    if isinstance(text, str) and text:
                        yield text
    except SarvamError:
        raise
    except Exception as exc:
        raise SarvamError(f"Sarvam chat stream failed: {exc}") from exc


def transcribe_audio(
    audio_bytes: bytes,
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
    language_code: str = "unknown",
    mode: str = "transcribe",
) -> dict[str, Any]:
    """Transcribe recorded speech using Sarvam speech-to-text."""
    if not sarvam_configured():
        raise SarvamError("SARVAM_API_KEY is not configured.")
    data: dict[str, str] = {"model": settings.sarvam_stt_model, "mode": mode}
    data["language_code"] = language_code if language_code and language_code.lower() != "unknown" else "unknown"
    files = {"file": (filename or "recording.webm", audio_bytes, content_type or "audio/webm")}
    try:
        with httpx.Client(timeout=max(settings.sarvam_timeout_seconds, 45.0)) as client:
            resp = client.post(
                f"{settings.sarvam_base_url}/speech-to-text",
                headers={"api-subscription-key": settings.sarvam_api_key},
                data=data,
                files=files,
            )
        if resp.status_code >= 400:
            raise SarvamError(_error_detail(resp))
        body = resp.json()
    except SarvamError:
        raise
    except Exception as exc:
        raise SarvamError(f"Sarvam speech-to-text request failed: {exc}") from exc
    return {
        "transcript": (body.get("transcript") or "").strip(),
        "language_code": body.get("language_code"),
        "model": settings.sarvam_stt_model,
        "engine": f"SARVAM:{settings.sarvam_stt_model}",
    }


def _clean_text_for_speech(text: str) -> str:
    clean = re.sub(r"```.*?```", " ", text, flags=re.S)
    clean = re.sub(r"[*_#`>|]", "", clean)
    clean = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1", clean)
    clean = re.sub(r"^\s*[-•]\s*", "", clean, flags=re.M)
    clean = re.sub(r"\s+", " ", clean).strip()
    return clean[:2400]


def synthesize_speech(
    text: str,
    language: str = "en",
    speaker: Optional[str] = None,
) -> dict[str, Any]:
    """Convert assistant text to speech using Sarvam text-to-speech (WAV base64)."""
    if not sarvam_configured():
        raise SarvamError("SARVAM_API_KEY is not configured.")
    lang = (language or "en").strip().lower()
    if lang not in TTS_SUPPORTED_LANGUAGES:
        raise SarvamError(
            f"Sarvam voices support English and Indian languages; '{language}' falls back to browser speech."
        )
    clean = _clean_text_for_speech(text)
    if not clean:
        raise SarvamError("No text to speak.")
    model = settings.sarvam_tts_model
    chosen_speaker = speaker or settings.sarvam_tts_speaker
    if chosen_speaker == "shubh" and model.startswith("bulbul:v4"):
        chosen_speaker = "shubh_enhi_ads"
    payload = {
        "text": clean,
        "language_code": bcp47_for(lang),
        "speaker": chosen_speaker,
        "model": model,
        "speech_sample_rate": 22050,
        "output_audio_codec": "wav",
        "enable_preprocessing": True,
    }
    try:
        with httpx.Client(timeout=max(settings.sarvam_timeout_seconds, 40.0)) as client:
            resp = client.post(
                f"{settings.sarvam_base_url}/text-to-speech",
                headers={"api-subscription-key": settings.sarvam_api_key},
                json=payload,
            )
        if resp.status_code >= 400:
            raise SarvamError(_error_detail(resp))
        body = resp.json()
    except SarvamError:
        raise
    except Exception as exc:
        raise SarvamError(f"Sarvam text-to-speech request failed: {exc}") from exc
    audios = body.get("audios") or []
    if not audios:
        raise SarvamError("Sarvam text-to-speech returned no audio.")
    return {
        "audio_base64": "".join(audios),
        "mime": "audio/wav",
        "language_code": bcp47_for(lang),
        "model": model,
        "speaker": chosen_speaker,
        "engine": f"SARVAM:{model}",
    }
