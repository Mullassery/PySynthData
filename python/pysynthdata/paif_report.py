"""``pysynthdata generate --paif``: the generated test data's quality, as PAIF 1.0.

PAIF is the finding format of the Data Pipeline Reliability & Quality family.
PySynthData supplies test data to the other tools (PyAirflowTester, PyDBTGuard,
StatGuardian runs in CI); this report says whether that data actually fits
its schema, so a test that passes on bad fixtures does not look trustworthy.

* Resources: ``synthetic.dataset:<entity>``, ``part_of`` the
  ``synthetic.world:<schema file stem>``.
* Checks: ``nullability`` and ``uniqueness`` for the world (from the Rust
  core's quality report), ``counts`` per entity (rows asked for vs written).
* Findings: ``SYNTH.QUALITY.NULLABILITY`` / ``UNIQUENESS`` / ``CONSTRAINT``
  when values break the schema, ``SYNTH.FIDELITY.LOW`` under
  ``--min-fidelity``, ``SYNTH.COUNT.MISMATCH`` when an entity has a different
  number of rows than requested, and ``SYNTH.PRIVACY.DP_APPLIED`` recording
  the differential-privacy budget spent.
* Counts: rows written per entity (stage ``output``).
"""

from __future__ import annotations

import os
from typing import Any, Dict, Mapping, Sequence

from pysynthdata import _paif

TOOL = "PySynthData"
CATEGORY = "data_quality"


def _version() -> str:
    try:
        from importlib.metadata import version

        return version("pysynthdata")
    except Exception:  # pragma: no cover - uninstalled checkout
        return "0.0.0+unknown"


def world_id(schema_path: str) -> str:
    return "synthetic.world:" + os.path.splitext(os.path.basename(schema_path))[0]


def new_document(command: Sequence[str], schema_path: str) -> _paif.PaifDocument:
    return _paif.PaifDocument(
        TOOL,
        _version(),
        command=command,
        inputs=[schema_path],
        scope=_paif.scope_from(mode="snapshot", key=world_id(schema_path)),
    )


def add_world(
    doc: _paif.PaifDocument,
    *,
    schema_path: str,
    rows_requested: int,
    data: Mapping[str, Sequence[Any]],
    quality: Mapping[str, Any],
    privacy: Mapping[str, Any] | None,
    faker_fields: Sequence[str] = (),
    min_fidelity: float = 1.0,
) -> None:
    world = world_id(schema_path)
    part_of = [{"id": world, "relation": "part_of"}]
    nulls = int(quality.get("null_violations", 0))
    dupes = int(quality.get("uniqueness_violations", 0))
    total = int(quality.get("constraint_violations", 0))
    other = max(total - nulls - dupes, 0)
    fidelity = float(quality.get("fidelity_score", 0.0))
    evidence_base: Dict[str, Any] = {
        "fidelity_score": fidelity,
        "total_checks": quality.get("total_checks"),
        "faker_fields": list(faker_fields),
    }

    doc.check("nullability", world, nulls == 0, f"{nulls} null violation(s)")
    doc.check("uniqueness", world, dupes == 0, f"{dupes} uniqueness violation(s)")
    for rule, count, what in (
        ("SYNTH.QUALITY.NULLABILITY", nulls, "null values in non-nullable fields"),
        ("SYNTH.QUALITY.UNIQUENESS", dupes, "duplicate values in unique fields"),
        ("SYNTH.QUALITY.CONSTRAINT", other, "values outside range/length/pattern constraints"),
    ):
        if count:
            doc.add(
                rule,
                "medium",
                CATEGORY,
                world,
                f"The generated data has {count} {what}; tests using it may pass or fail for "
                "the wrong reason.",
                evidence={**evidence_base, "violations": count},
                recommendation="Fix the schema's constraints or generator settings and regenerate.",
            )
    if fidelity < min_fidelity:
        doc.add(
            "SYNTH.FIDELITY.LOW",
            "medium",
            CATEGORY,
            world,
            f"Fidelity {fidelity:.4f} is under the required {min_fidelity:.4f} "
            f"({total} of {quality.get('total_checks')} checked values break the schema).",
            evidence={**evidence_base, "min_fidelity": min_fidelity},
            recommendation="Regenerate after fixing the violations reported with this finding.",
        )

    for entity, rows in sorted(data.items()):
        rid = f"synthetic.dataset:{entity}"
        written = len(rows)
        doc.count(rid, written, "output")
        doc.check(
            "counts",
            rid,
            written == rows_requested,
            f"{written} row(s) written, {rows_requested} requested",
        )
        if written != rows_requested:
            doc.add(
                "SYNTH.COUNT.MISMATCH",
                "medium",
                CATEGORY,
                rid,
                f"{entity} has {written} row(s); {rows_requested} were requested.",
                evidence={"written": written, "requested": rows_requested},
                recommendation="Check this entity's relationships and cardinalities in the schema.",
                related=part_of,
            )

    if privacy:
        doc.add(
            "SYNTH.PRIVACY.DP_APPLIED",
            "info",
            "privacy",
            world,
            "Differential privacy (Laplace) was applied to numeric fields: "
            f"epsilon spent {privacy.get('epsilon_spent', privacy.get('epsilon'))}.",
            evidence=dict(privacy),
            recommendation=None,
        )


def exit_code(doc: _paif.PaifDocument, fail_on: str) -> int:
    if fail_on == "never" or doc.worst is None:
        return 0
    return int(_paif.SEVERITIES.index(doc.worst) <= _paif.SEVERITIES.index(fail_on))
