"""Curated global tourism dataset & deterministic weather-aware itinerary builder.

All curated attraction descriptions, durations, and budget ranges are clearly
labeled as starter estimates — no live opening hours or ticket prices are fabricated.
"""
from __future__ import annotations

import uuid
from typing import Any, Optional

from backend.schemas.models import DataMode, ItineraryRequest

CURATED_DESTINATIONS: list[dict[str, Any]] = [
    {
        "id": "dest-india-jaipur",
        "name": "Jaipur & Amber",
        "country": "India",
        "city": "Jaipur",
        "region": "South Asia",
        "lat": 26.9124,
        "lon": 75.7873,
        "best_season": "Oct – Mar",
        "categories": ["heritage", "culture", "food", "shopping", "family"],
        "budget_tier": "Budget",
        "estimated_daily_cost": {"INR": 3500, "USD": 42, "EUR": 38},
        "description": "Pink City forts, royal courtyards, Rajasthani cuisine, and winter-friendly desert weather.",
        "image_gradient": "from-amber-600/80 via-rose-700/70 to-slate-900",
        "attractions": [
            {"title": "Amber Fort Morning Walk", "category": "heritage", "duration": 2.5, "cost_inr": 550, "indoor_alt": "City Palace Textile Gallery"},
            {"title": "Hawa Mahal & Old Bazaar", "category": "culture", "duration": 2.0, "cost_inr": 250, "indoor_alt": "Johari Bazaar Covered Arcades"},
            {"title": "Albert Hall Museum", "category": "culture", "duration": 1.5, "cost_inr": 300, "indoor_alt": "Albert Hall Indoor Galleries"},
            {"title": "Nahargarh Sunset Overlook", "category": "nature", "duration": 2.0, "cost_inr": 200, "indoor_alt": "Bapu Bazaar Evening Food Walk"},
        ],
    },
    {
        "id": "dest-india-shimla",
        "name": "Shimla & Kufri",
        "country": "India",
        "city": "Shimla",
        "region": "South Asia",
        "lat": 31.1048,
        "lon": 77.1734,
        "best_season": "Dec – Feb (Snow) / Apr – Jun",
        "categories": ["mountains", "winter", "family", "nature"],
        "budget_tier": "Budget",
        "estimated_daily_cost": {"INR": 4200, "USD": 50, "EUR": 46},
        "description": "Himalayan ridge town famous for winter snowfall, heritage rail, and pine valley panoramas.",
        "image_gradient": "from-sky-600/80 via-cyan-800/70 to-slate-950",
        "attractions": [
            {"title": "The Ridge & Christ Church", "category": "winter", "duration": 2.0, "cost_inr": 0, "indoor_alt": "Gaiety Theatre Heritage Tour"},
            {"title": "Kalka–Shimla Toy Train Experience", "category": "adventure", "duration": 3.0, "cost_inr": 600, "indoor_alt": "State Museum Shimla"},
            {"title": "Jakhoo Hill Cableway", "category": "mountains", "duration": 2.0, "cost_inr": 450, "indoor_alt": "Mall Road Café & Craft Walk"},
        ],
    },
    {
        "id": "dest-switzerland-interlaken",
        "name": "Interlaken & Jungfrau",
        "country": "Switzerland",
        "city": "Interlaken",
        "region": "Europe",
        "lat": 46.6863,
        "lon": 7.8632,
        "best_season": "Dec – Mar (Winter) / Jun – Sep",
        "categories": ["mountains", "winter", "adventure", "nature", "family"],
        "budget_tier": "Premium",
        "estimated_daily_cost": {"INR": 18500, "USD": 220, "EUR": 205},
        "description": "Snow-draped alpine peaks nestled between emerald glacial lakes with seamless Swiss rail links.",
        "image_gradient": "from-cyan-500/80 via-blue-800/75 to-slate-950",
        "attractions": [
            {"title": "Harder Kulm Viewpoint", "category": "mountains", "duration": 2.0, "cost_inr": 3500, "indoor_alt": "Touristik Museum Unterseen"},
            {"title": "Lake Brienz Scenic Cruise", "category": "nature", "duration": 2.5, "cost_inr": 4200, "indoor_alt": "Kunsthaus Interlaken"},
            {"title": "Grindelwald Alpine Village", "category": "winter", "duration": 3.5, "cost_inr": 5800, "indoor_alt": "Swiss Chocolate Workshop"},
        ],
    },
    {
        "id": "dest-france-paris",
        "name": "Paris",
        "country": "France",
        "city": "Paris",
        "region": "Europe",
        "lat": 48.8566,
        "lon": 2.3522,
        "best_season": "Apr – Jun / Sep – Nov",
        "categories": ["culture", "heritage", "food", "shopping"],
        "budget_tier": "Mid-Range",
        "estimated_daily_cost": {"INR": 14000, "USD": 168, "EUR": 155},
        "description": "Art museums, Seine river walks, timeless architecture, and TGV rail gateways across Europe.",
        "image_gradient": "from-indigo-500/80 via-slate-700/80 to-slate-950",
        "attractions": [
            {"title": "Louvre Quarter & Tuileries", "category": "culture", "duration": 3.0, "cost_inr": 2000, "indoor_alt": "Musée d'Orsay"},
            {"title": "Montmartre Hillside Walk", "category": "heritage", "duration": 2.5, "cost_inr": 0, "indoor_alt": "Covered Passages of Paris"},
            {"title": "Seine Evening Promenade", "category": "food", "duration": 2.0, "cost_inr": 1800, "indoor_alt": "Latin Quarter Bistro Dinner"},
        ],
    },
    {
        "id": "dest-japan-kyoto",
        "name": "Kyoto & Hakone",
        "country": "Japan",
        "city": "Kyoto",
        "region": "East Asia",
        "lat": 35.0116,
        "lon": 135.7681,
        "best_season": "Mar – May / Oct – Nov",
        "categories": ["culture", "heritage", "food", "nature", "winter"],
        "budget_tier": "Mid-Range",
        "estimated_daily_cost": {"INR": 11500, "USD": 138, "EUR": 127},
        "description": "Tranquil temples, lantern-lit alleys, bullet-train connectivity, and winter hot springs.",
        "image_gradient": "from-rose-500/75 via-indigo-900/80 to-slate-950",
        "attractions": [
            {"title": "Fushimi Inari Morning Trail", "category": "heritage", "duration": 2.5, "cost_inr": 0, "indoor_alt": "Kyoto Railway Museum"},
            {"title": "Nishiki Food Market", "category": "food", "duration": 2.0, "cost_inr": 1600, "indoor_alt": "Covered Nishiki Arcade"},
            {"title": "Arashiyama Bamboo & River", "category": "nature", "duration": 2.5, "cost_inr": 450, "indoor_alt": "Kyoto National Museum"},
        ],
    },
    {
        "id": "dest-italy-venice",
        "name": "Venice & Dolomites",
        "country": "Italy",
        "city": "Venice",
        "region": "Europe",
        "lat": 45.4408,
        "lon": 12.3155,
        "best_season": "Apr – Jun / Sep – Oct",
        "categories": ["heritage", "culture", "food", "winter", "mountains"],
        "budget_tier": "Mid-Range",
        "estimated_daily_cost": {"INR": 13200, "USD": 158, "EUR": 146},
        "description": "Grand Canal architecture, lagoon islands, and quick rail access to northern Alpine peaks.",
        "image_gradient": "from-teal-600/80 via-blue-900/75 to-slate-950",
        "attractions": [
            {"title": "St. Mark's Square & Basilica", "category": "heritage", "duration": 2.5, "cost_inr": 900, "indoor_alt": "Doge's Palace Interior"},
            {"title": "Rialto Bridge & Cicchetti Walk", "category": "food", "duration": 2.0, "cost_inr": 1500, "indoor_alt": "Mercato di Rialto Covered Hall"},
            {"title": "Murano Glass Island Hop", "category": "culture", "duration": 3.0, "cost_inr": 1100, "indoor_alt": "Murano Glass Museum"},
        ],
    },
    {
        "id": "dest-uae-dubai",
        "name": "Dubai",
        "country": "United Arab Emirates",
        "city": "Dubai",
        "region": "Middle East",
        "lat": 25.2048,
        "lon": 55.2708,
        "best_season": "Nov – Mar",
        "categories": ["shopping", "family", "adventure", "food", "beaches"],
        "budget_tier": "Mid-Range",
        "estimated_daily_cost": {"INR": 12500, "USD": 150, "EUR": 138},
        "description": "Global aviation hub combining futuristic skylines, desert dunes, and warm winter beaches.",
        "image_gradient": "from-amber-500/75 via-blue-900/75 to-slate-950",
        "attractions": [
            {"title": "Al Fahidi Historic District", "category": "heritage", "duration": 2.0, "cost_inr": 400, "indoor_alt": "Dubai Frame Sky Deck"},
            {"title": "Downtown Skyline & Fountain", "category": "shopping", "duration": 2.5, "cost_inr": 0, "indoor_alt": "Dubai Aquarium Walk"},
            {"title": "Evening Desert Safari", "category": "adventure", "duration": 4.0, "cost_inr": 4200, "indoor_alt": "Museum of the Future"},
        ],
    },
    {
        "id": "dest-singapore",
        "name": "Singapore",
        "country": "Singapore",
        "city": "Singapore",
        "region": "Southeast Asia",
        "lat": 1.3521,
        "lon": 103.8198,
        "best_season": "Year-round",
        "categories": ["family", "food", "nature", "shopping", "culture"],
        "budget_tier": "Mid-Range",
        "estimated_daily_cost": {"INR": 11000, "USD": 132, "EUR": 122},
        "description": "Ultra-connected garden city with seamless transit, hawker culture, and indoor domes.",
        "image_gradient": "from-emerald-500/80 via-teal-800/75 to-slate-950",
        "attractions": [
            {"title": "Gardens by the Bay Domes", "category": "nature", "duration": 3.0, "cost_inr": 2400, "indoor_alt": "Cloud Forest Dome"},
            {"title": "Hawker Centre Food Trail", "category": "food", "duration": 2.0, "cost_inr": 900, "indoor_alt": "Lau Pa Sat Covered Hall"},
            {"title": "Marina Bay Waterfront Walk", "category": "culture", "duration": 1.5, "cost_inr": 0, "indoor_alt": "ArtScience Museum"},
        ],
    },
    {
        "id": "dest-uk-london",
        "name": "London & Edinburgh",
        "country": "United Kingdom",
        "city": "London",
        "region": "Europe",
        "lat": 51.5072,
        "lon": -0.1276,
        "best_season": "May – Sep / Dec (Winter)",
        "categories": ["heritage", "culture", "shopping", "family", "winter"],
        "budget_tier": "Premium",
        "estimated_daily_cost": {"INR": 15500, "USD": 186, "EUR": 172},
        "description": "World-class museums, historic rail terminals, and winter city lights with rich transit links.",
        "image_gradient": "from-blue-600/80 via-slate-800/80 to-slate-950",
        "attractions": [
            {"title": "South Bank & Thames Bridges", "category": "culture", "duration": 2.5, "cost_inr": 0, "indoor_alt": "Tate Modern Galleries"},
            {"title": "British Museum Highlights", "category": "heritage", "duration": 3.0, "cost_inr": 0, "indoor_alt": "British Museum (Indoor)"},
            {"title": "Covent Garden & West End", "category": "shopping", "duration": 2.5, "cost_inr": 1500, "indoor_alt": "Covent Garden Market Hall"},
        ],
    },
    {
        "id": "dest-thailand-krabi",
        "name": "Bangkok & Krabi",
        "country": "Thailand",
        "city": "Krabi",
        "region": "Southeast Asia",
        "lat": 8.0863,
        "lon": 98.9063,
        "best_season": "Nov – Apr",
        "categories": ["beaches", "adventure", "food", "budget", "nature"],
        "budget_tier": "Budget",
        "estimated_daily_cost": {"INR": 4800, "USD": 58, "EUR": 53},
        "description": "Limestone cliffs, turquoise waters, vibrant night markets, and affordable multimodal travel.",
        "image_gradient": "from-teal-500/80 via-cyan-800/75 to-slate-950",
        "attractions": [
            {"title": "Railay Beach Boat Hop", "category": "beaches", "duration": 3.5, "cost_inr": 900, "indoor_alt": "Krabi Cooking Class"},
            {"title": "Krabi Night Market Tasting", "category": "food", "duration": 2.0, "cost_inr": 650, "indoor_alt": "Covered Town Café Street"},
            {"title": "Emerald Pool Forest Trail", "category": "nature", "duration": 3.0, "cost_inr": 750, "indoor_alt": "Local Spa & Wellness Session"},
        ],
    },
    {
        "id": "dest-australia-sydney",
        "name": "Sydney & Blue Mountains",
        "country": "Australia",
        "city": "Sydney",
        "region": "Oceania",
        "lat": -33.8688,
        "lon": 151.2093,
        "best_season": "Sep – Nov / Feb – Apr",
        "categories": ["beaches", "nature", "adventure", "family", "culture"],
        "budget_tier": "Premium",
        "estimated_daily_cost": {"INR": 14800, "USD": 178, "EUR": 164},
        "description": "Harbour icons, coastal walks, ferry transfers, and dramatic eucalyptus escarpments.",
        "image_gradient": "from-sky-500/80 via-indigo-800/75 to-slate-950",
        "attractions": [
            {"title": "Circular Quay & Opera Precinct", "category": "culture", "duration": 2.5, "cost_inr": 0, "indoor_alt": "Art Gallery of NSW"},
            {"title": "Bondi to Coogee Coastal Walk", "category": "beaches", "duration": 3.0, "cost_inr": 0, "indoor_alt": "SEA LIFE Sydney Aquarium"},
            {"title": "Blue Mountains Rail Daytrip", "category": "nature", "duration": 4.5, "cost_inr": 2600, "indoor_alt": "Scenic World Indoor Station"},
        ],
    },
]


