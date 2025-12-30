"""Schema validator - JSON Schema validation for pipeline artifacts."""

import json
from pathlib import Path
from typing import Any

import jsonschema
from jsonschema import Draft7Validator


class ValidationError(Exception):
    """Raised when validation fails."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__(f"Validation failed with {len(errors)} error(s): {errors[0]}")


class SchemaValidator:
    """Validate JSON data against schemas."""

    SCHEMA_DIR = Path(__file__).parent.parent.parent.parent / "schemas"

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

    def validate_or_raise(self, data: dict[str, Any], schema_name: str) -> None:
        """Validate data and raise ValidationError if invalid.

        Args:
            data: The data to validate
            schema_name: Name of the schema

        Raises:
            ValidationError: If validation fails
        """
        errors = self.validate(data, schema_name)
        if errors:
            raise ValidationError(errors)


# Convenience functions
_validator = SchemaValidator()


def validate_summary(data: dict[str, Any]) -> list[str]:
    """Validate a summary.json structure.

    Args:
        data: Summary data to validate

    Returns:
        List of validation error messages (empty if valid)
    """
    return _validator.validate(data, "summary")


def validate_script_index(data: dict[str, Any]) -> list[str]:
    """Validate a script_index.json structure.

    Args:
        data: Script index data to validate

    Returns:
        List of validation error messages (empty if valid)
    """
    return _validator.validate(data, "script_index")


def validate_scene_record(data: dict[str, Any]) -> list[str]:
    """Validate a scene record from scenes.jsonl.

    Note: Scene records have a simpler structure than full summaries.
    Required fields: scene_id, heading, char_start, char_end, scene_hash, raw_text

    Args:
        data: Scene record to validate

    Returns:
        List of validation error messages (empty if valid)
    """
    errors = []

    required = ["scene_id", "heading", "char_start", "char_end", "scene_hash", "raw_text"]
    for field in required:
        if field not in data:
            errors.append(f"Missing required field: {field}")

    if "scene_id" in data:
        import re

        if not re.match(r"^S[0-9]{4}$", data["scene_id"]):
            errors.append(f"scene_id: Invalid format '{data['scene_id']}', expected S0001-S9999")

    if "char_start" in data and not isinstance(data["char_start"], int):
        errors.append(f"char_start: Expected integer, got {type(data['char_start']).__name__}")

    if "char_end" in data and not isinstance(data["char_end"], int):
        errors.append(f"char_end: Expected integer, got {type(data['char_end']).__name__}")

    if "char_start" in data and "char_end" in data:
        if isinstance(data["char_start"], int) and isinstance(data["char_end"], int):
            if data["char_start"] > data["char_end"]:
                errors.append(f"char_start ({data['char_start']}) > char_end ({data['char_end']})")

    return errors


def is_valid_summary(data: dict[str, Any]) -> bool:
    """Check if data is a valid summary."""
    return len(validate_summary(data)) == 0


def is_valid_script_index(data: dict[str, Any]) -> bool:
    """Check if data is a valid script index."""
    return len(validate_script_index(data)) == 0


def is_valid_scene_record(data: dict[str, Any]) -> bool:
    """Check if data is a valid scene record."""
    return len(validate_scene_record(data)) == 0
