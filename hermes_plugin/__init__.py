"""Hermes plugin exposing read-only RZD train search."""

import json

from . import schemas, tools


def register(ctx):
    def handle_rzd_search(params, **kwargs):
        del kwargs
        try:
            data = tools.search_trains(params)
            result = {"success": True, "data": data}
        except (tools.RzdInputError, tools.RzdRemoteExecutionError) as exc:
            result = {"success": False, "error": str(exc)}
        except Exception as exc:
            result = {"success": False, "error": f"RZD search failed: {exc}"}
        return json.dumps(result, ensure_ascii=False)

    ctx.register_tool(
        name="rzd_search",
        toolset="rzd_search",
        schema=schemas.RZD_SEARCH,
        handler=handle_rzd_search,
        description=(
            "Read-only RZD train schedule, availability, and price search directly from the public RZD API."
        ),
    )
