"""Optional Faker-backed field enrichment.

The Rust generator owns relational integrity/constraints. Faker adds realistic
locale-aware values (names, emails, addresses) after generation without
replacing the schema engine. Missing Faker raises an actionable error.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable


class FakerUnavailable(RuntimeError):
    """Raised when Faker is not installed."""


@dataclass(frozen=True)
class FakerFieldSpec:
    entity: str
    field: str
    provider: str


def parse_spec(value: str) -> FakerFieldSpec:
    """Parse ``Entity.field=provider``."""
    target, sep, provider = value.partition("=")
    entity, dot, field = target.partition(".")
    if not sep or not dot or not entity or not field or not provider:
        raise ValueError(f"expected Entity.field=provider, got {value!r}")
    return FakerFieldSpec(entity=entity, field=field, provider=provider)


@dataclass
class FieldRules:
    """What the schema says about each entity's fields, for Faker to respect.

    The quality report is computed by the Rust core *before* Faker runs, so a
    Faker value must not be able to break what that report checked.
    """

    keys: dict[str, set[str]]
    unique: dict[str, set[str]]
    constrained: dict[str, set[str]]
    fields: dict[str, set[str]]


def schema_rules(path: str) -> FieldRules:
    """Read keys (primary keys, relationship fields), unique fields and
    constrained fields from a YAML/JSON schema file."""
    import json
    from pathlib import Path

    text = Path(path).read_text(encoding="utf-8")
    if path.endswith(".json"):
        raw = json.loads(text)
    else:
        import yaml

        raw = yaml.safe_load(text)
    raw = raw or {}
    keys: dict[str, set[str]] = {}
    unique: dict[str, set[str]] = {}
    constrained: dict[str, set[str]] = {}
    fields: dict[str, set[str]] = {}
    for name, entity in (raw.get("entities") or {}).items():
        entity = entity or {}
        declared = entity.get("fields") or {}
        fields[name] = set(declared)
        if entity.get("primary_key"):
            keys.setdefault(name, set()).add(entity["primary_key"])
        for fname, spec in declared.items():
            if isinstance(spec, dict) and spec.get("unique"):
                unique.setdefault(name, set()).add(fname)
    for rel in raw.get("relationships") or []:
        keys.setdefault(rel.get("from_entity"), set()).add(rel.get("from_field"))
        keys.setdefault(rel.get("to_entity"), set()).add(rel.get("to_field"))
    for con in raw.get("constraints") or []:
        constrained.setdefault(con.get("entity"), set()).add(con.get("field"))
    return FieldRules(keys=keys, unique=unique, constrained=constrained, fields=fields)


def apply_faker_fields(
    world: Any,
    specs: Iterable[FakerFieldSpec],
    *,
    locale: str = "en_US",
    seed: int | None = None,
    rules: FieldRules | None = None,
) -> Any:
    """Fill fields with Faker values after generation.

    With ``rules`` (from :func:`schema_rules`), a key or constrained field is
    refused, since Faker values would break relationships or the constraint,
    and a unique field gets unique values (``Faker.unique``).
    """
    try:
        from faker import Faker
    except ImportError as exc:
        raise FakerUnavailable(
            "Faker is not installed. Install the optional extra with "
            '`pip install "pysynthdata[faker]"`.'
        ) from exc

    fake = Faker(locale)
    if seed is not None:
        fake.seed_instance(seed)
    for spec in specs:
        if spec.entity not in world.data:
            raise KeyError(f"entity {spec.entity!r} not found in generated world")
        target = f"{spec.entity}.{spec.field}"
        if rules is not None:
            if spec.field in rules.keys.get(spec.entity, set()):
                raise ValueError(
                    f"{target} is a primary key or relationship field; Faker values would "
                    "break referential integrity. Fill a non-key field instead."
                )
            if spec.field in rules.constrained.get(spec.entity, set()):
                raise ValueError(
                    f"{target} has a schema constraint (range/pattern/length) that Faker "
                    "values would not respect. Remove the constraint or fill another field."
                )
        unique = rules is not None and spec.field in rules.unique.get(spec.entity, set())
        source = fake.unique if unique else fake
        provider = getattr(source, spec.provider, None)
        if provider is None or not callable(provider):
            raise ValueError(f"Faker has no provider {spec.provider!r}")
        try:
            for row in world.data[spec.entity]:
                row[spec.field] = provider()
        except Exception as exc:
            if type(exc).__name__ == "UniquenessException":
                raise ValueError(
                    f"{target} is unique, and Faker's {spec.provider!r} provider ran out of "
                    f"unique values for {len(world.data[spec.entity])} rows. Use a provider "
                    "with more distinct values, or fewer rows."
                ) from exc
            raise
    return world


__all__ = [
    "FakerFieldSpec",
    "FakerUnavailable",
    "FieldRules",
    "apply_faker_fields",
    "parse_spec",
    "schema_rules",
]
