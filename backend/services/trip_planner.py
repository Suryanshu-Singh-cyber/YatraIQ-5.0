"""Multi-turn conversational trip planner for the assistant (Sarvam AI / YatraSaathi).

The backend is stateless: the conversation state (origin, destination, price
range) is rebuilt from the message history sent by the frontend on every turn.

Dialogue flow:
  1. Detect origin + destination (e.g. "I want to go Delhi to Lucknow").
  2. Ask the user for a price range per person.
  3. Compare train / flight / bus / car with clearly-labelled ESTIMATED fares
     and durations, live Open-Meteo weather for the destination, and recommend
     the best option for that budget.
"""
from __future__ import annotations

import math
import re
from typing import Any, Optional

MAJOR_CITIES: list[dict[str, Any]] = [
    {"name": "New Delhi", "aliases": ["delhi", "new delhi", "ndls", "dilli"], "lat": 28.6139, "lon": 77.2090},
    {"name": "Lucknow", "aliases": ["lucknow", "lko"], "lat": 26.8467, "lon": 80.9462},
    {"name": "Mumbai", "aliases": ["mumbai", "bombay", "csmt", "bom"], "lat": 19.0760, "lon": 72.8777},
    {"name": "Jaipur", "aliases": ["jaipur", "jai"], "lat": 26.9124, "lon": 75.7873},
    {"name": "Kanpur", "aliases": ["kanpur", "cnb"], "lat": 26.4499, "lon": 80.3319},
    {"name": "Varanasi", "aliases": ["varanasi", "banaras", "benares", "bsb"], "lat": 25.3176, "lon": 82.9739},
    {"name": "Agra", "aliases": ["agra"], "lat": 27.1767, "lon": 78.0081},
    {"name": "Patna", "aliases": ["patna", "pnbe"], "lat": 25.5941, "lon": 85.1376},
    {"name": "Kolkata", "aliases": ["kolkata", "calcutta", "ccu", "howrah"], "lat": 22.5726, "lon": 88.3639},
    {"name": "Bengaluru", "aliases": ["bengaluru", "bangalore", "blr"], "lat": 12.9716, "lon": 77.5946},
    {"name": "Hyderabad", "aliases": ["hyderabad", "secunderabad", "hyd"], "lat": 17.3850, "lon": 78.4867},
    {"name": "Chennai", "aliases": ["chennai", "madras", "maa"], "lat": 13.0827, "lon": 80.2707},
    {"name": "Pune", "aliases": ["pune"], "lat": 18.5204, "lon": 73.8567},
    {"name": "Ahmedabad", "aliases": ["ahmedabad", "amdavad"], "lat": 23.0225, "lon": 72.5714},
    {"name": "Chandigarh", "aliases": ["chandigarh"], "lat": 30.7333, "lon": 76.7794},
    {"name": "Bhopal", "aliases": ["bhopal"], "lat": 23.2599, "lon": 77.4126},
    {"name": "Indore", "aliases": ["indore"], "lat": 22.7196, "lon": 75.8577},
    {"name": "Nagpur", "aliases": ["nagpur"], "lat": 21.1458, "lon": 79.0882},
    {"name": "Surat", "aliases": ["surat"], "lat": 21.1702, "lon": 72.8311},
    {"name": "Kochi", "aliases": ["kochi", "cochin", "ernakulam"], "lat": 9.9312, "lon": 76.2673},
    {"name": "Goa", "aliases": ["goa", "panaji", "madgaon"], "lat": 15.2993, "lon": 74.1240},
    {"name": "Srinagar", "aliases": ["srinagar"], "lat": 34.0837, "lon": 74.7973},
    {"name": "Shimla", "aliases": ["shimla"], "lat": 31.1048, "lon": 77.1734},
    {"name": "Dehradun", "aliases": ["dehradun", "doon"], "lat": 30.3165, "lon": 78.0322},
    {"name": "Prayagraj", "aliases": ["prayagraj", "allahabad"], "lat": 25.4358, "lon": 81.8463},
    {"name": "Amritsar", "aliases": ["amritsar"], "lat": 31.6340, "lon": 74.8723},
    {"name": "Coimbatore", "aliases": ["coimbatore"], "lat": 11.0168, "lon": 76.9558},
    {"name": "Guwahati", "aliases": ["guwahati"], "lat": 26.1445, "lon": 91.7362},
    {"name": "Ranchi", "aliases": ["ranchi"], "lat": 23.3441, "lon": 85.3096},
    {"name": "Raipur", "aliases": ["raipur"], "lat": 21.2514, "lon": 81.6296},
    {"name": "Jodhpur", "aliases": ["jodhpur"], "lat": 26.2389, "lon": 73.0243},
    {"name": "Udaipur", "aliases": ["udaipur"], "lat": 24.5854, "lon": 73.7125},
    {"name": "Visakhapatnam", "aliases": ["visakhapatnam", "vizag"], "lat": 17.6868, "lon": 83.2185},
    {"name": "Bhubaneswar", "aliases": ["bhubaneswar"], "lat": 20.2961, "lon": 85.8245},
]


