"""AnnouncementLens 2.0 — Tesseract OCR + safe structured field extractor.

Never invents missing fields. Rejects irrelevant announcements.
Gracefully supports typed fallback when the Tesseract binary is not installed.
"""
from __future__ import annotations

import io
import re
import shutil
from datetime import datetime
from typing import Any, Optional

from PIL import Image

from backend.config import settings
from backend.schemas.models import Journey

try:
    import pytesseract
    if settings.tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
    _HAS_PYTESSERACT = True
except Exception:
    pytesseract = None  # type: ignore
    _HAS_PYTESSERACT = False


def get_ocr_status() -> dict[str, Any]:
    binary = shutil.which("tesseract") or (settings.tesseract_cmd if settings.tesseract_cmd else None)
    available = bool(_HAS_PYTESSERACT and binary)
    return {
        "available": available,
        "python_package": _HAS_PYTESSERACT,
        "binary_path": binary,
        "mode": "TESSERACT_OCR" if available else "TYPED_FALLBACK_ONLY",
        "note": (
            "Tesseract OCR ready (server-side)."
            if available
            else "Server Tesseract binary not found. The web app falls back to genuine in-browser OCR (tesseract.js) and typed review."
        ),
        "browser_ocr_fallback": "tesseract.js",
    }


def extract_text_from_image(image_bytes: bytes) -> dict[str, Any]:
    """Validate and safely parse uploaded image bytes, then run OCR if available."""
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(image_bytes) > max_bytes:
        return {"ok": False, "error": f"File exceeds {settings.max_upload_mb} MB limit.", "text": "", "ocr_used": False}

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in {"PNG", "JPEG", "JPG", "WEBP", "BMP"}:
                return {"ok": False, "error": f"Unsupported image format: {fmt}", "text": "", "ocr_used": False}
            width, height = img.size
            gray = img.convert("L")
            status = get_ocr_status()
            if status["available"] and pytesseract is not None:
                text = pytesseract.image_to_string(gray)
                return {
                    "ok": True,
                    "text": text.strip(),
                    "ocr_used": True,
                    "image_info": {"format": fmt, "width": width, "height": height},
                    "error": None,
                }
            return {
                "ok": True,
                "text": "",
                "ocr_used": False,
                "image_info": {"format": fmt, "width": width, "height": height},
                "error": "Tesseract OCR binary not installed locally — please review/enter announcement text below.",
            }
    except Exception as exc:
        return {"ok": False, "error": f"Invalid or unreadable image: {exc}", "text": "", "ocr_used": False}


