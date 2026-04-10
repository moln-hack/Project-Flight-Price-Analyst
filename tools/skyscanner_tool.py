"""
Sky-Scrapper (Skyscanner) API tool via RapidAPI.

Uses the Sky-Scrapper API on RapidAPI to search Skyscanner flight data.
Free tier: 500 requests/month.
RapidAPI: https://rapidapi.com/apiheya/api/sky-scrapper
"""

import os
import requests


RAPIDAPI_HOST = "sky-scrapper.p.rapidapi.com"


def search_flights_skyscanner(
    origin: str,
    destination: str,
    departure_date: str,
    return_date: str = "",
    adults: int = 1,
    max_results: int = 20,
    cabin_class: str = "economy",
) -> dict:
    """Search for flight offers using Skyscanner via Sky-Scrapper API.

    Args:
        origin (str): IATA airport code for departure (e.g., "JFK").
        destination (str): IATA airport code for arrival (e.g., "NRT").
        departure_date (str): Departure date in YYYY-MM-DD format.
        return_date (str): Return date in YYYY-MM-DD format. Empty for one-way.
        adults (int): Number of adult passengers. Defaults to 1.
        max_results (int): Maximum number of results to return. Defaults to 20.
        cabin_class (str): Cabin class: "economy", "premium_economy", "business", "first".

    Returns:
        dict: Flight offers with prices, airlines, durations, and stops.
    """
    api_key = os.environ.get("RAPIDAPI_KEY", "")
    if not api_key:
        return {"status": "error", "error": "RAPIDAPI_KEY not set"}

    headers = {
        "X-RapidAPI-Key": api_key,
        "X-RapidAPI-Host": RAPIDAPI_HOST,
    }

    params = {
        "originSkyId": origin.upper(),
        "destinationSkyId": destination.upper(),
        "originEntityId": "",
        "destinationEntityId": "",
        "date": departure_date,
        "cabinClass": cabin_class,
        "adults": str(adults),
        "currency": "USD",
        "market": "en-US",
        "countryCode": "US",
    }

    if return_date:
        params["returnDate"] = return_date

    try:
        resp = requests.get(
            f"https://{RAPIDAPI_HOST}/api/v2/flights/searchFlights",
            headers=headers,
            params=params,
            timeout=30,
        )
        resp.raise_for_status()
        raw = resp.json()
    except Exception as e:
        return {"status": "error", "error": f"Sky-Scrapper request failed: {str(e)}"}

    # Parse response
    offers = []
    data = raw.get("data", {})
    itineraries_data = data.get("itineraries", [])

    for itin in itineraries_data[:max_results]:
        price_raw = itin.get("price", {}).get("raw", 0)
        legs = itin.get("legs", [])

        itineraries = []
        for leg in legs:
            segments = []
            for seg in leg.get("segments", []):
                segments.append({
                    "airline": seg.get("operatingCarrier", {}).get("name", ""),
                    "airline_code": seg.get("operatingCarrier", {}).get("alternateId", ""),
                    "flight_number": f"{seg.get('marketingCarrier', {}).get('alternateId', '')}{seg.get('flightNumber', '')}",
                    "departure_airport": seg.get("origin", {}).get("flightPlaceId", ""),
                    "departure_time": seg.get("departure", ""),
                    "arrival_airport": seg.get("destination", {}).get("flightPlaceId", ""),
                    "arrival_time": seg.get("arrival", ""),
                })

            duration_minutes = leg.get("durationInMinutes", 0)
            itineraries.append({
                "duration": f"{duration_minutes // 60}h {duration_minutes % 60}m",
                "stops": leg.get("stopCount", 0),
                "segments": segments,
            })

        offers.append({
            "total_price": float(price_raw),
            "currency": "USD",
            "itineraries": itineraries,
        })

    return {
        "status": "success",
        "source": "skyscanner",
        "query": {
            "origin": origin.upper(),
            "destination": destination.upper(),
            "departure_date": departure_date,
            "return_date": return_date,
        },
        "num_offers": len(offers),
        "offers": offers,
    }