def _norm_lang(language: Optional[str]) -> str:
    lang = (language or "en").strip().lower()
    if lang in {"hi", "hi-in", "hindi"}:
        return "hi"
    if lang in {"hinglish", "hi-en", "en-hi"}:
        return "hinglish"
    if lang in {"en", "en-in", "english"}:
        return "en"
    return lang[:5] or "en"


def find_cities(text: str) -> list[dict[str, Any]]:
    """Return unique cities mentioned in text, in order of first appearance."""
    low = (text or "").lower()
    hits: list[tuple[int, dict[str, Any]]] = []
    for city in MAJOR_CITIES:
        best: Optional[int] = None
        for alias in city["aliases"]:
            m = re.search(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", low)
            if m and (best is None or m.start() < best):
                best = m.start()
        if best is not None:
            hits.append((best, city))
    hits.sort(key=lambda item: item[0])
    seen: set[str] = set()
    result: list[dict[str, Any]] = []
    for _, city in hits:
        if city["name"] not in seen:
            seen.add(city["name"])
            result.append({"name": city["name"], "lat": city["lat"], "lon": city["lon"]})
    return result


def haversine_km(a: dict[str, Any], b: dict[str, Any]) -> float:
    r = 6371.0
    lat1, lon1, lat2, lon2 = map(math.radians, [a["lat"], a["lon"], b["lat"], b["lon"]])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


BUDGET_WORDS = ["budget", "price", "fare", "cost", "rupees", "rs", "inr", "₹", "range", "afford", "spend", "kitna", "paise", "daam", "keemat", "कीमत", "बजट", "पैसे", "खर्च", "सीमा", "कम"]
UNLIMITED_WORDS = ["no limit", "no budget", "any budget", "anything", "jaisa bhi", "koi limit nahi", "no price limit", "unlimited", "not sure", "whatever", "koi bound nahi", "कोई सीमा नहीं", "कोई लिमिट नहीं", "फ्लेक्सिबल", "flexible"]


def parse_budget(text: str) -> Optional[dict[str, Any]]:
    """Parse a price range from free text. Returns None if no amount is found."""
    t = (text or "").lower().replace(",", "").strip()
    if not t:
        return None
    if any(word in t for word in UNLIMITED_WORDS):
        return {"min": None, "max": None, "unlimited": True, "label": "No limit"}
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|thousand)?\s*(?:-|–|to)\s*₹?\s*(?:rs\.?\s*)?(\d+(?:\.\d+)?)\s*(k|thousand)?", t)
    if m:
        lo = float(m.group(1)) * (1000 if m.group(2) else 1)
        hi = float(m.group(3)) * (1000 if m.group(4) else 1)
        if hi < lo:
            lo, hi = hi, lo
        return {"min": lo, "max": hi, "unlimited": False, "label": f"₹{int(lo):,}–₹{int(hi):,}"}
    m = re.search(r"(?:under|below|less than|upto|up to|max|within|budget(?: is| of)?|around|about|rs\.?|₹|inr)\s*₹?\s*(?:rs\.?\s*)?(\d+(?:\.\d+)?)\s*(k|thousand)?", t)
    if m:
        val = float(m.group(1)) * (1000 if m.group(2) else 1)
        return {"min": None, "max": val, "unlimited": False, "label": f"up to ₹{int(val):,}"}
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|thousand)?\s*(?:se kam|से कम|or less|ke andar|के अंदर|tak|तक|max|only)", t)
    if m:
        val = float(m.group(1)) * (1000 if m.group(2) else 1)
        return {"min": None, "max": val, "unlimited": False, "label": f"up to ₹{int(val):,}"}
    m = re.match(r"^\s*(?:₹|rs\.?|inr)?\s*(\d+(?:\.\d+)?)\s*(k|thousand)?\s*(?:per person|pp|only|rupees|inr|₹)?\s*$", t)
    if m:
        val = float(m.group(1)) * (1000 if m.group(2) else 1)
        return {"min": None, "max": val, "unlimited": False, "label": f"up to ₹{int(val):,}"}
    return None


