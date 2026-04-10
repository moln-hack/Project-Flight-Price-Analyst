"""
Statistical analysis tools for flight price data.

Provides deterministic computation over collected flight offers
to support the EDA phase. All tools read from the file cache
written by the collector agent.
"""

from collections import defaultdict
from tools.cache import read_cache


def get_all_prices() -> dict:
    """Return a flat list of all flight prices from cached data.

    Returns:
        dict: {"status": "success", "prices": [44.0, 99.0, ...]} or error.
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}
    prices = [o["total_price"] for o in offers if o.get("total_price")]
    return {"status": "success", "prices": prices}


def get_prices_by_airline() -> dict:
    """Return per-airline price lists across all dates (for visualization).

    Returns:
        dict: {"status": "success", "airline_prices": {"Delta": [105, 120, ...], ...}}
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}

    airline_prices = defaultdict(list)
    for offer in offers:
        price = offer.get("total_price", 0)
        if not price:
            continue
        for itin in offer.get("itineraries", []):
            for seg in itin.get("segments", []):
                airline = seg.get("airline", "Unknown")
                airline_prices[airline].append(price)
                break
            break

    if not airline_prices:
        return {"status": "error", "error": "No airline data found"}

    return {"status": "success", "airline_prices": dict(airline_prices)}


def compute_price_statistics() -> dict:
    """Compute overall price statistics from collected flight data.

    Reads cached flight offers and returns mean, median, min, max, std, and quartiles.

    Returns:
        dict: Statistics including count, mean, median, min, max, std, q1, q3.
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}

    prices = [o["total_price"] for o in offers if o.get("total_price")]
    if not prices:
        return {"status": "error", "error": "No price data found"}

    prices.sort()
    n = len(prices)
    mean = sum(prices) / n
    median = prices[n // 2] if n % 2 else (prices[n // 2 - 1] + prices[n // 2]) / 2
    variance = sum((p - mean) ** 2 for p in prices) / n
    std = variance ** 0.5
    q1 = prices[n // 4]
    q3 = prices[3 * n // 4]

    return {
        "status": "success",
        "count": n,
        "mean": round(mean, 2),
        "median": round(median, 2),
        "min": round(prices[0], 2),
        "max": round(prices[-1], 2),
        "std": round(std, 2),
        "q1": round(q1, 2),
        "q3": round(q3, 2),
        "currency": "USD",
    }


def compare_airlines() -> dict:
    """Compare average prices across airlines.

    Reads cached flight offers and returns per-airline statistics sorted by average price.

    Returns:
        dict: Per-airline statistics with cheapest and most expensive carriers.
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}

    airline_prices = defaultdict(list)
    for offer in offers:
        price = offer.get("total_price", 0)
        if not price:
            continue
        for itin in offer.get("itineraries", []):
            for seg in itin.get("segments", []):
                airline = seg.get("airline", "Unknown")
                airline_prices[airline].append(price)
                break  # use first segment's airline as the operating carrier
            break  # use first itinerary

    if not airline_prices:
        return {"status": "error", "error": "No airline data found"}

    results = []
    for airline, prices in airline_prices.items():
        prices.sort()
        n = len(prices)
        mean = sum(prices) / n
        results.append({
            "airline": airline,
            "avg_price": round(mean, 2),
            "min_price": round(prices[0], 2),
            "max_price": round(prices[-1], 2),
            "num_offers": n,
        })

    results.sort(key=lambda x: x["avg_price"])

    return {
        "status": "success",
        "airlines": results,
        "cheapest": results[0]["airline"],
        "most_expensive": results[-1]["airline"],
        "currency": "USD",
    }


