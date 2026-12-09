"""Deterministic, bounded tools used by the AVEN API.

These functions intentionally avoid eval/exec and accept only a small arithmetic
grammar plus explicit unit definitions. They are a first tools-engine milestone.
"""
import ast
import math
import operator

_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
           ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
           ast.Mod: operator.mod, ast.Pow: operator.pow}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def calculate(expression: str) -> float:
    """Evaluate arithmetic with a strict AST allow-list."""
    if not expression or len(expression) > 200:
        raise ValueError("Expression must contain between 1 and 200 characters.")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Enter a valid arithmetic expression.") from exc

    def visit(node, depth=0):
        if depth > 20:
            raise ValueError("Expression is too deeply nested.")
        if isinstance(node, ast.Expression):
            return visit(node.body, depth + 1)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            value = float(node.value)
        elif isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
            left, right = visit(node.left, depth + 1), visit(node.right, depth + 1)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError("Exponent magnitude is limited to 10.")
            value = _BINARY[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            value = _UNARY[type(node.op)](visit(node.operand, depth + 1))
        else:
            raise ValueError("Only numbers and +, -, *, /, //, %, and ** are allowed.")
        if not math.isfinite(value) or abs(value) > 1e100:
            raise ValueError("Result is outside the supported numeric range.")
        return value

    try:
        return visit(tree)
    except ZeroDivisionError as exc:
        raise ValueError("Division by zero is not allowed.") from exc
    except OverflowError as exc:
        raise ValueError("Result is outside the supported numeric range.") from exc


# Non-temperature units map to (dimension, multiplier to base unit).
_UNITS = {
    "m": ("length", 1.0), "meter": ("length", 1.0), "meters": ("length", 1.0),
    "km": ("length", 1000.0), "kilometer": ("length", 1000.0), "kilometers": ("length", 1000.0),
    "cm": ("length", 0.01), "centimeter": ("length", 0.01), "centimeters": ("length", 0.01),
    "mm": ("length", 0.001), "millimeter": ("length", 0.001), "millimeters": ("length", 0.001),
    "mi": ("length", 1609.344), "mile": ("length", 1609.344), "miles": ("length", 1609.344),
    "ft": ("length", 0.3048), "foot": ("length", 0.3048), "feet": ("length", 0.3048),
    "in": ("length", 0.0254), "inch": ("length", 0.0254), "inches": ("length", 0.0254),
    "kg": ("mass", 1.0), "kilogram": ("mass", 1.0), "kilograms": ("mass", 1.0),
    "g": ("mass", 0.001), "gram": ("mass", 0.001), "grams": ("mass", 0.001),
    "mg": ("mass", 0.000001), "milligram": ("mass", 0.000001), "milligrams": ("mass", 0.000001),
    "lb": ("mass", 0.45359237), "lbs": ("mass", 0.45359237), "pound": ("mass", 0.45359237), "pounds": ("mass", 0.45359237),
    "oz": ("mass", 0.028349523125), "ounce": ("mass", 0.028349523125), "ounces": ("mass", 0.028349523125),
    "l": ("volume", 1.0), "liter": ("volume", 1.0), "liters": ("volume", 1.0), "litre": ("volume", 1.0), "litres": ("volume", 1.0),
    "ml": ("volume", 0.001), "milliliter": ("volume", 0.001), "milliliters": ("volume", 0.001),
    "gal": ("volume", 3.785411784), "gallon": ("volume", 3.785411784), "gallons": ("volume", 3.785411784),
}
_TEMP = {"c": "c", "°c": "c", "celsius": "c", "f": "f", "°f": "f",
         "fahrenheit": "f", "k": "k", "kelvin": "k"}


def convert_units(value: float, from_unit: str, to_unit: str) -> float:
    """Convert supported length, mass, volume, or temperature units."""
    if not math.isfinite(value) or abs(value) > 1e100:
        raise ValueError("Value is outside the supported numeric range.")
    source, target = from_unit.strip().casefold(), to_unit.strip().casefold()
    if source in _TEMP and target in _TEMP:
        s, t = _TEMP[source], _TEMP[target]
        celsius = value if s == "c" else ((value - 32) * 5 / 9 if s == "f" else value - 273.15)
        result = celsius if t == "c" else (celsius * 9 / 5 + 32 if t == "f" else celsius + 273.15)
        if t == "k" and result < 0:
            raise ValueError("Temperature cannot be below absolute zero.")
        return result
    if source not in _UNITS or target not in _UNITS:
        raise ValueError("One or both units are unsupported.")
    sd, sf = _UNITS[source]
    td, tf = _UNITS[target]
    if sd != td:
        raise ValueError("Units must belong to the same measurement category.")
    return value * sf / tf