PLANNING_WORDS = [
    "plan", "trip", "itinerary", "travel", "travelling", "traveling", "go to", "going to",
    "want to go", "need to go", "how to reach", "how do i reach", "best option", "best options",
    "train or flight", "flight or train", "train vs flight", "flight vs train", "which is best",
    "kaise jau", "kaise jaun", "kaise pahunche", "jana hai", "jana h", "route", "journey to",
    "from ", "reach ", "comparison", "compare train", "book train", "book flight", "cheapest",
    "fastest", "weather", "mausam", "मौसम",
]
RECOVERY_WORDS = [
    "connection", "connecting", "catch", "miss", "cancel", "delay", "delayed", "wait",
    "platform", "gate", "recovery", "option bache", "bachenge", "rescue", "stranded",
    "meri train", "my train", "my flight", "what should i do", "rebook",
]
RESET_WORDS = [
    "new route", "naya route", "new trip", "start over", "another route",
    "change route", "nayi journey", "नया रूट", "reset",
]


def _normalize_history(history: Optional[list[dict[str, Any]]]) -> list[tuple[str, str]]:
    msgs: list[tuple[str, str]] = []
    for item in history or []:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").lower()
        content = item.get("content") or item.get("text") or ""
        if role in {"user", "assistant"} and str(content).strip():
            msgs.append((role, str(content).strip()))
    return msgs


def _apply_cities(origin, dest, cities, low):
    if len(cities) >= 2:
        o, d = cities[0], cities[1]
        if o["name"] != d["name"]:
            return o, d
    if len(cities) == 1:
        c = cities[0]
        has_from = bool(re.search(r"\bfrom\b", low))
        has_to = bool(re.search(r"\bto\b|→|->", low))
        if origin is None and dest is None:
            if has_to and not has_from:
                return None, c
            return c, None
        if origin is not None and dest is None:
            if c["name"] != origin["name"]:
                if has_from and not has_to:
                    return c, None
                return origin, c
        if dest is not None and origin is None:
            if c["name"] != dest["name"]:
                return c, dest
        if origin is not None and dest is not None:
            if has_from:
                return c, (dest if c["name"] != dest["name"] else None)
            if has_to and c["name"] != origin["name"]:
                return origin, c
    return origin, dest


def analyze_conversation(message: str, history: Optional[list[dict[str, Any]]] = None, language: str = "en") -> dict[str, Any]:
    lang = _norm_lang(language)
    msgs = _normalize_history(history)
    origin: Optional[dict[str, Any]] = None
    dest: Optional[dict[str, Any]] = None
    budget: Optional[dict[str, Any]] = None
    awaiting_budget = False

    for role, content in msgs:
        low = content.lower()
        if role == "assistant":
            if "?" in content and any(w in low for w in ["price range", "budget", "कीमत", "daam", "price"]):
                awaiting_budget = True
            continue
        if any(w in low for w in RESET_WORDS):
            origin = dest = None
            budget = None
            awaiting_budget = False
        cities = find_cities(content)
        if cities:
            origin, dest = _apply_cities(origin, dest, cities, low)
        parsed = parse_budget(content)
        if parsed and (awaiting_budget or any(w in low for w in BUDGET_WORDS) or any(w in low for w in UNLIMITED_WORDS)):
            budget = parsed
            awaiting_budget = False

    low = (message or "").lower()
    if any(w in low for w in RESET_WORDS):
        origin = dest = None
        budget = None
        awaiting_budget = False
    cities_now = find_cities(message or "")
    if cities_now:
        origin, dest = _apply_cities(origin, dest, cities_now, low)
    parsed_now = parse_budget(message or "")
    if parsed_now and (awaiting_budget or any(w in low for w in BUDGET_WORDS) or any(w in low for w in UNLIMITED_WORDS) or len((message or "").strip()) <= 24):
        budget = parsed_now
        awaiting_budget = False

    asks_weather = bool(re.search(r"weather|mausam|मौसम|temperature|rain|raining|बारिश|barish", low))
    focus = "best"
    if any(w in low for w in ["cheapest", "cheap", "sasta", "sasti", "सस्ता", "economical", "budget option"]):
        focus = "cheapest"
    elif any(w in low for w in ["fastest", "quickest", "jaldi", "sabse fast", "fast option", "तेज़"]):
        focus = "fastest"
    if asks_weather:
        focus = "weather"

    recovery_hit = any(w in low for w in RECOVERY_WORDS)
    planning_hit = any(w in low for w in PLANNING_WORDS)
    has_route_history = bool(origin and dest)
    handled = False
    if has_route_history:
        handled = True
    elif len(cities_now) >= 2:
        handled = True
    elif len(cities_now) == 1 and planning_hit and not recovery_hit:
        handled = True

    if not handled:
        return {"handled": False, "language": lang, "stage": "none", "focus": focus}

    if origin is None:
        stage = "need_origin"
    elif dest is None:
        stage = "need_destination"
    elif asks_weather:
        stage = "ready"
    elif budget is None:
        stage = "need_budget"
    else:
        stage = "ready"
    return {
        "handled": True,
        "language": lang,
        "origin": origin,
        "destination": dest,
        "budget": budget,
        "awaiting_budget": awaiting_budget,
        "focus": focus,
        "asks_weather": asks_weather,
        "stage": stage,
    }


