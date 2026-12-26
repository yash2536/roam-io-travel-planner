import os
import json
import io
import logging

from datetime import datetime, timezone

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


# --------------------------------------------------
# DATABASE AND APPLICATION SETUP
# --------------------------------------------------

Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Roam.io Travel Planner API",
    version="1.2.0"
)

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


# --------------------------------------------------
# HOME AND HEALTH
# --------------------------------------------------

@app.get("/")
def home():
    return {
        "message": "Roam.io API is running"
    }


@app.get("/api/health")
def health():
    return {
        "status": "ok"
    }


# --------------------------------------------------
# AI TRIP GENERATION
# --------------------------------------------------

@app.post("/api/plan")
def create_plan(request: TripRequest):

    try:
        place_data = destination_places(request.destination)
        verified_places = place_data.get("places", [])

    except Exception:
        logging.exception("Attraction search failed during trip generation")
        verified_places = []

    return generate_plan(request, verified_places)


# --------------------------------------------------
# SAVE TRIPS
# --------------------------------------------------

@app.post("/api/trips")
def save_trip(
    payload: SaveTripRequest,
    db: Session = Depends(get_db)
):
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

    return {
        "id": item.id,
        "message": "Trip saved"
    }


# --------------------------------------------------
# LIST SAVED TRIPS
# --------------------------------------------------

@app.get("/api/trips")
def list_trips(db: Session = Depends(get_db)):

    rows = db.query(SavedTrip).order_by(
        SavedTrip.id.desc()
    ).all()

    return [
        {
            "id": r.id,
            "title": r.title,
            "destination": r.destination,
            "created_at": str(r.created_at)
        }
        for r in rows
    ]


# --------------------------------------------------
# GET SINGLE TRIP
# --------------------------------------------------

@app.get("/api/trips/{trip_id}")
def get_trip(
    trip_id: int,
    db: Session = Depends(get_db)
):
    row = db.query(SavedTrip).filter(
        SavedTrip.id == trip_id
    ).first()

    if not row:
        raise HTTPException(404, "Trip not found")

    return json.loads(row.trip_json)


# --------------------------------------------------
# DELETE SAVED TRIP
# --------------------------------------------------

@app.delete("/api/trips/{trip_id}")
def delete_trip(
    trip_id: int,
    db: Session = Depends(get_db)
):
    row = db.query(SavedTrip).filter(
        SavedTrip.id == trip_id
    ).first()

    if not row:
        raise HTTPException(404, "Trip not found")

    db.delete(row)
    db.commit()

    return {
        "message": "Trip deleted"
    }


# --------------------------------------------------
# WEATHER API - MET NORWAY
# --------------------------------------------------

