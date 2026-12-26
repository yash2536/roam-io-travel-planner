
import os
import json
import io
import logging
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

from .database import Base, engine, get_db
from .models import SavedTrip
from .schemas import TripRequest, SaveTripRequest
from .planner import generate_plan


Base.metadata.create_all(bind=engine)

app = FastAPI(title="Roam.io Travel Planner API", version="1.1.0")

origins = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5173"
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.get("/")
def home():
    return {"message": "Roam.io API is running"}


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/plan")
def create_plan(request: TripRequest):
    try:
        place_data = destination_places(request.destination)
        verified_places = place_data.get("places", [])
    except Exception:
        verified_places = []

    return generate_plan(request, verified_places)


@app.post("/api/trips")
def save_trip(payload: SaveTripRequest, db: Session = Depends(get_db)):
    trip = payload.trip

    item = SavedTrip(
        title=trip.get("title", "My trip"),
        destination=trip.get("destination", "Unknown"),
        start_location=trip.get("start_location", ""),
        trip_json=json.dumps(trip)
    )

    db.add(item)
    db.commit()
    db.refresh(item)

    return {"id": item.id, "message": "Trip saved"}


@app.get("/api/trips")
def list_trips(db: Session = Depends(get_db)):
    rows = db.query(SavedTrip).order_by(SavedTrip.id.desc()).all()

    return [
        {
            "id": r.id,
            "title": r.title,
            "destination": r.destination,
            "created_at": str(r.created_at)
        }
        for r in rows
    ]


@app.get("/api/trips/{trip_id}")
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    row = db.query(SavedTrip).filter(
        SavedTrip.id == trip_id
    ).first()

    if not row:
        raise HTTPException(404, "Trip not found")

    return json.loads(row.trip_json)


@app.delete("/api/trips/{trip_id}")
def delete_trip(trip_id: int, db: Session = Depends(get_db)):
    row = db.query(SavedTrip).filter(
        SavedTrip.id == trip_id
    ).first()

    if not row:
        raise HTTPException(404, "Trip not found")

    db.delete(row)
    db.commit()

    return {"message": "Trip deleted"}