DISCLAIMER = (
    "Read-only decision support. Fares and durations are ESTIMATED starter ranges — "
    "verify live fares and timings before booking. YatraSaathi never performs bookings or sends messages."
)


def _pick(lang: str, en: str, hi: str, hinglish: str) -> str:
    if lang == "hi":
        return hi
    if lang == "hinglish":
        return hinglish
    return en


def quick_replies_for(stage: str, lang: str) -> list[str]:
    if stage == "need_budget":
        if lang == "hi":
            return ["₹1,500 से कम", "₹1,500–₹3,000", "₹3,000–₹6,000", "कोई सीमा नहीं"]
        if lang == "hinglish":
            return ["₹1,500 se kam", "₹1,500–₹3,000", "₹3,000–₹6,000", "Koi limit nahi"]
        return ["Under ₹1,500", "₹1,500–₹3,000", "₹3,000–₹6,000", "No limit"]
    if stage == "ready":
        if lang == "hi":
            return ["सबसे सस्ता विकल्प", "सबसे तेज़ विकल्प", "वहाँ का मौसम", "नया रूट"]
        if lang == "hinglish":
            return ["Sabse sasta option", "Sabse fast option", "Wahan ka mausam", "Naya route"]
        return ["Cheapest option", "Fastest option", "Weather there", "New route"]
    if lang == "hi":
        return ["दिल्ली से लखनऊ", "मुंबई से पुणे", "जयपुर की 3-दिन यात्रा"]
    if lang == "hinglish":
        return ["Delhi se Lucknow", "Mumbai se Pune", "Jaipur 3-day trip"]
    return ["Delhi to Lucknow", "Mumbai to Pune", "Plan a 3-day Jaipur trip"]


MODE_NAMES = {
    "hi": {"train": "ट्रेन", "flight": "फ्लाइट", "bus": "बस", "car": "कार"},
    "hinglish": {"train": "Train", "flight": "Flight", "bus": "Bus", "car": "Car"},
    "en": {"train": "Train", "flight": "Flight", "bus": "Bus", "car": "Car"},
}


def _reply_need_origin(lang: str) -> str:
    return _pick(
        lang,
        "Sure! Which city are you starting from, and where do you want to go?",
        "ज़रूर! आप किस शहर से शुरू कर रहे हैं और कहाँ जाना है?",
        "Zaroor! Aap kis city se start kar rahe hain aur kahan jana hai?",
    )


def _reply_need_destination(origin: dict[str, Any], lang: str) -> str:
    return _pick(
        lang,
        f"Got it — starting from **{origin['name']}**. Which city do you want to go to?",
        f"ठीक है — शुरुआत **{origin['name']}** से। आप किस शहर जाना चाहते हैं?",
        f"Got it — start **{origin['name']}** se. Aap kis city jana chahte hain?",
    )


