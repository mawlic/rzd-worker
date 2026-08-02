import base64
import json
import sys
from pathlib import Path

import pytest

# Ensure the package root is on sys.path so ``import rzd_worker`` works
# regardless of where pytest was invoked from.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from remote_worker import (
    normalize_train,
    pick_location,
    search,
    RzdRemoteError,
    run_payload,
)


def test_pick_location_prefers_exact_city_with_express_code():
    suggestions = {
        "city": [
            {"name": "Москва", "expressCode": "2000000", "region": "Российская Федерация"},
            {"name": "Москва", "region": "Кировская область"},
        ],
        "train": [
            {"name": "Москва Казанская", "expressCode": "2000003"},
        ],
    }

    result = pick_location(suggestions, "москва")

    assert result == {"name": "Москва", "code": "2000000", "region": "Российская Федерация"}


def test_normalize_train_aggregates_car_groups_and_prices():
    train = {
        "DisplayTrainNumber": "022А",
        "TrainName": "Ночной экспресс",
        "OriginName": "Москва Октябрьская",
        "DestinationName": "Санкт-Петербург-Главный",
        "LocalDepartureDateTime": "2099-08-15T00:25:00",
        "LocalArrivalDateTime": "2099-08-15T08:53:00",
        "TripDuration": 508,
        "HasElectronicRegistration": True,
        "CarGroups": [
            {
                "CarType": "Compartment",
                "CarTypeName": "КУПЕ",
                "MinPrice": 7376.8,
                "MaxPrice": 8484.1,
                "TotalPlaceQuantity": 7,
            },
            {
                "CarType": "Compartment",
                "CarTypeName": "КУПЕ",
                "MinPrice": 7000.0,
                "MaxPrice": 9000.0,
                "TotalPlaceQuantity": 3,
            },
        ],
    }

    result = normalize_train(train)

    assert result["number"] == "022А"
    assert result["duration_minutes"] == 508
    assert result["cars"] == [
        {
            "type": "Compartment",
            "name": "КУПЕ",
            "min_price_rub": 7000.0,
            "max_price_rub": 9000.0,
            "places": 10,
        }
    ]


def test_search_resolves_locations_and_limits_normalized_trains():
    calls = []

    def fake_get_json(url):
        calls.append(url)
        if "/suggests?" in url:
            if "%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0" in url:
                return {"city": [{"name": "Москва", "expressCode": "2000000", "region": "RU"}]}
            return {
                "city": [
                    {
                        "name": "Санкт-Петербург",
                        "expressCode": "2004000",
                        "region": "RU",
                    }
                ]
            }
        return {
            "Trains": [
                {"DisplayTrainNumber": "001", "TripDuration": 240},
                {"DisplayTrainNumber": "002", "TripDuration": 300},
            ]
        }

    result = search(
        {
            "origin": "Москва",
            "destination": "Санкт-Петербург",
            "departure_date": "2099-08-15",
            "adults": 1,
            "children": 0,
            "max_results": 1,
        },
        get_json=fake_get_json,
    )

    assert result["origin"]["code"] == "2000000"
    assert result["destination"]["code"] == "2004000"
    assert result["total"] == 2
    assert [train["number"] for train in result["trains"]] == ["001"]
    assert any("origin=2000000" in url and "destination=2004000" in url for url in calls)


def test_run_payload_decodes_input_and_returns_compact_json():
    payload = {"origin": "Москва", "max_results": 3}
    encoded = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()

    output = run_payload(
        encoded,
        search_func=lambda value: {"received": value, "ok": True},
    )

    assert json.loads(output) == {"received": payload, "ok": True}
    assert "\n" not in output