def analyze_price_by_date() -> dict:
    """Analyze price variations by departure date.

    Reads cached flight offers and returns per-date statistics to identify cheapest travel dates.

    Returns:
        dict: Per-date price statistics with cheapest and most expensive dates.
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}

    date_prices = defaultdict(list)
    for offer in offers:
        price = offer.get("total_price", 0)
        if not price:
            continue
        # Prefer top-level departure_date (set by search_flights_week)
        date = offer.get("departure_date", "")
        if not date:
            for itin in offer.get("itineraries", []):
                for seg in itin.get("segments", []):
                    dep_time = seg.get("departure_time", "")
                    if dep_time:
                        date = dep_time[:10]
                    break
                break
        if date:
            date_prices[date].append(price)

    if not date_prices:
        return {"status": "error", "error": "No date data found"}

    results = []
    for date, prices in sorted(date_prices.items()):
        n = len(prices)
        mean = sum(prices) / n
        results.append({
            "date": date,
            "avg_price": round(mean, 2),
            "min_price": round(min(prices), 2),
            "max_price": round(max(prices), 2),
            "num_offers": n,
        })

    cheapest = min(results, key=lambda x: x["avg_price"])
    most_expensive = max(results, key=lambda x: x["avg_price"])

    return {
        "status": "success",
        "dates": results,
        "cheapest_date": cheapest["date"],
        "cheapest_avg": cheapest["avg_price"],
        "most_expensive_date": most_expensive["date"],
        "most_expensive_avg": most_expensive["avg_price"],
        "savings_potential": round(most_expensive["avg_price"] - cheapest["avg_price"], 2),
        "currency": "USD",
    }


def _clean_time(raw: str) -> str:
    """Fix duplicated date in time strings like '2026-05-09 2026-05-09 22:29'."""
    parts = raw.strip().split(" ")
    if len(parts) == 3 and parts[0] == parts[1]:
        return f"{parts[0]} {parts[2]}"
    return raw


def _format_duration(raw: str) -> str:
    """Convert '159 min' to '2h39m' format."""
    try:
        minutes = int(raw.replace(" min", "").strip())
        if minutes >= 60:
            return f"{minutes // 60}h{minutes % 60:02d}m"
        return f"{minutes}m"
    except (ValueError, AttributeError):
        return raw


def _offer_to_detail(offer: dict) -> dict:
    """Extract human-readable flight details from a raw offer."""
    itin = offer.get("itineraries", [{}])[0]
    seg = itin.get("segments", [{}])[0]
    return {
        "price": offer.get("total_price"),
        "currency": offer.get("currency", "USD"),
        "airline": seg.get("airline", "Unknown"),
        "flight_number": seg.get("flight_number", "N/A"),
        "departure_date": offer.get("departure_date", ""),
        "departure_time": _clean_time(seg.get("departure_time", "")),
        "arrival_time": _clean_time(seg.get("arrival_time", "")),
        "duration": _format_duration(itin.get("duration", "N/A")),
        "stops": itin.get("stops", 0),
    }


def find_best_flights(user_date: str) -> dict:
    """Find the cheapest flight on the user's requested date and the overall cheapest flight.

    Args:
        user_date: The departure date the user originally asked about (YYYY-MM-DD).

    Returns:
        dict with best_on_user_date (cheapest flight on that date) and
        cheapest_overall (cheapest across all dates if cheaper), plus savings info.
    """
    offers = read_cache()
    if not offers:
        return {"status": "error", "error": "No cached flight data found"}

    # Cheapest on user's requested date
    user_date_offers = [o for o in offers if o.get("departure_date") == user_date]
    best_user_date = None
    if user_date_offers:
        best_offer = min(user_date_offers, key=lambda o: o.get("total_price", float("inf")))
        best_user_date = _offer_to_detail(best_offer)

    # Cheapest across all dates
    cheapest_offer = min(offers, key=lambda o: o.get("total_price", float("inf")))
    cheapest_overall = _offer_to_detail(cheapest_offer)

    result = {
        "status": "success",
        "best_on_user_date": best_user_date,
    }

    # Only include cheapest_overall if it's actually cheaper than the user's date
    if best_user_date and cheapest_overall["price"] < best_user_date["price"]:
        saving = round(best_user_date["price"] - cheapest_overall["price"], 2)
        result["cheaper_alternative"] = cheapest_overall
        result["potential_saving"] = saving
        result["saving_note"] = (
            f"Switching from {best_user_date['departure_date']} to "
            f"{cheapest_overall['departure_date']} saves ${saving}"
        )
    else:
        result["cheaper_alternative"] = None
        result["note"] = "Your requested date already has the best price!"

    return result