def _reply_need_budget(origin: dict[str, Any], dest: dict[str, Any], dist: float, lang: str) -> str:
    route = f"{origin['name']} → {dest['name']}"
    km = int(round(dist))
    return _pick(
        lang,
        f"Great — **{route}** (~{km} km). I can compare **train vs flight** (and bus/car) for you.\n\nWhat is your **price range per person**? For example: Under ₹1,500, ₹1,500–₹3,000, or ₹3,000–₹6,000.",
        f"बढ़िया — **{route}** (~{km} कि.मी.)। मैं आपके लिए **ट्रेन और फ्लाइट** (साथ ही बस/कार) की तुलना कर सकता हूँ।\n\nआपकी **प्रति व्यक्ति कीमत सीमा** क्या है? जैसे: ₹1,500 से कम, ₹1,500–₹3,000, या ₹3,000–₹6,000।",
        f"Great — **{route}** (~{km} km). Main aapke liye **train vs flight** (aur bus/car) compare kar sakta hoon.\n\nAapki **price range per person** kya hai? Jaise: ₹1,500 se kam, ₹1,500–₹3,000, ya ₹3,000–₹6,000.",
    )


def _weather_line(dest: dict[str, Any], weather: Optional[dict[str, Any]], lang: str) -> str:
    if not (weather and weather.get("status") == "AVAILABLE"):
        return ""
    cond = weather.get("condition") or "Clear"
    temp = weather.get("temperature_c")
    temp_txt = f"{temp:.0f}°C" if isinstance(temp, (int, float)) else ""
    updated = str(weather.get("observed_at") or "")
    hm = updated[11:16] if len(updated) >= 16 else ""
    suffix = f", {hm}" if hm else ""
    return _pick(
        lang,
        f"**Live weather in {dest['name']}:** {cond}, {temp_txt} (Open-Meteo{suffix}).",
        f"**{dest['name']} में लाइव मौसम:** {cond}, {temp_txt} (Open-Meteo{suffix})।",
        f"**{dest['name']} ka live mausam:** {cond}, {temp_txt} (Open-Meteo{suffix}).",
    )


def _reason(best: dict[str, Any], lang: str) -> str:
    mode = best["mode"]
    typical = f"₹{best['fare_typical']:,}"
    if mode == "train":
        return _pick(
            lang,
            f"It keeps your total cost around {typical} per person with no airport transfers — the best balance of price and comfort on this route.",
            f"इसमें कुल खर्च लगभग {typical} प्रति व्यक्ति है और एयरपोर्ट ट्रांसफर की ज़रूरत नहीं — इस रूट पर कीमत और आराम का सबसे अच्छा संतुलन।",
            f"Isme total kharch lagbhag {typical} per person hai aur airport transfer ki zaroorat nahi — is route par price aur comfort ka best balance.",
        )
    if mode == "flight":
        return _pick(
            lang,
            f"It is the fastest option and fits your budget — around {typical} per person. Book early for lower fares.",
            f"यह सबसे तेज़ विकल्प है और आपके बजट में आता है — लगभग {typical} प्रति व्यक्ति। कम किराए के लिए जल्दी बुक करें।",
            f"Yeh sabse fast option hai aur aapke budget mein aata hai — lagbhag {typical} per person. Kam fare ke liye jaldi book karein.",
        )
    if mode == "bus":
        return _pick(
            lang,
            f"It is the cheapest option at around {typical} per person; the journey takes longer but saves money.",
            f"यह सबसे सस्ता विकल्प है, लगभग {typical} प्रति व्यक्ति; सफर लंबा है पर पैसे बचते हैं।",
            f"Yeh sabse sasta option hai, lagbhag {typical} per person; safar lamba hai par paise bachte hain.",
        )
    return _pick(
        lang,
        f"It is flexible and door-to-door at around {typical} for the whole car (fuel + tolls estimate).",
        f"यह लचीला और डोर-टू-डोर है, पूरी कार के लिए लगभग {typical} (पेट्रोल + टोल अनुमान)।",
        f"Yeh flexible aur door-to-door hai, poori car ke liye lagbhag {typical} (fuel + tolls estimate).",
    )


