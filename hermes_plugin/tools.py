"""Direct read-only RZD train search for a local Hermes profile."""
from __future__ import annotations

import os
import ssl
from functools import partial
from typing import Any, Callable

from . import remote_worker


class RzdInputError(ValueError):
    """The user supplied invalid RZD search parameters."""


class RzdRemoteExecutionError(RuntimeError):
    """The RZD lookup could not complete."""


def _integer(params: dict[str, Any], name: str, default: int) -> int:
    try:
        return int(params.get(name, default))
    except (TypeError, ValueError) as exc:
        raise RzdInputError(f"{name} must be an integer") from exc


def _normalize(params: dict[str, Any]) -> dict[str, Any]:
    from datetime import date

    origin = str(params.get("origin", "")).strip()
    destination = str(params.get("destination", "")).strip()
    departure_date = str(params.get("departure_date", "")).strip()
    adults = _integer(params, "adults", 1)
    children = _integer(params, "children", 0)
    max_results = _integer(params, "max_results", 20)

    if not origin:
        raise RzdInputError("origin is required")
    if not destination:
        raise RzdInputError("destination is required")
    try:
        parsed_date = date.fromisoformat(departure_date)
    except ValueError as exc:
        raise RzdInputError("departure_date must use YYYY-MM-DD") from exc
    if parsed_date < date.today():
        raise RzdInputError("departure_date must not be in the past")
    if not 1 <= adults <= 8:
        raise RzdInputError("adults must be between 1 and 8")
    if not 0 <= children <= 8:
        raise RzdInputError("children must be between 0 and 8")
    if not 1 <= max_results <= 50:
        raise RzdInputError("max_results must be between 1 and 50")

    return {
        "origin": origin,
        "destination": destination,
        "departure_date": departure_date,
        "adults": adults,
        "children": children,
        "max_results": max_results,
    }


def _direct_fetch(payload: dict[str, Any]) -> dict[str, Any]:
    """Use the normal HTTPS client with an optional, worker-scoped CA file."""
    ca_file = os.getenv("RZD_CA_FILE", "").strip()
    context = ssl.create_default_context(cafile=ca_file or None)
    return remote_worker.search(payload, get_json=partial(remote_worker.fetch_json, context=context))


def search_trains(
    params: dict[str, Any], *, fetch: Callable[[dict[str, Any]], dict[str, Any]] = _direct_fetch,
) -> dict[str, Any]:
    """Normalize parameters and run the public read-only API locally."""
    try:
        return fetch(_normalize(params))
    except remote_worker.RzdRemoteError as exc:
        raise RzdRemoteExecutionError(str(exc)) from exc
