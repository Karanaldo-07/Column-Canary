import pytest

from benchmark import bundled, canary, schema_passes, trio


@pytest.mark.parametrize(("name", "expected"), [
    ("clean", ("matched", None, "ready")),
    ("carton-switch", ("suggested", 120, "after approval")),
    ("short-shipment", ("unresolved", None, "blocked")),
])
def test_seeded_benchmark_contract(name, expected):
    inputs = bundled(name)
    assert schema_passes(inputs)
    assert canary(inputs) == expected


def test_malformed_benchmark_control():
    inputs = trio("ten", 12, 120)
    assert not schema_passes(inputs)
    assert canary(inputs) == ("rejected", None, "blocked")