def list_destinations(category: Optional[str] = None, query: Optional[str] = None) -> list[dict[str, Any]]:
    items = CURATED_DESTINATIONS
    if category and category.lower() != "all":
        cat = category.lower()
        items = [d for d in items if cat in [c.lower() for c in d["categories"]] or d["budget_tier"].lower() == cat]
    if query:
        q = query.lower().strip()
        items = [
            d for d in items
            if q in d["name"].lower() or q in d["country"].lower() or q in d["city"].lower() or q in d["description"].lower()
        ]
    return items


def get_destination(dest_id: str) -> Optional[dict[str, Any]]:
    return next((d for d in CURATED_DESTINATIONS if d["id"] == dest_id), None)


def generate_itinerary(req: ItineraryRequest, weather: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    dest_query = req.destination.lower()
    matched = next(
        (d for d in CURATED_DESTINATIONS if dest_query in d["name"].lower() or dest_query in d["city"].lower() or dest_query in d["country"].lower()),
        None,
    )
    weather_caution = bool(weather and weather.get("exposure_level") in {"HIGH", "MODERATE"})
    attractions = matched["attractions"] if matched else [
        {"title": f"{req.destination} Historic Core Walk", "category": "heritage", "duration": 2.5, "cost_inr": 500, "indoor_alt": "Local Heritage Museum"},
        {"title": f"{req.destination} Local Cuisine Tasting", "category": "food", "duration": 2.0, "cost_inr": 800, "indoor_alt": "Covered Food Hall"},
        {"title": f"{req.destination} Scenic Viewpoint", "category": "nature", "duration": 2.0, "cost_inr": 300, "indoor_alt": "City Art Gallery"},
    ]

    # Budget allocation (estimates only)
    transport_pct = 0.28
    stay_pct = 0.34
    food_pct = 0.18
    activity_pct = 0.12
    buffer_pct = 0.08
    budget_breakdown = {
        "transport": round(req.budget * transport_pct, 0),
        "accommodation": round(req.budget * stay_pct, 0),
        "food": round(req.budget * food_pct, 0),
        "activities": round(req.budget * activity_pct, 0),
        "contingency": round(req.budget * buffer_pct, 0),
        "total": round(req.budget, 0),
        "currency": req.currency,
        "note": "Estimated budget split only — not live carrier or hotel pricing.",
    }

    slots = ["Morning", "Afternoon", "Evening"]
    days_plan = []
    for day in range(1, req.days + 1):
        items = []
        for s_idx, slot in enumerate(slots):
            attr = attractions[(day + s_idx - 1) % len(attractions)]
            use_indoor = weather_caution and slot == "Afternoon"
            title = attr["indoor_alt"] if use_indoor else attr["title"]
            travel_note = (
                "Step-free route priority enabled; allow +15 min extra transfer."
                if req.step_free_required
                else "Keep 20 min buffer between transit hops."
            )
            if day == 1 and s_idx == 0:
                title = f"Arrive via {req.preferred_transport.title()} from {req.origin} & check-in buffer"
            elif day == req.days and s_idx == 2:
                title = f"Buffer & return departure prep toward {req.origin}"
            items.append({
                "day": day,
                "slot": slot,
                "title": title,
                "category": attr["category"],
                "duration_hours": attr["duration"],
                "estimated_cost": round((req.budget * activity_pct) / max(1, req.days * 3), 0),
                "indoor_alternative": attr["indoor_alt"],
                "travel_note": travel_note,
                "weather_adjusted": use_indoor,
                "data_mode": DataMode.ESTIMATED.value,
            })
        days_plan.append({"day": day, "activities": items})

    return {
        "id": f"itin-{uuid.uuid4().hex[:8]}",
        "title": f"{req.days}-Day {req.destination} {req.travel_purpose.replace('_', ' ').title()} Plan",
        "origin": req.origin,
        "destination": req.destination,
        "destination_id": matched["id"] if matched else None,
        "start_date": req.start_date,
        "days": req.days,
        "passengers": req.passengers,
        "preferred_transport": req.preferred_transport,
        "travel_purpose": req.travel_purpose,
        "interests": req.interests,
        "language": req.language,
        "step_free_required": req.step_free_required,
        "currency": req.currency,
        "budget_breakdown": budget_breakdown,
        "recommended_buffers": [
            "Minimum 45 min arrival-to-check-in buffer on Day 1.",
            "90 min pre-departure margin on final day if winter weather exposure is moderate/high.",
            "Keep one refundable indoor backup per day for fog, rain, or snow.",
        ],
        "backup_strategies": [
            f"Primary: {req.preferred_transport.title()} corridor {req.origin} ↔ {req.destination}.",
            "Backup: Cross-mode road/coach option from regional hub if rail/air delays exceed 45 min.",
            "Offline: Save hotel address and station helpdesk card in YatraIQ Offline Shield.",
        ],
        "weather_note": (
            f"Weather-aware adjustment applied ({weather.get('condition')}, exposure {weather.get('exposure_level')})."
            if weather
            else "Starter weather-independent template; refresh live forecast closer to departure."
        ),
        "days_plan": days_plan,
        "data_mode": DataMode.ESTIMATED.value,
        "disclaimer": "AI/starter-generated itinerary suggestions — verify live schedules, opening hours, and fares before booking.",
    }
