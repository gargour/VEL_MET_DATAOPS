"""Validate the checked-in JSON Schema contracts are syntactically valid."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator


def validate_contracts() -> int:
    paths = sorted(Path("contracts").glob("*.schema.json"))
    if len(paths) < 5:
        raise RuntimeError(f"Expected five source contracts, found {len(paths)}")
    for path in paths:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)
    return len(paths)


if __name__ == "__main__":
    print(f"Validated {validate_contracts()} JSON Schema contracts")
