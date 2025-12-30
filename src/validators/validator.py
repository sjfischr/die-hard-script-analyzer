"""Schema validator - JSON Schema validation for pipeline artifacts."""

import json
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import Draft7Validator, ValidationError


class SchemaValidator:
    """Validate JSON data against schemas."""

    SCHEMA_DIR = Path(__file__).parent.parent.parent / "schemas"

    def __init__(self):
        self._schemas: dict[str, dict] = {}

    def _load_schema(self, schema_name: str) -> dict:
        """Load a schema by name."""
        if schema_name not in self._schemas:
            schema_path = self.SCHEMA_DIR / f"{schema_name}.schema.json"
            if not schema_path.exists():
                raise FileNotFoundError(f"Schema not found: {schema_path}")
            self._schemas[schema_name] = json.loads(schema_path.read_text())
        return self._schemas[schema_name]

    def validate(self, data: dict[str, Any], schema_name: str) -> list[str]:
        """Validate data against a schema.

        Args:
            data: The data to validate
            schema_name: Name of the schema (without .schema.json extension)

        Returns:
            List of validation error messages (empty if valid)
        """
        schema = self._load_schema(schema_name)
        validator = Draft7Validator(schema)
        errors = []
        for error in validator.iter_errors(data):
            path = ".".join(str(p) for p in error.absolute_path)
            msg = f"{path}: {error.message}" if path else error.message
            errors.append(msg)
        return errors

    def is_valid(self, data: dict[str, Any], schema_name: str) -> bool:
        """Check if data is valid against a schema."""
        return len(self.validate(data, schema_name)) == 0


# Convenience functions
_validator = SchemaValidator()


def validate_summary(data: dict[str, Any]) -> list[str]:
    """Validate a summary.json structure."""
    return _validator.validate(data, "summary")


def validate_scene_record(data: dict[str, Any]) -> list[str]:
    """Validate a scene record structure."""
    return _validator.validate(data, "scene_record")


def validate_script_index(data: dict[str, Any]) -> list[str]:
    """Validate a script_index.json structure."""
    return _validator.validate(data, "script_index")
