import json
import math
import os
import re
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

DATA_SNAPSHOT_DATE = "2026-08-10"

FACILITIES: List[Dict[str, Any]] = [
    {
        "id": "delhi-rjn-1",
        "name": "Rani Jhansi Nagar Urban Primary Health Centre",
        "type": "Urban PHC",
        "address": "Rani Jhansi Nagar, Delhi, Delhi 110032",
        "city": "Delhi",
        "state": "Delhi",
        "lat": 28.6049,
        "lon": 77.2090,
        "phone": "+91 11 2247 9000",
    },
    {
        "id": "delhi-ghz-1",
        "name": "Ghazipur Urban Primary Health Centre",
        "type": "Urban PHC",
        "address": "Ghazipur, Delhi, Delhi 110096",
        "city": "Delhi",
        "state": "Delhi",
        "lat": 28.6829,
        "lon": 77.2630,
        "phone": "+91 11 2209 5000",
    },
    {
        "id": "mumbai-mira-1",
        "name": "Mira Road Urban Primary Health Centre",
        "type": "Urban PHC",
        "address": "Mira Road East, Mumbai, Maharashtra 401107",
        "city": "Mumbai",
        "state": "Maharashtra",
        "lat": 19.2884,
        "lon": 72.8417,
        "phone": "+91 22 2812 1234",
    },
    {
        "id": "mumbai-kurla-1",
        "name": "Kurla Municipal Health Centre",
        "type": "Municipal Health Centre",
        "address": "Kurla West, Mumbai, Maharashtra 400070",
        "city": "Mumbai",
        "state": "Maharashtra",
        "lat": 19.0688,
        "lon": 72.8608,
        "phone": "+91 22 2570 6200",
    },
    {
        "id": "bangalore-jp-1",
        "name": "Jayanagar Urban Primary Health Centre",
        "type": "Urban PHC",
        "address": "Jayanagar, Bengaluru, Karnataka 560041",
        "city": "Bengaluru",
        "state": "Karnataka",
        "lat": 12.9250,
        "lon": 77.5938,
        "phone": "+91 80 2660 7800",
    },
]

CITY_COORDINATES = {
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "mumbai": (19.0760, 72.8777),
    "bombay": (19.0760, 72.8777),
    "bangalore": (12.9716, 77.5946),
    "bengaluru": (12.9716, 77.5946),
    "bangalore urban": (12.9716, 77.5946),
    "kolkata": (22.5726, 88.3639),
    "chennai": (13.0827, 80.2707),
}

RED_SYMPTOMS = [
    "chest pain",
    "shortness of breath",
    "difficulty breathing",
    "breathless",
    "severe bleeding",
    "unconscious",
    "loss of consciousness",
    "confusion",
    "sudden weakness",
    "stroke",
    "paralysis",
    "severe abdominal pain",
    "high fever",
    "vomiting blood",
    "black tarry stools",
    "severe headache",
]

YELLOW_SYMPTOMS = [
    "fever",
    "cough",
    "vomit",
    "vomiting",
    "diarrhea",
    "abdominal pain",
    "headache",
    "dizziness",
    "throat pain",
    "ear pain",
    "weakness",
    "back pain",
    "cold",
    "sore throat",
    "rash",
    "wound",
    "pain",
    "nausea",
    "earache",
    "eye pain",
]

GREEN_SYMPTOMS = [
    "mild",
    "light",
    "tired",
    "itchy",
    "sneeze",
    "runny nose",
    "minor",
    "scratch",
    "small cut",
    "mild fever",
]

NORMALIZATION_RE = re.compile(r"[^a-z0-9 ]+")


def _normalize(text: str) -> str:
    return NORMALIZATION_RE.sub(" ", text.strip().lower())


def _haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radius * c


def _geocode_with_opencage(location: str) -> Optional[Tuple[float, float]]:
    api_key = os.getenv("OPENCAGE_API_KEY")
    if not api_key:
        return None

    query = urllib.parse.urlencode({"q": location, "key": api_key, "limit": 1, "countrycode": "in"})
    url = f"https://api.opencagedata.com/geocode/v1/json?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "Voice-agent/1.0 (health access tool)"})
    with urllib.request.urlopen(request, timeout=10) as response:
        body = response.read()
        result = json.loads(body)
        if not result.get("results"):
            return None
        geometry = result["results"][0].get("geometry")
        if not geometry or "lat" not in geometry or "lng" not in geometry:
            return None
        return geometry["lat"], geometry["lng"]


def _lookup_city(location: str) -> Optional[Tuple[float, float]]:
    text = _normalize(location)
    for city_name, coords in CITY_COORDINATES.items():
        if city_name in text:
            return coords
    return None


def geocode_location(location: str) -> Dict[str, Any]:
    if not location or not location.strip():
        raise ValueError("Location is required for facility lookup.")

    normalized = _normalize(location)
    coords = _geocode_with_opencage(location)
    if coords:
        return {
            "lat": coords[0],
            "lon": coords[1],
            "source": "OpenCage Geocoding API",
        }

    fallback = _lookup_city(normalized)
    if fallback:
        return {
            "lat": fallback[0],
            "lon": fallback[1],
            "source": "local city coordinate lookup",
        }

    raise ValueError(
        "Could not resolve location. Provide a city name or an address near a known Indian health center."
    )


def find_nearest_facilities(location: str, max_results: int = 3) -> Dict[str, Any]:
    geo = geocode_location(location)
    lat, lon = geo["lat"], geo["lon"]
    results = []

    for facility in FACILITIES:
        distance = _haversine_distance(lat, lon, facility["lat"], facility["lon"])
        details = facility.copy()
        details["distance_km"] = round(distance, 1)
        results.append(details)

    results.sort(key=lambda item: item["distance_km"])
    return {
        "location": location,
        "resolved_location": {"lat": lat, "lon": lon},
        "data_source": geo["source"],
        "snapshot_date": DATA_SNAPSHOT_DATE,
        "facilities": results[:max_results],
    }


def classify_symptoms(symptoms: str) -> Dict[str, Any]:
    if not symptoms or not symptoms.strip():
        return {
            "symptoms": symptoms,
            "triage_level": "green",
            "recommendation": "Please describe your symptoms in a few words so I can suggest next steps.",
            "reason": "No symptom description was provided.",
            "source": "local symptom triage rules",
            "snapshot_date": DATA_SNAPSHOT_DATE,
        }

    text = _normalize(symptoms)
    if any(keyword in text for keyword in RED_SYMPTOMS):
        triage_level = "red"
        recommendation = (
            "This sounds like it may need urgent medical attention. Please seek a nearby emergency department or medical helpline right away."
        )
        reason = "Symptoms match red-flag warning signs for immediate care."
    elif any(keyword in text for keyword in YELLOW_SYMPTOMS):
        triage_level = "yellow"
        recommendation = (
            "These symptoms suggest you should see a clinic or primary health center soon, ideally within the next day. If they worsen, seek urgent care."
        )
        reason = "Symptoms are consistent with a moderate condition that benefits from in-person evaluation."
    else:
        triage_level = "green"
        recommendation = (
            "These appear more like mild or low-risk symptoms. You may start with self-care and monitor closely. If new warning signs appear, seek medical attention."
        )
        reason = "No major red-flag or moderate warning signs were detected."

    return {
        "symptoms": symptoms,
        "triage_level": triage_level,
        "recommendation": recommendation,
        "reason": reason,
        "source": "local symptom triage rules",
        "snapshot_date": DATA_SNAPSHOT_DATE,
    }