def _budget_note(budget: Optional[dict[str, Any]], best: dict[str, Any], cheapest: dict[str, Any], lang: str) -> str:
    if not budget:
        return ""
    if budget.get("unlimited"):
        return _pick(
            lang,
            "No price limit — I picked the best overall option.",
            "कोई कीमत सीमा नहीं — मैंने सबसे अच्छा विकल्प चुना है।",
            "No price limit — maine best overall option chuna hai.",
        )
    bmax = budget.get("max")
    if not bmax:
        return ""
    if best["fare_typical"] > bmax:
        return _pick(
            lang,
            f"Your budget of ₹{int(bmax):,} is a little tight for {best['label']}; the cheapest option is **{cheapest['label']}** around ₹{cheapest['fare_typical']:,} per person.",
            f"आपका बजट ₹{int(bmax):,} {MODE_NAMES['hi'].get(best['mode'], best['label'])} के लिए थोड़ा कम है; सबसे सस्ता विकल्प **{MODE_NAMES['hi'].get(cheapest['mode'], cheapest['label'])}** है, लगभग ₹{cheapest['fare_typical']:,} प्रति व्यक्ति।",
            f"Aapka budget ₹{int(bmax):,} {best['label']} ke liye thoda tight hai; sabse sasta option **{cheapest['label']}** hai, lagbhag ₹{cheapest['fare_typical']:,} per person.",
        )
    return _pick(
        lang,
        f"This fits your budget of up to ₹{int(bmax):,} per person.",
        f"यह आपके ₹{int(bmax):,} प्रति व्यक्ति के बजट में आता है।",
        f"Yeh aapke ₹{int(bmax):,} per person budget mein aa jata hai.",
    )


def _reply_ready(origin, dest, dist, options, picked, budget, weather, focus, lang):
    route = f"{origin['name']} → {dest['name']}"
    km = int(round(dist))
    modes = MODE_NAMES.get(lang, MODE_NAMES["en"])
    best = picked["best"]
    cheapest = picked["cheapest"]
    lines: list[str] = []
    if lang == "hi":
        lines.append(f"**{route}** (~{km} कि.मी.) के लिए मेरी तुलना (कीमतें ESTIMATED, प्रति व्यक्ति):")
    elif lang == "hinglish":
        lines.append(f"**{route}** (~{km} km) ke liye meri comparison (fares ESTIMATED, per person):")
    else:
        lines.append(f"Here is my comparison for **{route}** (~{km} km, fares are ESTIMATED per person):")
    lines.append("")
    for o in options:
        tag_bits = []
        if o["is_best"]:
            tag_bits.append(_pick(lang, "best", "सबसे अच्छा", "best"))
        if "cheapest" in o["tags"] and o["mode"] != best["mode"]:
            tag_bits.append(_pick(lang, "cheapest", "सबसे सस्ता", "cheapest"))
        if "fastest" in o["tags"] and o["mode"] != best["mode"]:
            tag_bits.append(_pick(lang, "fastest", "सबसे तेज़", "fastest"))
        tag = f" — **{', '.join(tag_bits)}**" if tag_bits else ""
        lines.append(f"- **{modes.get(o['mode'], o['label'])}** — ~{o['duration_label']} · {o['fare_label']}{tag} · {o['note']}")
    lines.append("")
    pick_label = _pick(
        lang,
        f"**My pick: {modes.get(best['mode'], best['label'])}**",
        f"**मेरी पसंद: {modes.get(best['mode'], best['label'])}**",
        f"**Meri pick: {modes.get(best['mode'], best['label'])}**",
    )
    intro = ""
    if focus == "cheapest":
        intro = _pick(lang, "You asked for the cheapest option. ", "आपने सबसे सस्ता विकल्प पूछा था। ", "Aapne sabse sasta option poocha tha. ")
    elif focus == "fastest":
        intro = _pick(lang, "You asked for the fastest option. ", "आपने सबसे तेज़ विकल्प पूछा था। ", "Aapne sabse fast option poocha tha. ")
    lines.append(f"{pick_label}. {intro}{_reason(best, lang)}")
    note = _budget_note(budget, best, cheapest, lang)
    if note:
        lines.append("")
        lines.append(note)
    wline = _weather_line(dest, weather, lang)
    if wline:
        lines.append("")
        lines.append(wline)
    lines.append("")
    lines.append(_pick(
        lang,
        "Fares and times are ESTIMATED — please check live fares before booking. Ask me for the cheapest or fastest option, the weather there, or a day-by-day plan.",
        "किराए और समय ESTIMATED हैं — बुकिंग से पहले लाइव किराए ज़रूर जांचें। मुझसे सबसे सस्ता/तेज़ विकल्प, मौसम या दिन-प्रतिदिन का प्लान पूछें।",
        "Fares aur time ESTIMATED hain — booking se pehle live fares zaroor check karein. Mujhse cheapest/fastest option, mausam ya day-by-day plan poochhein.",
    ))
    return "\n".join(lines)


