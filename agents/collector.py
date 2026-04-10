"""
Collector agent: fetches real-time flight price data from external APIs.

Data sources:
- SerpApi Google Flights (primary)
- TODO: Add second data source

Stores collected data in session state for downstream agents.
"""

from datetime import date

from google.adk.agents import LlmAgent
from tools.serpapi_tool import search_flights_week

TODAY = date.today().isoformat()

COLLECTOR_INSTRUCTION = f"""You are a data collection specialist for flight prices.
Today's date is {TODAY}.

When asked to collect flight data:
1. **Date normalization** — The departure_date passed to the tool MUST be in YYYY-MM-DD format.
   If the date you received lacks a year, assume {TODAY[:4]}. If that date is already past, use {int(TODAY[:4]) + 1}.
   Examples: "5.9" → {TODAY[:4]}-05-09, "May 9" → {TODAY[:4]}-05-09, "6/15" → {TODAY[:4]}-06-15.
2. Call search_flights_week ONCE with the given origin, destination, and the normalized departure date.
   This will automatically search a 5-day window centered on that date (±2 days).
3. After receiving the tool response, check the "status" field:
   - If "success": output a short JSON summary:
     {{"status": "success", "origin": "XXX", "destination": "XXX",
      "date_range": "YYYY-MM-DD to YYYY-MM-DD", "total_offers": N}}
   - If "no_data": output EXACTLY this format so downstream agents can detect it:
     {{"status": "no_data", "message": "<copy the message from the tool response>"}}
   Do NOT repeat the full offers list — the data is already cached for downstream analysis.
   Do NOT call the tool again — one call is sufficient.
"""

collector_agent = LlmAgent(
    name="CollectorAgent",
    model="gemini-2.0-flash",
    instruction=COLLECTOR_INSTRUCTION,
    description="Fetches real-time flight price data from Google Flights across a 5-day window.",
    tools=[search_flights_week],
    output_key="collected_data",
)
