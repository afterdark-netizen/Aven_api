import math
import pytest
from aven_engine.tools import calculate, convert_units


def test_calculate_arithmetic_precedence_and_power():
    assert calculate("2 + 3 * 4") == 14
    assert calculate("(2 + 3) ** 2") == 25


def test_calculate_rejects_code_and_division_by_zero():
    with pytest.raises(ValueError):
        calculate("__import__('os').system('echo unsafe')")
    with pytest.raises(ValueError, match="zero"):
        calculate("10 / 0")


def test_calculate_rejects_oversized_exponent():
    with pytest.raises(ValueError):
        calculate("2 ** 100")


def test_convert_length_and_mass():
    assert math.isclose(convert_units(1, "km", "m"), 1000)
    assert math.isclose(convert_units(1, "kg", "g"), 1000)


def test_convert_temperature():
    assert math.isclose(convert_units(0, "c", "f"), 32)
    assert math.isclose(convert_units(32, "f", "c"), 0, abs_tol=1e-9)


def test_convert_rejects_incompatible_or_unknown_units():
    with pytest.raises(ValueError, match="same measurement"):
        convert_units(1, "km", "kg")
    with pytest.raises(ValueError, match="unsupported"):
        convert_units(1, "parsec", "km")
