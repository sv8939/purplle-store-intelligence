"""Zone geometry helpers for camera-normalized coordinates."""

from __future__ import annotations


def point_in_polygon(x: float, y: float, polygon: list[list[float]]) -> bool:
    inside = False
    n = len(polygon)
    j = n - 1
    for i in range(n):
        xi, yi = polygon[i]
        xj, yj = polygon[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-9) + xi):
            inside = not inside
        j = i
    return inside


def zone_for_point(
    x_norm: float,
    y_norm: float,
    zone_polygons: dict[str, list[list[float]]],
) -> str | None:
    for zone_id, polygon in zone_polygons.items():
        if zone_id in {"entry_line", "entry_inbound_side"}:
            continue
        if point_in_polygon(x_norm, y_norm, polygon):
            return zone_id
    return None


def crossed_entry_line(
    prev_y: float,
    curr_y: float,
    line: list[list[float]],
    inbound_side: str = "top",
) -> str | None:
    """Return ENTRY if inbound crossing, EXIT if outbound."""
    line_y = line[0][1]
    if prev_y <= line_y < curr_y:
        return "ENTRY" if inbound_side == "top" else "EXIT"
    if prev_y >= line_y > curr_y:
        return "EXIT" if inbound_side == "top" else "ENTRY"
    return None
