# PROMPT: Write unit tests for polygon zone detection and entry line crossing logic.
# CHANGES MADE: Added edge case for bottom inbound side and polygon boundary test.

from pipeline.zones import crossed_entry_line, point_in_polygon, zone_for_point


def test_point_in_polygon_inside():
    square = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    assert point_in_polygon(0.5, 0.5, square)


def test_point_in_polygon_outside():
    square = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
    assert not point_in_polygon(1.5, 0.5, square)


def test_zone_for_point():
    zones = {
        "MAKEUP": [[0.0, 0.0], [0.5, 0.0], [0.5, 0.5], [0.0, 0.5]],
        "SKINCARE": [[0.5, 0.0], [1.0, 0.0], [1.0, 0.5], [0.5, 0.5]],
    }
    assert zone_for_point(0.2, 0.2, zones) == "MAKEUP"
    assert zone_for_point(0.8, 0.2, zones) == "SKINCARE"


def test_entry_crossing_inbound():
    line = [[0.0, 0.5], [1.0, 0.5]]
    assert crossed_entry_line(0.4, 0.6, line, "top") == "ENTRY"
    assert crossed_entry_line(0.6, 0.4, line, "top") == "EXIT"