def parse_announcement_text(raw_text: str, journey: Optional[Journey] = None) -> dict[str, Any]:
    """Deterministically extract transport announcement fields without inventing missing data."""
    text = " ".join(raw_text.strip().split())
    if not text:
        return {"relevant": False, "errors": ["Empty announcement text."], "extracted": {}, "unknown_fields": []}

    # Sanitize control characters (treat uploaded text as untrusted data)
    upper = re.sub(r"[\x00-\x1f\x7f]", " ", text).upper().replace("@", "0")

    service_id: Optional[str] = None
    # Match train numbers (4-5 digits) or flight codes (e.g. LH903, 6E-2142, LX1073)
    m_flight = re.search(r"\b([A-Z0-9]{2}[-\s]?\d{2,4})\b", upper)
    m_train = re.search(r"\b(TRAIN\s*(?:NO\.?\s*)?)?(\d{4,5})\b", upper)
    flight_code = m_flight.group(1).replace(" ", "") if (m_flight and any(ch.isalpha() for ch in m_flight.group(1))) else None
    if "FLIGHT" in upper and flight_code:
        service_id = flight_code
    elif m_train:
        service_id = m_train.group(2)
    elif flight_code:
        service_id = flight_code

    # Station / airport codes (known hints or explicit 3-4 uppercase letters next to labels)
    station_code: Optional[str] = None
    m_code = re.search(r"\b(?:AT|STN|STATION|AIRPORT|FROM|TO)\s+([A-Z]{3,4})\b", upper)
    if m_code and m_code.group(1) not in {"GATE", "PLAT", "TIME", "LATE", "DATE", "MINS"}:
        station_code = m_code.group(1)
    elif journey:
        for leg in journey.legs:
            for code in [leg.origin.code.upper(), leg.destination.code.upper()]:
                if re.search(rf"\b{re.escape(code)}\b", upper):
                    station_code = code
                    break
            if station_code:
                break

    # Platform or Gate
    platform_or_gate: Optional[str] = None
    m_plat = re.search(r"\b(?:PLATFORM|PLAT|PF)[\s.#:-]*(?:PF[\s.#:-]*)?([0-9]{1,2}[A-Z]?)\b", upper)
    m_gate = re.search(r"\b(?:GATE)[\s.#:-]*([A-Z]?[0-9]{1,3}[A-Z]?)\b", upper)
    if m_plat:
        platform_or_gate = f"PF {m_plat.group(1)}"
    elif m_gate:
        platform_or_gate = f"Gate {m_gate.group(1)}"

    # Delay minutes
    delay_minutes: Optional[int] = None
    m_delay = re.search(r"(?:DELAY(?:ED)?(?:\s+BY)?|LATE(?:\s+BY)?)\s*[:\-]?\s*(\d{1,3})\s*(?:MIN|MINS|MINUTES|M)\b", upper)
    m_delay_hr = re.search(r"(?:DELAY(?:ED)?|LATE)(?:\s+BY)?\s*(\d)\s*(?:HR|HRS|HOUR|HOURS)", upper)
    if m_delay:
        delay_minutes = int(m_delay.group(1))
    elif m_delay_hr:
        delay_minutes = int(m_delay_hr.group(1)) * 60

    # Status
    status: Optional[str] = None
    if re.search(r"\bCANCEL(?:LED|ED)?\b", upper):
        status = "CANCELLED"
    elif delay_minutes is not None or re.search(r"\bDELAY(?:ED)?|LATE|HOLD\b", upper):
        status = "DELAYED"
    elif re.search(r"\bON\s*TIME|RIGHT\s*TIME\b", upper):
        status = "ON_TIME"

    # Time strings (HH:MM) — extract up to 2 explicitly labeled times
    updated_eta: Optional[str] = None
    updated_dep: Optional[str] = None
    m_eta = re.search(r"\b(?:ETA|ARR(?:IVAL)?|EXP(?:ECTED)?\s*ARR(?:IVAL)?|ARRIVING)[\s:]*[^\d\n]{0,3}(\d{1,2}:\d{2})\b", upper)
    m_dep = re.search(r"\b(?:ETD|DEP(?:ARTURE)?|DEPARTS|NEW\s*DEP)[\s:]*[^\d\n]{0,3}(\d{1,2}:\d{2})\b", upper)
    if m_eta:
        updated_eta = m_eta.group(1)
    if m_dep:
        updated_dep = m_dep.group(1)

    # Service date
    service_date: Optional[str] = None
    m_date = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", upper)
    if m_date:
        service_date = m_date.group(1)

    extracted = {
        "service_id": service_id,
        "station_or_airport_code": station_code,
        "platform_or_gate": platform_or_gate,
        "delay_minutes": delay_minutes,
        "updated_arrival_hhmm": updated_eta,
        "updated_departure_hhmm": updated_dep,
        "status": status,
        "service_date": service_date,
    }
    unknown_fields = [k for k, v in extracted.items() if v is None]

    # Check transport relevance
    travel_keywords = bool(
        re.search(r"\b(TRAIN|FLIGHT|PLATFORM|PF|GATE|DELAY|LATE|CANCEL|DEPART|ARRIV|ETA|ETD|EXPRESS|SHATABDI|STATION|AIRPORT)\b", upper)
    )
    has_core_signal = any([service_id, platform_or_gate, delay_minutes is not None, status])
    relevant = travel_keywords and has_core_signal

    errors: list[str] = []
    if not relevant:
        errors.append("Text does not appear to be a valid train, flight, platform, or gate announcement.")

    # Match to active journey leg
    matched_leg_id: Optional[str] = None
    match_note = "No active journey provided."
    if journey and service_id:
        for leg in journey.legs:
            if leg.service_id.upper().replace("-", "") == service_id.upper().replace("-", ""):
                matched_leg_id = leg.id
                match_note = f"Matched {leg.mode.value.upper()} {leg.service_id} ({leg.origin.code} → {leg.destination.code})."
                break
        if matched_leg_id is None:
            match_note = f"Extracted service {service_id} does not match any leg in active journey."
            errors.append(match_note)
    elif journey:
        match_note = "No service identifier extracted; please confirm target leg manually."

    return {
        "relevant": relevant,
        "extracted": extracted,
        "unknown_fields": unknown_fields,
        "matched_leg_id": matched_leg_id,
        "match_note": match_note,
        "errors": errors,
        "raw_text": raw_text.strip(),
        "parsed_at": datetime.now().isoformat(),
    }
