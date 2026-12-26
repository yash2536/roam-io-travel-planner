import os, json, re
from datetime import date, timedelta
from groq import Groq

SYSTEM_PROMPT = """You are an expert travel planner. Return ONLY valid JSON, no markdown.
Create a realistic, budget-conscious trip. All costs are estimates, never claim live availability.
Use this exact structure:
{
 "title":"...", "destination":"...", "summary":"...",
 "best_time":"...", "travel_tips":["..."],
 "budget":{"transport":0,"accommodation":0,"food":0,"activities":0,"shopping":0,"miscellaneous":0,"total":0,"remaining":0,"currency":"INR"},
 "transport_recommendation":"...",
 "accommodation_recommendation":"...",
 "restaurants":[{"name":"Local cuisine suggestion","description":"...","estimated_cost":0}],
 "days":[{"day":1,"date":"...","morning":[{"place":"...","activity":"...","duration":"...","cost":0}],"afternoon":[...],"evening":[...],"food":"...","local_transport":"...","estimated_cost":0}]
}
Costs must be in the user's budget currency (INR unless otherwise stated). Keep total <= budget.
"""

def fallback_plan(req, real_places=None):
    budget = req.budget
    transport = round(budget * .18, 2)
    accommodation = round(budget * .30, 2)
    food = round(budget * .20, 2)
    activities = round(budget * .16, 2)
    shopping = round(budget * .06, 2)
    misc = round(budget * .05, 2)
    total = transport + accommodation + food + activities + shopping + misc
    remaining = round(budget - total, 2)
    start = date.fromisoformat(req.start_date) if req.start_date else date.today()
    days = []
    themes = req.preferences or ["Local sightseeing", "Food and culture"]
    known_places = real_places or []
    for i in range(req.days):
        theme = themes[i % len(themes)]
        daily = round((accommodation + food + activities) / req.days, 2)
        morning_place = known_places[(i * 2) % len(known_places)]["name"] if known_places else f"{req.destination} local attraction"
        afternoon_place = known_places[(i * 2 + 1) % len(known_places)]["name"] if len(known_places) > 1 else "Nearby local market or landmark"
        days.append({
            "day": i+1, "date": (start + timedelta(days=i)).isoformat(),
            "morning":[{"place":morning_place,"activity":f"Visit this listed local attraction and explore its {theme.lower()} experience","duration":"2–3 hours","cost":round(activities/req.days*.35,2)}],
            "afternoon":[{"place":afternoon_place,"activity":"Explore this nearby named place and its surroundings","duration":"2–3 hours","cost":round(activities/req.days*.35,2)}],
            "evening":[{"place":"Explore a nearby local area (confirm the exact venue locally)","activity":"Relax and enjoy the local atmosphere","duration":"1–2 hours","cost":round(activities/req.days*.30,2)}],
            "food":"Try a well-reviewed local restaurant; verify opening hours before visiting.",
            "local_transport":"Use local public transport or walk where practical.",
            "estimated_cost":daily
        })
    return {
        "title":f"{req.days}-day trip to {req.destination}",
        "destination":req.destination,
        "summary":f"A {req.days}-day {req.travel_type.lower()} trip for {req.travellers} traveller(s), focused on {', '.join(themes)}.",
        "best_time":"Check the destination's seasonal weather before booking.",
        "travel_tips":["Confirm opening hours and entry fees before visiting.","Keep digital and physical copies of important documents.","Use registered transport providers.","Keep an emergency buffer and stay hydrated."],
        "budget":{"transport":transport,"accommodation":accommodation,"food":food,"activities":activities,"shopping":shopping,"miscellaneous":misc,"total":total,"remaining":remaining,"currency":"INR"},
        "transport_recommendation":f"Compare {req.transport.lower()} options from {req.start_location}; fares and schedules must be verified with providers.",
        "accommodation_recommendation":f"Look for {req.accommodation.lower()} accommodation near the main sightseeing area. Availability is not verified.",
        "restaurants":[{"name":"Regional cuisine","description":"Choose a popular local restaurant with recent reviews.","estimated_cost":round(food/req.days,2)}],
        "days":days,
        "estimated_only":True
    }

def generate_plan(req, real_places=None):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return fallback_plan(req, real_places)
    try:
        client = Groq(api_key=api_key)
        prompt = f"""Plan this trip. Starting location: {req.start_location}
Destination: {req.destination}; budget: INR {req.budget}; duration: {req.days} days;
travellers: {req.travellers}; type: {req.travel_type}; preferences: {req.preferences};
transport: {req.transport}; accommodation: {req.accommodation};
start date: {req.start_date}; additional requirements: {req.additional_requirements}.
Do not exceed budget. All prices are estimates, not live quotes.
Use only these verified OpenStreetMap place names for named sightseeing stops. Do not invent attraction names. If this list is empty, clearly label any suggestions as generic areas rather than specific attractions.
Verified places near destination: {json.dumps([p.get("name") for p in (real_places or [])], ensure_ascii=False)}."""
        result = client.chat.completions.create(
            model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
            messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":prompt}],
            temperature=0.4,
            response_format={"type":"json_object"}
        )
        data = json.loads(result.choices[0].message.content)
        data["estimated_only"] = True
        # Enforce budget safety if model totals overshoot.
        budget = data.get("budget", {})
        total = sum(float(budget.get(k, 0) or 0) for k in ["transport","accommodation","food","activities","shopping","miscellaneous"])
        if total > req.budget and total > 0:
            factor = req.budget / total
            for k in ["transport","accommodation","food","activities","shopping","miscellaneous"]:
                budget[k] = round(float(budget.get(k, 0) or 0) * factor, 2)
            total = req.budget
        budget["total"] = round(total, 2)
        budget["remaining"] = round(req.budget-total, 2)
        budget.setdefault("currency", "INR")
        data["budget"] = budget
        return data
    except Exception:
        return fallback_plan(req, real_places)
