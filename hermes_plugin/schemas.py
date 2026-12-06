RZD_SEARCH = {
    "name": "rzd_search",
    "description": (
        "Search current public RZD train schedules, seat availability, and prices between "
        "Russian cities or stations for a specific date. Uses the public read-only RZD API. "
        "Use this instead of generic web search for RZD timetable or ticket-price "
        "questions. It never books or purchases tickets."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "origin": {
                "type": "string",
                "description": "Departure city or station in Russian, e.g. Москва.",
            },
            "destination": {
                "type": "string",
                "description": "Arrival city or station in Russian, e.g. Санкт-Петербург.",
            },
            "departure_date": {
                "type": "string",
                "description": "Departure date in YYYY-MM-DD format.",
            },
            "adults": {
                "type": "integer",
                "minimum": 1,
                "maximum": 8,
                "default": 1,
                "description": "Number of adult passengers.",
            },
            "children": {
                "type": "integer",
                "minimum": 0,
                "maximum": 8,
                "default": 0,
                "description": "Number of child passengers.",
            },
            "max_results": {
                "type": "integer",
                "minimum": 1,
                "maximum": 50,
                "default": 20,
                "description": "Maximum number of trains to return.",
            },
        },
        "required": ["origin", "destination", "departure_date"],
        "additionalProperties": False,
    },
}
