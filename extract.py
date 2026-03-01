import requests
from datetime import datetime, timedelta

BASE = "https://environment.data.gov.uk/hydrology"

STATION = {
    "station_id": "E64999A",
    "station_name": "HIPPER_PARK ROAD BRIDGE_E_202312",
    "river_name": "HIPPER",
    "latitude": 53.234837,
    "longitude": -1.437039,
}

MEASURES = {
    "dissolved_oxygen": {
        "measure_id": "E64999A-do-i-subdaily-mgL",
        "parameter": "Dissolved Oxygen",
        "unit": "mg/L",
    },
    "conductivity": {
        "measure_id": "E64999A-cond-i-subdaily-uS",
        "parameter": "Conductivity",
        "unit": "uS/cm",
    },
}


def _get_json(url: str, params: dict) -> dict:
    """
    Small helper to fetch JSON from the Hydrology API.
    Adds `_format=json` to avoid HTML responses.
    """
    params = dict(params)
    params["_format"] = "json"

    resp = requests.get(url, params=params, timeout=30)
    try:
        resp.raise_for_status()
    except requests.HTTPError as e:
        raise RuntimeError(f"Request failed: {resp.status_code} | URL: {resp.url}") from e

    try:
        return resp.json()
    except ValueError as e:
        raise RuntimeError(f"Failed to decode JSON | URL: {resp.url}") from e


def _latest_datetime(measure_id: str) -> str:
    """
    Returns the newest reading datetime for a measure using the `latest` filter.
    """
    url = f"{BASE}/id/measures/{measure_id}/readings"
    payload = _get_json(url, {"latest": ""})

    items = payload.get("items", [])
    if not items:
        raise RuntimeError(f"No readings returned for measure: {measure_id}")

    return items[0]["dateTime"]


def fetch_most_recent_n(measure_id: str, n: int = 10) -> list[dict]:
    """
    Fetch the most recent `n` readings for a measure.

    Notes:
    - The API returns readings ordered oldest->newest.
    - `_limit=n` returns the *oldest* n readings, so we:
        1) find the latest reading timestamp
        2) query a recent time window using `mineq-date`
        3) take the last `n` items from that window
    """
    latest_dt_str = _latest_datetime(measure_id)
    latest_date = datetime.fromisoformat(latest_dt_str).date()

    # Start with 30 days; expand if needed
    window_days = 30
    while True:
        start_date = (latest_date - timedelta(days=window_days)).isoformat()
        url = f"{BASE}/id/measures/{measure_id}/readings"

        payload = _get_json(
            url,
            {
                "mineq-date": start_date,
                "_limit": 10000,
            },
        )

        items = payload.get("items", [])
        if len(items) >= n or window_days >= 365:
            # Either we have enough, or we stop expanding after a year
            return items[-n:]

        window_days *= 2  # expand window and try again


def extract(limit: int = 10) -> dict:
    """
    Extracts the most recent readings for:
      - Dissolved Oxygen (mg/L)
      - Conductivity (uS/cm)
    """
    do_items = fetch_most_recent_n(MEASURES["dissolved_oxygen"]["measure_id"], n=limit)
    cond_items = fetch_most_recent_n(MEASURES["conductivity"]["measure_id"], n=limit)

    return {
        "station": STATION,
        "series": [
            {
                "parameter": MEASURES["dissolved_oxygen"]["parameter"],
                "unit": MEASURES["dissolved_oxygen"]["unit"],
                "measure_id": MEASURES["dissolved_oxygen"]["measure_id"],
                "items": do_items,
            },
            {
                "parameter": MEASURES["conductivity"]["parameter"],
                "unit": MEASURES["conductivity"]["unit"],
                "measure_id": MEASURES["conductivity"]["measure_id"],
                "items": cond_items,
            },
        ],
    }