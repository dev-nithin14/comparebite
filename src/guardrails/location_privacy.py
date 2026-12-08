"""Location privacy guardrails."""

from __future__ import annotations

import re
from typing import Any


def sanitize_location_input(location: str | None) -> str | None:
    """Normalize manual location text without storing coordinates."""
    if not location:
        return None
    cleaned = re.sub(r"\s+", " ", location).strip()
    return cleaned if cleaned else None


def strip_precise_coordinates(payload: dict[str, Any]) -> dict[str, Any]:
    """Remove precise latitude/longitude fields so they are never persisted."""
    sensitive_keys = {"lat", "lon", "lng", "latitude", "longitude", "coords"}
    return {k: v for k, v in payload.items() if k.lower() not in sensitive_keys}
