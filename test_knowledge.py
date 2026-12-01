from knowledge import get_warranty_months


def test_known_product():
    assert get_warranty_months("demo_fan") == 24


def test_unknown_product():
    assert get_warranty_months("unknown") is None