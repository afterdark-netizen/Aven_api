# AVEN Tools Engine: milestone 1

This milestone adds deterministic calculator and unit-conversion capabilities to the FastAPI backend. These tools do not depend on the language-model checkpoint.

## Calculator

`POST /v1/tools/calculate`

Request:
```json
{"expression":"(25000 * 0.15) + 25000"}
```

Response:
```json
{"tool":"calculator","expression":"(25000 * 0.15) + 25000","result":28750.0}
```

Allowed syntax: numeric literals, parentheses, unary plus/minus, addition, subtraction, multiplication, division, floor division, modulo, and exponentiation. The evaluator uses a Python AST allow-list and never evaluates arbitrary code. Expression length, nesting, exponent size, and numeric magnitude are bounded.

## Unit converter

`POST /v1/tools/convert`

Request:
```json
{"value":1,"from_unit":"km","to_unit":"m"}
```

Response:
```json
{"tool":"unit_converter","value":1.0,"from_unit":"km","to_unit":"m","result":1000.0}
```

Initial supported categories:
- Length: m, km, cm, mm, miles, feet, inches.
- Mass: kg, g, mg, pounds, ounces.
- Volume: liters, milliliters, US gallons.
- Temperature: Celsius, Fahrenheit, Kelvin.

Units must belong to the same category. Unknown or incompatible units return HTTP 400.

## Verification

Run the test suite with:
```bash
pytest -q
```

## Scope and next steps

These are explicit API tool endpoints. They are not yet automatically selected from natural-language chat messages, and they do not add live currency rates or web search. Next work should add an intent/router layer with strict schemas and per-tool permissions, then a live currency-data provider with source timestamps and caching. Never use the experimental v0.1 character model as the authority for arithmetic or current exchange rates.