@app.get("/api/weather")
def weather(city: str):

    import requests

    try:

        # Find destination coordinates
        geo_response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "q": city,
                "format": "jsonv2",
                "limit": 5
            },
            headers={
                "User-Agent": (
                    "Roam.io-TravelPlanner/1.2 "
                    "(https://github.com/yash2536/roam-io-travel-planner)"
                )
            },
            timeout=15
        )

        geo_response.raise_for_status()
        results = geo_response.json()

        if not results:
            raise HTTPException(
                404,
                "Destination not found"
            )

        place = next(
            (
                item for item in results
                if item.get("name", "").casefold()
                == city.strip().casefold()
            ),
            results[0]
        )

        lat = round(float(place["lat"]), 4)
        lon = round(float(place["lon"]), 4)

        # Three-hour weather cache
        cache = getattr(
            app.state,
            "weather_cache",
            {}
        )

        cache_key = f"{lat},{lon}"

        now = datetime.now(
            timezone.utc
        ).timestamp()

        cached = cache.get(cache_key)

        if cached and now - cached["time"] < 10800:
            return cached["data"]

        # Request weather from MET Norway
        response = requests.get(
            "https://api.met.no/weatherapi/locationforecast/2.0/compact",
            params={
                "lat": lat,
                "lon": lon
            },
            headers={
                "User-Agent": (
                    "Roam.io-TravelPlanner/1.2 "
                    "(https://github.com/yash2536/roam-io-travel-planner)"
                )
            },
            timeout=20
        )

        response.raise_for_status()

        raw = response.json()

        timeseries = raw.get(
            "properties", {}
        ).get("timeseries", [])

        if not timeseries:
            raise HTTPException(
                503,
                "Weather forecast is unavailable"
            )

        # Convert MET weather symbols to weather codes
        def weather_code(symbol):

            symbol = (symbol or "").lower()

            if "thunder" in symbol:
                return 95

            if "snow" in symbol:
                return 71

            if "sleet" in symbol:
                return 66

            if "fog" in symbol:
                return 45

            if "heavyrain" in symbol:
                return 65

            if "rain" in symbol:
                return 61

            if "showers" in symbol:
                return 80

            if "partlycloudy" in symbol:
                return 2

            if "cloudy" in symbol:
                return 3

            if "fair" in symbol:
                return 1

            return 0

        def get_symbol(entry):

            data = entry.get("data", {})

            next_data = data.get(
                "next_1_hours", {}
            )

            if not next_data:
                next_data = data.get(
                    "next_6_hours", {}
                )

            return next_data.get(
                "summary", {}
            ).get("symbol_code", "")

        # Current weather
        first = timeseries[0]

        details = first["data"]["instant"]["details"]

        current = {
            "time": first["time"],

            "temperature_2m": details.get(
                "air_temperature"
            ),

            "relative_humidity_2m": details.get(
                "relative_humidity"
            ),

            "precipitation": first["data"].get(
                "next_1_hours", {}
            ).get(
                "details", {}
            ).get(
                "precipitation_amount", 0
            ),

            "weather_code": weather_code(
                get_symbol(first)
            ),

            "wind_speed_10m": round(
                details.get("wind_speed", 0) * 3.6,
                1
            )
        }

        # Build daily forecast
        daily_groups = {}

        for entry in timeseries:

            day = entry["time"][:10]

            instant = entry["data"]["instant"]["details"]

            group = daily_groups.setdefault(
                day,
                {
                    "temps": [],
                    "codes": [],
                    "rain": [],
                    "wind": []
                }
            )

            temp = instant.get("air_temperature")

            if temp is not None:
                group["temps"].append(temp)

            group["codes"].append(
                weather_code(get_symbol(entry))
            )

            next_data = entry["data"].get(
                "next_6_hours", {}
            )

            rain = next_data.get(
                "details", {}
            ).get(
                "precipitation_amount"
            )

            if rain is not None:
                group["rain"].append(rain)

            wind = instant.get("wind_speed")

            if wind is not None:
                group["wind"].append(wind * 3.6)

        dates = sorted(daily_groups)[:7]

        daily = {
            "time": dates,
            "weather_code": [],
            "temperature_2m_max": [],
            "temperature_2m_min": [],
            "precipitation_sum": [],
            "wind_speed_10m_max": []
        }

        for day in dates:

            group = daily_groups[day]

            daily["weather_code"].append(
                max(
                    set(group["codes"]),
                    key=group["codes"].count
                )
                if group["codes"] else 0
            )

            daily["temperature_2m_max"].append(
                round(max(group["temps"]), 1)
                if group["temps"] else None
            )

            daily["temperature_2m_min"].append(
                round(min(group["temps"]), 1)
                if group["temps"] else None
            )

            daily["precipitation_sum"].append(
                round(sum(group["rain"]), 1)
            )

            daily["wind_speed_10m_max"].append(
                round(max(group["wind"]), 1)
                if group["wind"] else 0
            )

        # Weather alerts
        alerts = []
        alternatives = []

        code = current["weather_code"]

        temperature = current["temperature_2m"] or 0
        wind = current["wind_speed_10m"] or 0
        rain = current["precipitation"] or 0

        if code >= 95:

            alerts.append(
                "Thunderstorm conditions detected."
            )

            alternatives.extend([
                "Museums and indoor attractions",
                "Indoor cultural activities"
            ])

        elif code in (
            51, 53, 55, 61, 63, 65, 80, 81, 82
        ):

            alerts.append(
                "Rain is expected. Consider indoor activities."
            )

            alternatives.extend([
                "Museums and galleries",
                "Indoor heritage attractions",
                "Covered markets"
            ])

        if rain >= 2:

            alerts.append(
                "Significant precipitation is possible."
            )

        if wind >= 40:

            alerts.append(
                "Strong winds detected."
            )

            alternatives.append(
                "Indoor sightseeing"
            )

        if temperature >= 38:

            alerts.append(
                "High temperatures detected."
            )

            alternatives.extend([
                "Air-conditioned attractions",
                "Indoor dining"
            ])

        if not alerts:

            alerts.append(
                "No major weather-related warning detected."
            )

        result = {
            "location": place.get(
                "display_name",
                city
            ),

            "current": current,

            "daily": daily,

            "alerts": alerts,

            "alternative_activities": list(
                dict.fromkeys(alternatives)
            ),

            "source": "MET Norway",

            "updated_at": current["time"]
        }

        # Save forecast in cache
        cache[cache_key] = {
            "time": now,
            "data": result
        }

        app.state.weather_cache = cache

        return result

    except HTTPException:
        raise

    except Exception:

        logging.exception(
            "Weather service failed"
        )

        raise HTTPException(
            502,
            "Weather service is temporarily unavailable."
        )