def build_planner_result(analysis: dict[str, Any], weather: Optional[dict[str, Any]] = None, language: Optional[str] = None) -> dict[str, Any]:
    lang = _norm_lang(language or analysis.get("language"))
    stage = analysis.get("stage", "none")
    origin = analysis.get("origin")
    dest = analysis.get("destination")
    budget = analysis.get("budget")
    focus = analysis.get("focus", "best")
    tools = ["plan_route_options"]
    options: list[dict[str, Any]] = []
    picked = None
    plan = None
    if stage == "need_origin":
        reply = _reply_need_origin(lang)
    elif stage == "need_destination" and origin:
        reply = _reply_need_destination(origin, lang)
    elif stage == "need_budget" and origin and dest:
        dist, options = _build_options(origin, dest)
        reply = _reply_need_budget(origin, dest, dist, lang)
    elif stage == "ready" and origin and dest:
        dist, options = _build_options(origin, dest)
        picked = _pick_best(options, budget, focus)
        reply = _reply_ready(origin, dest, dist, options, picked, budget, weather, focus, lang)
        tools.append("get_weather")
        live_weather = weather if (weather and weather.get("status") == "AVAILABLE") else None
        plan = {
            "origin": origin,
            "destination": dest,
            "distance_km": int(round(dist)),
            "budget": budget,
            "focus": focus,
            "options": options,
            "best_mode": picked["best"]["mode"],
            "best_label": picked["best"]["label"],
            "weather": live_weather,
            "data_mode": "ESTIMATED",
        }
    else:
        reply = _reply_need_origin(lang)

    qr_stage = stage if stage in {"need_budget", "ready"} else "start"
    return {
        "reply": reply,
        "plan": plan,
        "quick_replies": quick_replies_for(qr_stage, lang),
        "stage": stage,
        "tools_called": tools,
        "slots": {"origin": origin, "destination": dest, "budget": budget},
        "language": lang,
    }


def planner_prompt(
    analysis: dict[str, Any],
    result: dict[str, Any],
    message: str,
    history: Optional[list[dict[str, Any]]],
    lang: str,
) -> list[dict[str, str]]:
    """Build a grounded chat prompt for the Sarvam conversational model."""
    import json

    stage = result.get("stage")
    system = (
        "You are YatraSaathi, a warm, concise Indian travel assistant powered by Sarvam AI inside YatraIQ 5.0.\n"
        f"Reply ONLY in language code '{lang}' (en = English, hi = Hindi in Devanagari, hinglish = Roman Hindi mixed with English).\n"
        "You are running a multi-turn trip planning conversation. Use PLANNER_STATE and ESTIMATED_RESULT below as the only facts.\n"
        "Rules:\n"
        "- Never invent live fares, seat availability or booking confirmations. Fares and times are ESTIMATED ranges.\n"
        "- If stage is need_budget: briefly say you can compare train vs flight (and bus/car), then ask the user for their price range per person. Keep it to 2 short sentences.\n"
        "- If stage is ready: state the best option clearly for the user's budget, compare train vs flight (and bus/car) with the given fares and durations, mention live weather if it is present, and end with one short follow-up question.\n"
        "- If stage is need_origin or need_destination: ask for the missing city in a friendly way.\n"
        "- Keep the answer under 150 words. Use **bold** for the recommendation and prices; short bullet points are fine.\n"
        "- Do not mention internal tool names, slots or JSON.\n"
    )
    state = {
        "stage": stage,
        "slots": result.get("slots"),
        "plan": result.get("plan"),
        "draft_reply": result.get("reply"),
        "quick_replies": result.get("quick_replies"),
    }
    user = (
        f"USER_MESSAGE: {message}\n\n"
        f"PLANNER_STATE: {json.dumps({k: v for k, v in state.items() if k not in {'plan', 'draft_reply', 'quick_replies'}}, ensure_ascii=False)}\n\n"
        f"ESTIMATED_RESULT: {json.dumps({k: state[k] for k in ('plan', 'draft_reply', 'quick_replies')}, ensure_ascii=False)[:3500]}"
    )
    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for role, content in _normalize_history(history)[-8:]:
        messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user})
    return messages


def _r(x: float, step: int = 10) -> int:
    return int(round(x / step) * step)


