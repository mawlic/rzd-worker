# rzd-worker

Public, host-agnostic read-only RZD train search worker.

This package contains the **worker** — the part that talks to the public
RZD API at `https://ticket.rzd.ru/api/v1` and prints a single JSON document
on stdout. It is invoked by a separate SSH bridge that runs on whatever
Russian egress host you control.

## What it does

Given a base64-urlsafe JSON payload on its command line, the worker:

1. Resolves the origin and destination city/station names to RZD
   `expressCode` values through the RZD suggestion API.
2. Calls the RZD timetable endpoint with the resolved codes and the
   requested departure date.
3. Normalizes each train record into a stable shape:
   `number`, `title`, `departure`, `arrival`, `duration_minutes`,
   `cars` (car type → minimum price and seat count).
4. Returns a compact JSON document with `origin`, `destination`,
   `total`, and `trains`.

The worker cannot book or purchase tickets — it only reads public
timetable and seat-availability data.

## Install

The worker is intended to be deployed on a Russian egress host and called
from a Hermes plugin (or any other orchestrator) over SSH. To install on
the egress host:

```bash
git clone https://github.com/mawlic/rzd-worker.git /opt/rzd-worker
```

Then point your bridge at the absolute path of `remote_worker.py`:

```json
{
  "remote_worker_path": "/opt/rzd-worker/remote_worker.py"
}
```

To run from the command line (handy for debugging):

```bash
python3 remote_worker.py "$(printf '%s' '{"origin":"Москва","destination":"Санкт-Петербург","departure_date":"2099-08-15"}' | base64 -w0)"
```

You will see a single line of JSON on stdout. Exit code is 0 on success,
1 on input validation failure, 2 on RZD API failure.

## API contract

The base64-urlsafe payload must decode to a JSON object with at least:

| Key | Type | Required | Notes |
| --- | --- | --- | --- |
| `origin` | string | yes | City or station name in Russian |
| `destination` | string | yes | City or station name in Russian |
| `departure_date` | string | yes | ISO 8601 `YYYY-MM-DD` |
| `adults` | int | no, default 1 | 1..8 |
| `children` | int | no, default 0 | 0..8 |
| `max_results` | int | no, default 20 | 1..50 |

The output JSON has the shape:

```json
{
  "origin": {"name": "Москва", "code": "2000000", "region": "..."},
  "destination": {"name": "Санкт-Петербург", "code": "2004000", "region": "..."},
  "departure_date": "2099-08-15",
  "total": 1,
  "trains": [
    {
      "number": "022А",
      "title": "022А Москва — Санкт-Петербург",
      "departure": "2099-08-15 00:35",
      "arrival": "2099-08-15 09:23",
      "duration_minutes": 508,
      "cars": {"Купе": {"min_price": 1234.5, "seats": 12}}
    }
  ]
}
```

## Tests

```bash
pytest -q tests/test_remote_worker.py
```

The tests use `urllib`-style fake transport and cover:

- city/station picker (exact match vs. region collision);
- train record normalization (car groups, prices, duration);
- end-to-end `search` with mocked RZD suggestions and timetable responses;
- base64 payload round-trip via `run_payload`.

## How a Hermes plugin uses this

The companion plugin lives in the user's `~/.hermes/plugins/rzd_search/`
directory and contains a `tools.py` that runs this worker over SSH. The
plugin's `tools.py` is **not** part of this repository because it contains
host-specific configuration (the SSH target and credentials). It reads
`~/.hermes/rzd_bridge.json` for those values; see that file for the schema.

If you want to publish your own bridge, copy the `tools.py` pattern from
the companion plugin in your local Hermes install and point it at your
own egress host.

## Status

Verified live in production (2026-08-01) against the public RZD API via
a Russian egress host. See
[`hermes-web-access`](https://github.com/mawlic/hermes-web-access) for the
cross-plugin architecture document.

## Security

The worker is read-only: it only performs GET requests against
`https://ticket.rzd.ru/api/v1`. It does not authenticate and it never
carries, persists, or logs user credentials. The user-agent is
`Mozilla/5.0 (compatible; Hermes-RZD-Search/1.0; read-only)`.