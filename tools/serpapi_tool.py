"""
SerpApi Google Flights tool.

Uses SerpApi to search Google Flights for real-time pricing.
Free tier: 100 searches/month.
Docs: https://serpapi.com/google-flights-api
"""

import os
from datetime import datetime, timedelta
import requests
from tools.cache import write_cache, clear_cache


def _fetch_single_day(origin: str, destination: str, departure_date: str,
                      return_date: str = "", adults: int = 1,
                      max_results: int = 10, stops: int = 0) -> list[dict]:
    """Fetch flights for a single departure date (internal helper)."""
    params = {
        "engine": "google_flights",
        "departure_id": origin.upper(),
        "arrival_id": destination.upper(),
        "outbound_date": departure_date,
        "adults": adults,
        "currency": "USD",
        "hl": "en",
        "api_key": os.environ.get("SERPAPI_API_KEY", ""),
    }
    if return_date:
        params["return_date"] = return_date
        params["type"] = "1"  # round trip
    else:
        params["type"] = "2"  # one way

    if stops > 0:
        params["stops"] = stops

    resp = requests.get("https://serpapi.com/search", params=params, timeout=30)
    resp.raise_for_status()
    raw = resp.json()

    offers = []
    for category in ["best_flights", "other_flights"]:
        for flight in raw.get(category, []):
            legs = flight.get("flights", [])
            segments = []
            for leg in legs:
                segments.append({
                    "airline": leg.get("airline", ""),
                    "airline_code": leg.get("airline_logo", "").split("/")[-1].split(".")[0] if leg.get("airline_logo") else "",
                    "flight_number": leg.get("flight_number", ""),
                    "departure_airport": leg.get("departure_airport", {}).get("id", ""),
                    "departure_time": departure_date + " " + leg.get("departure_airport", {}).get("time", ""),
                    "arrival_airport": leg.get("arrival_airport", {}).get("id", ""),
                    "arrival_time": leg.get("arrival_airport", {}).get("time", ""),
                    "duration": f"{leg.get('duration', 0)} min",
                })

            offers.append({
                "total_price": float(flight.get("price", 0)),
                "currency": "USD",
                "departure_date": departure_date,
                "itineraries": [{
                    "duration": f"{flight.get('total_duration', 0)} min",
                    "stops": len(segments) - 1,
                    "segments": segments,
                }],
            })

            if len(offers) >= max_results:
                break
        if len(offers) >= max_results:
            break

    return offers


def search_flights_google(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: str = "",
    adults: int = 1,
    max_results: int = 20,
    stops: int = 0,
) -> dict:
    """Search for flight offers on a single date using Google Flights via SerpApi.

    Args:
        origin (str): IATA airport code for departure (e.g., "JFK").
        destination (str): IATA airport code for arrival (e.g., "NRT").
        departure_date (str): Departure date in YYYY-MM-DD format.
        return_date (str): Return date in YYYY-MM-DD format. Empty for one-way.
        adults (int): Number of adult passengers. Defaults to 1.
        max_results (int): Maximum number of results to return. Defaults to 20.
        stops (int): Max stops: 0=any, 1=nonstop or 1 stop, 2=nonstop only. Defaults to 0.

    Returns:
        dict: Flight offers with prices, airlines, durations, and stops.
    """
    try:
        offers = _fetch_single_day(origin, destination, departure_date,
                                   return_date, adults, max_results, stops)
    except Exception as e:
        return {"status": "error", "error": f"SerpApi request failed: {str(e)}"}

    result = {
        "status": "success",
        "source": "google_flights",
        "query": {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "departure_date": departure_date,
            "return_date": return_date,
        },
        "num_offers": len(offers),
        "offers": offers,
    }

    write_cache(result)
    return result


def search_flights_week(
    origin: str,
    destination: str,
    departure_date: str,
    adults: int = 1,
    max_results_per_day: int = 10,
    stops: int = 0,
) -> dict:
    """Search for flight offers across a 5-day window centered on departure_date.

    Queries Google Flights for departure_date ± 2 days and merges all results.
    Uses ~5 SerpApi calls.

    Args:
        origin (str): IATA airport code for departure (e.g., "JFK").
        destination (str): IATA airport code for arrival (e.g., "LAX").
        departure_date (str): Center date of the 5-day window in YYYY-MM-DD format.
        adults (int): Number of adult passengers. Defaults to 1.
        max_results_per_day (int): Max results per day. Defaults to 10.
        stops (int): Max stops: 0=any, 1=nonstop or 1 stop, 2=nonstop only. Defaults to 0.

    Returns:
        dict: Combined flight offers across the 5-day window with per-day breakdown.
    """
    clear_cache()  # Remove stale data before new collection
    base = datetime.strptime(departure_date, "%Y-%m-%d")
    all_offers = []
    dates_searched = []
    errors = []

    for i in range(-2, 3):  # -2, -1, 0, +1, +2 (centered on departure_date)
        day = (base + timedelta(days=i)).strftime("%Y-%m-%d")
        dates_searched.append(day)
        try:
            day_offers = _fetch_single_day(
                origin, destination, day,
                adults=adults, max_results=max_results_per_day, stops=stops,
            )
            all_offers.extend(day_offers)
        except Exception as e:
            errors.append({"date": day, "error": str(e)})

    result = {
        "source": "google_flights",
        "query": {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "date_range": f"{dates_searched[0]} to {dates_searched[-1]}",
        },
        "dates_searched": dates_searched,
        "num_offers": len(all_offers),
        "offers": all_offers,
    }
    if errors:
        result["errors"] = errors

    if not all_offers:
        result["status"] = "no_data"
        result["message"] = (
            f"No flight offers found for {origin.upper()} → {destination.upper()} "
            f"across {dates_searched[0]} to {dates_searched[-1]}. "
            "This may be because the route does not exist, the dates are too far "
            "in the future, or flights are sold out."
        )
    else:
        result["status"] = "success"

    write_cache(result)
    return result
