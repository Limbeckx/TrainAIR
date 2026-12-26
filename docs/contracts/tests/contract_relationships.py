"""Executable, test-only contract assertions.

These functions model record relationships for fixture testing. They are not
application authorization, engine logic, or a production integration.
"""


def assert_same_rider(*records):
    assert len({record["rider_id"] for record in records}) == 1


def assert_rider_owned_match(match):
    assert match["rider_id"] == match["confirmer_rider_id"]


def assert_completion_ownership(assessment):
    match = assessment["confirmed_match"]
    assert_same_rider(assessment, match)
    assert assessment["session_id"] == match["session_reference"]["session_id"]
    assert_rider_owned_match(match)