def _fmt_duration(hours: float) -> str:
    minutes = int(round(hours * 60 / 5.0) * 5)
    h, m = divmod(minutes, 60)
    if h and m:
        return f"{h}h {m:02d}m"
    if h:
        return f"{h}h"
    return f"{m}m"


def _build_options(origin: dict[str, Any], dest: dict[str, Any]) -> tuple[float, list[dict[str, Any]]]:
    air_km = max(40.0, haversine_km(origin, dest))
    dist = max(60.0, air_km * 1.22)
    options: list[dict[str, Any]] = []
    t_fare = 280 + 1.35 * dist
    options.append({
        "mode": "train", "label": "Train",
        "duration_hours": round(0.5 + dist / 80.0, 2),
        "fare_min": _r(t_fare * 0.72), "fare_max": _r(t_fare * 1.45), "fare_typical": _r(t_fare),
        "note": "Comfortable A/C chair car or sleeper; station-to-station.",
    })
    if air_km >= 250:
        f_fare = 1500 + 6.8 * air_km
        options.append({
            "mode": "flight", "label": "Flight",
            "duration_hours": round(0.9 + air_km / 700.0 + 2.0, 2),
            "fare_min": _r(f_fare * 0.75, 50), "fare_max": _r(f_fare * 1.4, 50), "fare_typical": _r(f_fare, 50),
            "note": "Fastest; includes ~2h airport check-in and transfer buffer.",
        })
    b_fare = 180 + 1.45 * dist
    options.append({
        "mode": "bus", "label": "Bus",
        "duration_hours": round(0.8 + dist / 45.0, 2),
        "fare_min": _r(b_fare * 0.7), "fare_max": _r(b_fare * 1.35), "fare_typical": _r(b_fare),
        "note": "Cheapest road option; overnight A/C coaches run on many routes.",
    })
    c_fare = 650 + 11.5 * dist
    options.append({
        "mode": "car", "label": "Car (road trip)",
        "duration_hours": round(0.6 + dist / 55.0, 2),
        "fare_min": _r(c_fare * 0.85, 50), "fare_max": _r(c_fare * 1.2, 50), "fare_typical": _r(c_fare, 50),
        "note": "Door-to-door; estimated fuel + tolls for the whole car.",
    })
    for o in options:
        o["duration_label"] = _fmt_duration(o["duration_hours"])
        o["fare_label"] = f"₹{o['fare_min']:,}–₹{o['fare_max']:,}"
        o["data_mode"] = "ESTIMATED"
    return dist, options


def _pick_best(options: list[dict[str, Any]], budget: Optional[dict[str, Any]], focus: str = "best") -> dict[str, Any]:
    cheapest = min(options, key=lambda o: o["fare_typical"])
    fastest = min(options, key=lambda o: o["duration_hours"])
    budget_max = (budget or {}).get("max") if budget else None
    unlimited = bool(budget and budget.get("unlimited"))
    if focus == "cheapest":
        best = cheapest
    elif focus == "fastest":
        best = fastest
    else:
        min_f = min(o["fare_typical"] for o in options)
        max_f = max(o["fare_typical"] for o in options)
        min_t = min(o["duration_hours"] for o in options)
        max_t = max(o["duration_hours"] for o in options)
        comfort = {"train": 0.82, "flight": 0.9, "bus": 0.55, "car": 0.72}

        def score(o: dict[str, Any]) -> float:
            cost = 1 - (o["fare_typical"] - min_f) / max(1.0, max_f - min_f)
            time_s = 1 - (o["duration_hours"] - min_t) / max(0.01, max_t - min_t)
            return 45 * cost + 35 * time_s + 20 * comfort.get(o["mode"], 0.6)

        best = max(options, key=score)
        if budget_max and not unlimited:
            typical_ok = [o for o in options if o["fare_typical"] <= budget_max]
            if typical_ok:
                best = min(typical_ok, key=lambda o: o["duration_hours"])
            else:
                feasible = [o for o in options if o["fare_min"] <= budget_max]
                if feasible:
                    best = max(feasible, key=score)
    for o in options:
        tags: list[str] = []
        if o["mode"] == cheapest["mode"]:
            tags.append("cheapest")
        if o["mode"] == fastest["mode"]:
            tags.append("fastest")
        if o["mode"] == best["mode"]:
            tags.append("best")
        o["tags"] = tags
        o["is_best"] = o["mode"] == best["mode"]
    return {"best": best, "cheapest": cheapest, "fastest": fastest}