# --------------------------------------------------
# REAL ATTRACTION SEARCH - OPENSTREETMAP
# --------------------------------------------------


@app.get("/api/places")
def destination_places(city: str):

    import requests

    headers = {
        "User-Agent": (
            "Roam.io-TravelPlanner/1.3 "
            "(educational travel planning project)"
        )
    }

    try:
        # 1. Find destination coordinates
        geo_response = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={
                "format": "jsonv2",
                "limit": 5,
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
                "Destination could not be found. "
                "Try adding its state or country."
            )

        # Prefer an exact destination-name match
        destination = next(
            (
                item for item in matches
                if item.get("name", "").casefold()
                == city.strip().casefold()
            ),
            matches[0]
        )

        lat = float(destination["lat"])
        lon = float(destination["lon"])

        destination_name = destination.get(
            "display_name", city
        )

        # 2. Try OpenStreetMap Overpass
        query = (
            f'[out:json][timeout:25];('

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["tourism"];'

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["historic"];'

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["natural"];'

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["leisure"];'

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["amenity"="place_of_worship"];'

            f'nwr(around:30000,{lat},{lon})'
            f'["name"]["waterway"="waterfall"];'

            f');out center tags 100;'
        )

        overpass_urls = [
            "https://overpass.kumi.systems/api/interpreter",
            "https://overpass-api.de/api/interpreter",
            "https://overpass.private.coffee/api/interpreter"
        ]

        for url in overpass_urls:
            try:
                response = requests.post(
                    url,
                    data={"data": query},
                    headers=headers,
                    timeout=35
                )

                response.raise_for_status()

                elements = response.json().get(
                    "elements", []
                )

                results = []
                seen = set()

                for item in elements:
                    tags = item.get("tags", {})
                    name = tags.get("name")

                    if not name:
                        continue

                    if name.casefold() in seen:
                        continue

                    center = item.get("center", {})

                    plat = item.get(
                        "lat", center.get("lat")
                    )

                    plon = item.get(
                        "lon", center.get("lon")
                    )

                    if plat is None or plon is None:
                        continue

                    seen.add(name.casefold())

                    category = (
                        tags.get("tourism")
                        or tags.get("historic")
                        or tags.get("natural")
                        or tags.get("leisure")
                        or tags.get("amenity")
                        or tags.get("waterway")
                        or "attraction"
                    ).replace("_", " ").title()

                    results.append({
                        "name": name,
                        "category": category,
                        "description": (
                            tags.get("description")
                            or f"{category} near {city}."
                        ),
                        "latitude": float(plat),
                        "longitude": float(plon),
                        "osm_url": (
                            "https://www.openstreetmap.org/"
                            f"{item.get('type')}/{item.get('id')}"
                        ),
                        "source": "OpenStreetMap"
                    })

                    if len(results) >= 24:
                        break

                if results:
                    return {
                        "destination": destination_name,
                        "places": results,
                        "source": "OpenStreetMap contributors",
                        "message": None
                    }

            except requests.RequestException:
                logging.exception(
                    "Overpass server failed: %s", url
                )

        # 3. BACKUP: Search nearby Wikipedia articles
        logging.info(
            "Overpass unavailable or empty. Trying Wikipedia."
        )

        wiki_response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "geosearch",
                "ggscoord": f"{lat}|{lon}",
                "ggsradius": 10000,
                "ggslimit": 50,
                "prop": "coordinates|extracts",
                "exintro": 1,
                "explaintext": 1,
                "exsentences": 2,
                "format": "json"
            },
            headers=headers,
            timeout=20
        )

        wiki_response.raise_for_status()

        pages = wiki_response.json().get(
            "query", {}
        ).get("pages", {})

        wiki_places = []

        for page in pages.values():
            coordinates = page.get("coordinates", [])

            if not coordinates:
                continue

            point = coordinates[0]
            name = page.get("title")

            if not name:
                continue

            wiki_places.append({
                "name": name,
                "category": "Nearby Wikipedia place",
                "description": (
                    page.get("extract")
                    or f"Read more about {name}."
                ),
                "latitude": float(point["lat"]),
                "longitude": float(point["lon"]),
                "osm_url": (
                    "https://en.wikipedia.org/?curid="
                    f"{page.get('pageid')}"
                ),
                "source": "Wikipedia"
            })

            if len(wiki_places) >= 24:
                break

        # 4. Return backup results
        if wiki_places:
            return {
                "destination": destination_name,
                "places": wiki_places,
                "source": "Wikipedia geosearch (backup)",
                "message": (
                    "Nearby places retrieved from Wikipedia "
                    "because OpenStreetMap attraction search "
                    "was unavailable."
                )
            }

        return {
            "destination": destination_name,
            "places": [],
            "source": "OpenStreetMap and Wikipedia",
            "message": (
                "No nearby named places were found. "
                "Try a more specific destination."
            )
        }

    except HTTPException:
        raise

    except Exception:
        logging.exception("Real-place search failed")

        raise HTTPException(
            502,
            "Real-place search is temporarily unavailable. "
            "Please try again shortly."
        )


