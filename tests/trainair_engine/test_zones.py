from copy import deepcopy

import pytest

from trainair_engine.zones import ZoneBoundaryError, classify_power_fraction


POLICY = {
    "id": "synthetic-display-ranges-v1",
    "gap_policy": "reject",
    "overlap_policy": "reject",
    "ranges": [
        {"zone": 1, "label": "recovery", "low": 0, "high": 0.55},
        {"zone": 2, "label": "endurance", "low": 0.56, "high": 0.75},
        {"zone": 3, "label": "endurance", "low": 0.76, "high": 0.87},
        {"zone": 4, "label": "threshold development", "low": 0.88, "high": 1.05},
        {"zone": 5, "label": "VO2 max", "low": 1.06, "high": 1.20},
        {"zone": 6, "label": "anaerobic capacity", "low": 1.21},
    ],
}


def test_coggan_zone_labels_are_correct():
    assert classify_power_fraction(1.10, POLICY)["label"] == "VO2 max"
    assert classify_power_fraction(1.25, POLICY)["label"] == "anaerobic capacity"


def test_zone_five_is_not_anaerobic_threshold():
    zone = classify_power_fraction(1.10, POLICY)
    assert zone["zone"] == 5
    assert zone["label"] != "anaerobic threshold"


def test_display_gap_is_rejected_without_interpolation():
    with pytest.raises(ZoneBoundaryError, match="gap"):
        classify_power_fraction(0.555, POLICY)


def test_overlap_is_rejected_by_explicit_policy():
    overlapping = deepcopy(POLICY)
    overlapping["ranges"][2]["high"] = 0.90
    with pytest.raises(ZoneBoundaryError, match="overlap"):
        classify_power_fraction(0.89, overlapping)


def test_sweet_spot_intent_is_not_inferred_from_zone():
    zone = classify_power_fraction(0.90, POLICY)
    assert zone["session_intent"] == "unspecified"
    assert zone["label"] == "threshold development"
