from trainair_engine.canonical import canonical_bytes, canonical_hash


def test_canonical_json_is_stable_regardless_of_key_order():
    first = {"b": 2, "a": {"d": 4, "c": 3}}
    second = {"a": {"c": 3, "d": 4}, "b": 2}

    assert canonical_bytes(first) == canonical_bytes(second)
    assert canonical_hash(first) == canonical_hash(second)
    assert canonical_hash(first).startswith("sha256:")


def test_canonical_hash_changes_when_content_changes():
    assert canonical_hash({"value": 1}) != canonical_hash({"value": 2})


def test_canonical_output_is_deterministic_bytes():
    value = {"z": [3, 2, 1], "a": True}
    assert canonical_bytes(value) == canonical_bytes(value)
    assert b"\n" not in canonical_bytes(value)