@app.get("/api/weather")
def weather(city: str):
    import requests

    try:
        geo_response = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={
                "name": city,
                "count": 1,
                "language": "en",
                "format": "json"
            },
            timeout=12
        )

        geo_response.raise_for_status()
        geo = geo_response.json()

        if not geo.get("results"):
            raise HTTPException(404, "Location not found")

        place = geo["results"][0]

        response = requests.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,precipitation_sum,wind_speed_10m_max",
                "timezone": "auto",
                "forecast_days": 7
            },
            timeout=12
        )

        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        daily = data.get("daily", {})

        alerts = []
        alternatives = []

        code = int(current.get("weather_code", 0) or 0)

        rain_chance = max(
            (int(v or 0) for v in daily.get(
                "precipitation_probability_max", []
            )[:2]),
            default=0
        )

        max_temp = max(
            (float(v or 0) for v in daily.get(
                "temperature_2m_max", []
            )[:2]),
            default=0
        )

        wind = float(current.get("wind_speed_10m", 0) or 0)
        rain_now = float(current.get("precipitation", 0) or 0)

        if code >= 95:
            alerts.append(
                "Thunderstorm conditions are being reported. "
                "Avoid exposed outdoor activities and check local advisories."
            )

            alternatives = [
                "Museums and indoor attractions",
                "Covered markets and local food experiences",
                "Indoor cultural activities"
            ]

        elif (
            code in (51, 53, 55, 61, 63, 65, 80, 81, 82)
            or rain_chance >= 60
            or rain_now >= 2
        ):
            alerts.append(
                f"Rain is possible: the highest forecast precipitation "
                f"probability over the next two days is {rain_chance}%."
            )

            alternatives = [
                "Museums and galleries",
                "Indoor heritage attractions",
                "Covered food experiences",
                "Indoor shopping and activities"
            ]

        if wind >= 40:
            alerts.append(
                f"Strong winds are forecast/currently reported "
                f"({round(wind)} km/h). Take care with boating, "
                "water sports and exposed viewpoints."
            )

            alternatives += [
                "Indoor attractions",
                "Low-exposure city sightseeing"
            ]

        if max_temp >= 38:
            alerts.append(
                f"High temperatures are forecast (up to "
                f"{round(max_temp)}°C in the next two days). "
                "Avoid strenuous outdoor activities in midday heat."
            )

            alternatives += [
                "Museums and air-conditioned attractions",
                "Indoor dining and cultural activities",
                "Outdoor sightseeing early morning or evening"
            ]

        if not alerts:
            alerts.append(
                "No major weather-related activity warning detected "
                "in the available forecast. Check local conditions "
                "again before each outing."
            )

        return {
            "location": place.get("name"),
            "country": place.get("country"),
            "current": current,
            "daily": daily,
            "alerts": alerts,
            "alternative_activities": list(dict.fromkeys(alternatives)),
            "source": "Open-Meteo",
            "updated_at": current.get("time")
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Weather service failed")
        raise HTTPException(
            502,
            "Weather service is temporarily unavailable"
        )


@app.get("/api/places")
def destination_places(city: str):
    """Return named OpenStreetMap attractions near a geocoded destination."""

    import requests

    headers = {
        "User-Agent": "Roam.io-StudentTravelPlanner/1.1 (educational project)"
    }

    try:
        geo_response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "format": "jsonv2",
                "limit": 1,
                "q": city
            },
            headers=headers,
            timeout=15
        )

        geo_response.raise_for_status()
        matches = geo_response.json()

        if not matches:
            raise HTTPException(
                404,
                "Destination could not be found. Try adding its state or country."
            )

        lat = float(matches[0]["lat"])
        lon = float(matches[0]["lon"])

        query = (
            f'[out:json][timeout:15];('
            f'nwr(around:8000,{lat},{lon})["name"]["tourism"~"attraction|museum|viewpoint|zoo|theme_park|gallery|aquarium"];'
            f'nwr(around:8000,{lat},{lon})["name"]["historic"];'
            f'nwr(around:8000,{lat},{lon})["name"]["natural"~"beach|waterfall|cave|peak"];'
            f'nwr(around:8000,{lat},{lon})["name"]["leisure"~"park|garden"];'
            f'nwr(around:8000,{lat},{lon})["name"]["amenity"="place_of_worship"];'
            f');out center tags 45;'
        )

        overpass_urls = [
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"
        ]

        overpass = None

        for url in overpass_urls:
            try:
                candidate = requests.post(
                    url,
                    data={"data": query},
                    headers=headers,
                    timeout=30
                )

                candidate.raise_for_status()
                overpass = candidate
                break

            except requests.RequestException:
                logging.exception("Overpass server failed: %s", url)

        # Graceful fallback if all Overpass servers fail
        if overpass is None:
            return {
                "destination": matches[0].get("display_name", city),
                "places": [],
                "source": "OpenStreetMap",
                "message": "Live attraction search is temporarily unavailable."
            }

        elements = overpass.json().get("elements", [])

        results = []
        seen = set()

        for item in elements:
            tags = item.get("tags", {})
            name = tags.get("name")

            if not name or name.casefold() in seen:
                continue

            seen.add(name.casefold())

            center = item.get("center", {})

            plat = item.get("lat", center.get("lat"))
            plon = item.get("lon", center.get("lon"))

            if plat is None or plon is None:
                continue

            category = (
                tags.get("tourism")
                or tags.get("historic")
                or tags.get("natural")
                or tags.get("leisure")
                or tags.get("amenity")
                or "attraction"
            ).replace("_", " ").title()

            results.append({
                "name": name,
                "category": category,
                "description": tags.get("description")
                or f"{category} near {matches[0].get('name', city)}.",
                "latitude": float(plat),
                "longitude": float(plon),
                "osm_url": (
                    f"https://www.openstreetmap.org/"
                    f"{item.get('type')}/{item.get('id')}"
                ),
                "source": "OpenStreetMap"
            })

            if len(results) >= 24:
                break

        return {
            "destination": matches[0].get("display_name", city),
            "places": results,
            "source": "OpenStreetMap contributors",
            "message": (
                None if results else
                "No named attractions were found nearby. "
                "Try a more specific destination."
            )
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Real-place search failed")

        raise HTTPException(
            502,
            "Real-place search is temporarily unavailable. Please try again shortly."
        )


@app.post("/api/pdf")
def export_pdf(payload: SaveTripRequest):
    trip = payload.trip

    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=38,
        leftMargin=38,
        topMargin=38,
        bottomMargin=38
    )

    styles = getSampleStyleSheet()

    story = [
        Paragraph(trip.get("title", "Travel Itinerary"), styles["Title"]),
        Paragraph(trip.get("summary", ""), styles["BodyText"]),
        Spacer(1, 12)
    ]

    b = trip.get("budget", {})

    story.append(
        Paragraph("Estimated Budget (not live prices)", styles["Heading2"])
    )

    rows = [["Category", "Estimated cost"]]

    for k in [
        "transport",
        "accommodation",
        "food",
        "activities",
        "shopping",
        "miscellaneous",
        "total",
        "remaining"
    ]:
        rows.append([
            k.title(),
            f'{b.get("currency", "INR")} {b.get(k, 0)}'
        ])

    table = Table(rows, colWidths=[250, 220])

    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dff3ed")),
            ("GRID", (0, 0), (-1, -1), .5, colors.grey),
            ("PADDING", (0, 0), (-1, -1), 7)
        ])
    )

    story += [
        table,
        Spacer(1, 14),
        Paragraph("Daily itinerary", styles["Heading2"])
    ]

    for day in trip.get("days", []):
        story.append(
            Paragraph(
                f'Day {day.get("day")} — {day.get("date", "")}',
                styles["Heading3"]
            )
        )

        for slot in ["morning", "afternoon", "evening"]:
            for activity in day.get(slot, []):
                story.append(
                    Paragraph(
                        f'{slot.title()}: {activity.get("place", "")} — '
                        f'{activity.get("activity", "")} '
                        f'({activity.get("duration", "")})',
                        styles["BodyText"]
                    )
                )

        story.append(
            Paragraph(
                f'Food: {day.get("food", "")}',
                styles["BodyText"]
            )
        )

        story.append(
            Paragraph(
                f'Estimated daily cost: {day.get("estimated_cost", 0)}',
                styles["BodyText"]
            )
        )

        story.append(Spacer(1, 8))

    story.append(
        Paragraph(
            "Verify all prices, availability, opening hours and schedules "
            "with providers before travel.",
            styles["Italic"]
        )
    )

    doc.build(buffer)
    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=travel-itinerary.pdf"
        }
    )
