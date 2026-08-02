"""Read-only RZD API worker — host-agnostic.

This worker talks only to the public RZD API at ``https://ticket.rzd.ru/api/v1``.
It does not depend on any specific egress host; the host that runs it is
chosen by the caller (typically a Hermes plugin's SSH bridge that points at
a Russian egress host so that the RZD API does not 403 the request).

The worker is invoked as ``python3 remote_worker.py <base64-urlsafe-payload>``
and prints a single JSON document on stdout. It never makes outbound
network calls other than to ``ticket.rzd.ru`` and it never modifies state
on the RZD side. It cannot book or purchase tickets.
"""

from __future__ import annotations

from typing import Any, Callable
import base64
import json
import sys
import urllib.parse
import urllib.request


_BASE_URL = "https://ticket.rzd.ru/api/v1"
_USER_AGENT = "Mozilla/5.0 (compatible; Hermes-RZD-Search/1.0; read-only)"


class RzdRemoteError(RuntimeError):
    """RZD lookup or response error."""


def _place_count(group: dict[str, Any]) -> int:
    total = group.get("TotalPlaceQuantity")
    if total is not None:
        return int(total)
    return sum(
        int(group.get(name) or 0)
        for name in (
            "PlaceQuantity",
            "LowerPlaceQuantity",
            "UpperPlaceQuantity",
            "LowerSidePlaceQuantity",
            "UpperSidePlaceQuantity",
        )
    )


def normalize_train(train: dict[str, Any]) -> dict[str, Any]:
    """Reduce a large RZD train object to stable, comparison-friendly fields."""
    cars: dict[tuple[str, str], dict[str, Any]] = {}
    for group in train.get("CarGroups") or []:
        key = (str(group.get("CarType", "")), str(group.get("CarTypeName", "")))
        item = cars.setdefault(
            key,
            {
                "type": key[0],
                "name": key[1],
                "min_price_rub": None,
                "max_price_rub": None,
                "places": 0,
            },
        )
        minimum = group.get("MinPrice")
        maximum = group.get("MaxPrice")
        if minimum is not None:
            item["min_price_rub"] = min(
                float(minimum),
                item["min_price_rub"] if item["min_price_rub"] is not None else float(minimum),
            )
        if maximum is not None:
            item["max_price_rub"] = max(
                float(maximum),
                item["max_price_rub"] if item["max_price_rub"] is not None else float(maximum),
            )
        item["places"] += _place_count(group)

    return {
        "number": str(train.get("DisplayTrainNumber") or train.get("TrainNumber") or ""),
        "name": str(train.get("TrainName") or ""),
        "origin_station": str(train.get("OriginName") or train.get("OriginStationName") or ""),
        "destination_station": str(
            train.get("DestinationName") or train.get("DestinationStationName") or ""
        ),
        "departure": train.get("LocalDepartureDateTime") or train.get("DepartureDateTime"),
        "arrival": train.get("LocalArrivalDateTime") or train.get("ArrivalDateTime"),
        "duration_minutes": train.get("TripDuration"),
        "electronic_registration": bool(train.get("HasElectronicRegistration")),
        "cars": list(cars.values()),
    }


def fetch_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(url, headers={"User-Agent": _USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status != 200:
                raise RzdRemoteError(f"RZD returned HTTP {response.status}")
            data = response.read(8_000_001)
    except Exception as exc:
        if isinstance(exc, RzdRemoteError):
            raise
        raise RzdRemoteError(f"RZD request failed: {exc}") from exc
    if len(data) > 8_000_000:
        raise RzdRemoteError("RZD response exceeded 8 MB")
    try:
        parsed = json.loads(data)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RzdRemoteError("RZD returned invalid JSON") from exc
    if not isinstance(parsed, dict):
        raise RzdRemoteError("RZD returned an unexpected response")
    return parsed


def _suggest_url(query: str) -> str:
    params = {
        "GroupResults": "true",
        "RailwaySortPriority": "true",
        "Query": query,
        "Language": "ru",
    }
    return f"{_BASE_URL}/suggests?{urllib.parse.urlencode(params)}"


def search(
    payload: dict[str, Any],
    *,
    get_json: Callable[[str], dict[str, Any]] = fetch_json,
) -> dict[str, Any]:
    origin = pick_location(get_json(_suggest_url(str(payload["origin"]))), str(payload["origin"]))
    destination = pick_location(
        get_json(_suggest_url(str(payload["destination"]))), str(payload["destination"])
    )
    params = {
        "origin": origin["code"],
        "destination": destination["code"],
        "departureDate": f'{payload["departure_date"]}T00:00:00',
        "adultPassengersQuantity": int(payload["adults"]),
        "childrenPassengersQuantity": int(payload["children"]),
        "getTrainsFromSchedule": "true",
        "hasPlacesForLargeFamily": "false",
        "carGrouping": "DontGroup",
        "getByLocalTime": "true",
        "specialPlacesDemand": "StandardPlacesAndForDisabledPersons",
        "carIssuingType": "Passenger",
    }
    pricing_url = (
        f"{_BASE_URL}/railway-service/prices/train-pricing?{urllib.parse.urlencode(params)}"
    )
    pricing = get_json(pricing_url)
    raw_trains = list(pricing.get("Trains") or pricing.get("trains") or [])
    maximum = int(payload["max_results"])
    return {
        "origin": origin,
        "destination": destination,
        "departure_date": str(payload["departure_date"]),
        "passengers": {
            "adults": int(payload["adults"]),
            "children": int(payload["children"]),
        },
        "total": len(raw_trains),
        "returned": min(len(raw_trains), maximum),
        "trains": [normalize_train(item) for item in raw_trains[:maximum]],
        "source": "ticket.rzd.ru",
        "booking_performed": False,
    }


def run_payload(
    encoded_payload: str,
    *,
    search_func: Callable[[dict[str, Any]], dict[str, Any]] = search,
) -> str:
    try:
        payload = json.loads(base64.urlsafe_b64decode(encoded_payload).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RzdRemoteError("Invalid encoded request payload") from exc
    if not isinstance(payload, dict):
        raise RzdRemoteError("Request payload must be an object")
    return json.dumps(search_func(payload), ensure_ascii=False, separators=(",", ":"))


def pick_location(suggestions: dict[str, Any], query: str) -> dict[str, str]:
    """Choose the best city/station suggestion that has an RZD express code."""
    normalized = query.strip().casefold()
    candidates = list(suggestions.get("city") or []) + list(suggestions.get("train") or [])
    usable = [item for item in candidates if item.get("expressCode")]
    exact = [item for item in usable if str(item.get("name", "")).casefold() == normalized]
    selected = (exact or usable)
    if not selected:
        raise RzdRemoteError(f"No RZD station found for: {query}")
    item = selected[0]
    return {
        "name": str(item.get("name", "")),
        "code": str(item["expressCode"]),
        "region": str(item.get("region", "")),
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected one encoded JSON payload")
    print(run_payload(sys.argv[1]))