# --------------------------------------------------
# PDF EXPORT
# --------------------------------------------------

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

        Paragraph(
            trip.get("title", "Travel Itinerary"),
            styles["Title"]
        ),

        Paragraph(
            trip.get("summary", ""),
            styles["BodyText"]
        ),

        Spacer(1, 12)
    ]

    budget = trip.get("budget", {})

    story.append(
        Paragraph(
            "Estimated Budget (not live prices)",
            styles["Heading2"]
        )
    )

    rows = [
        ["Category", "Estimated cost"]
    ]

    for key in [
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
            key.title(),

            f'{budget.get("currency", "INR")} '
            f'{budget.get(key, 0)}'
        ])

    table = Table(
        rows,
        colWidths=[250, 220]
    )

    table.setStyle(
        TableStyle([

            (
                "BACKGROUND",
                (0, 0),
                (-1, 0),
                colors.HexColor("#dff3ed")
            ),

            (
                "GRID",
                (0, 0),
                (-1, -1),
                .5,
                colors.grey
            ),

            (
                "PADDING",
                (0, 0),
                (-1, -1),
                7
            )
        ])
    )

    story += [

        table,

        Spacer(1, 14),

        Paragraph(
            "Daily itinerary",
            styles["Heading2"]
        )
    ]

    for day in trip.get("days", []):

        story.append(
            Paragraph(
                f'Day {day.get("day")} — {day.get("date", "")}',
                styles["Heading3"]
            )
        )

        for slot in [
            "morning",
            "afternoon",
            "evening"
        ]:

            for activity in day.get(slot, []):

                story.append(
                    Paragraph(

                        f'{slot.title()}: '
                        f'{activity.get("place", "")} — '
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
                f'Estimated daily cost: '
                f'{day.get("estimated_cost", 0)}',
                styles["BodyText"]
            )
        )

        story.append(
            Spacer(1, 8)
        )

    story.append(
        Paragraph(
            "Verify all prices, availability, opening hours "
            "and schedules with providers before travel.",
            styles["Italic"]
        )
    )

    doc.build(story)

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                "attachment; filename=travel-itinerary.pdf"
            )
        }
    )
