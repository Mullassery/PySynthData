"""``generate --paif``: the generated data's quality as schema-valid PAIF."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

pytest.importorskip("pysynthdata._core")

from pysynthdata import paif_report
from pysynthdata._paif import PaifDocument
from pysynthdata.cli import main
from pysynthdata.faker_fields import apply_faker_fields, parse_spec, schema_rules

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_FILE = str(ROOT / "examples" / "banking_schema.yaml")
PAIF_SCHEMA = json.loads((Path(__file__).parent / "paif-1.0.schema.json").read_text())


def _validate(doc: dict) -> None:
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(doc, PAIF_SCHEMA)


def test_generate_writes_paif_with_checks_and_counts(tmp_path, capsys):
    out = tmp_path / "synth.paif.json"
    code = main(
        [
            "generate",
            SCHEMA_FILE,
            "--out",
            str(tmp_path / "data"),
            "--rows",
            "25",
            "--format",
            "json",
            "--paif",
            str(out),
        ]
    )
    assert code == 0
    doc = json.loads(out.read_text())
    _validate(doc)
    assert doc["tool"]["name"] == "PySynthData"
    assert doc["scope"]["key"] == "synthetic.world:banking_schema"
    kinds = {(c["kind"], c["resource"]): c["passed"] for c in doc["checks"]}
    assert kinds[("nullability", "synthetic.world:banking_schema")] is True
    assert kinds[("counts", "synthetic.dataset:Customer")] is True
    assert {c["resource"]: c["count"] for c in doc["counts"]}["synthetic.dataset:Account"] == 25
    assert "Generated 25 rows" in capsys.readouterr().out


def test_paif_to_stdout_keeps_stdout_clean(tmp_path, capsys):
    code = main(
        [
            "generate",
            SCHEMA_FILE,
            "--out",
            str(tmp_path / "d"),
            "--rows",
            "5",
            "--format",
            "json",
            "--paif",
            "-",
            "--dp-epsilon",
            "0.5",
        ]
    )
    captured = capsys.readouterr()
    doc = json.loads(captured.out)
    _validate(doc)
    assert code == 0 and "Generated 5 rows" in captured.err
    [dp] = [f for f in doc["findings"] if f["rule_id"] == "SYNTH.PRIVACY.DP_APPLIED"]
    assert dp["evidence"]["epsilon_spent"] == 0.5
    assert dp["evidence"]["fields_privatized"] == ["Account.balance", "Transaction.amount"]


def test_violations_and_count_mismatch_are_findings():
    doc = PaifDocument("PySynthData", "test")
    paif_report.add_world(
        doc,
        schema_path="s.yaml",
        rows_requested=10,
        data={"A": [{}] * 10, "B": [{}] * 7},
        quality={
            "fidelity_score": 0.9,
            "total_checks": 100,
            "null_violations": 2,
            "uniqueness_violations": 3,
            "constraint_violations": 10,
        },
        privacy=None,
        min_fidelity=0.95,
    )
    _validate(doc.to_dict())
    rules = {f["rule_id"]: f for f in doc.findings}
    assert rules["SYNTH.QUALITY.CONSTRAINT"]["evidence"]["violations"] == 5
    assert rules["SYNTH.COUNT.MISMATCH"]["resource"]["id"] == "synthetic.dataset:B"
    assert "SYNTH.FIDELITY.LOW" in rules
    checks = {c["kind"]: c["passed"] for c in doc.checks if c["resource"] == "synthetic.world:s"}
    assert checks == {"nullability": False, "uniqueness": False}


def test_bad_input_exits_2_with_paif(tmp_path, capsys):
    code = main(["generate", str(tmp_path / "missing.yaml"), "--out", str(tmp_path), "--paif", "-"])
    assert code == 2
    assert (
        main(
            ["generate", SCHEMA_FILE, "--out", str(tmp_path), "--min-fidelity", "2", "--paif", "-"]
        )
        == 2
    )
    assert main(["generate", SCHEMA_FILE, "--out", str(tmp_path), "--fail-on", "low"]) == 2
    assert "only apply with --paif" in capsys.readouterr().err


def test_faker_refuses_keys_and_constrained_fields():
    pytest.importorskip("faker")
    rules = schema_rules(SCHEMA_FILE)

    class World:
        data = {
            "Customer": [{"id": "a", "email": ""}, {"id": "b", "email": ""}],
            "Account": [{"balance": 1.0}],
        }

    with pytest.raises(ValueError, match="primary key or relationship"):
        apply_faker_fields(World(), [parse_spec("Customer.id=uuid4")], rules=rules)
    with pytest.raises(ValueError, match="constraint"):
        apply_faker_fields(World(), [parse_spec("Account.balance=pyfloat")], rules=rules)


def test_faker_keeps_unique_fields_unique():
    pytest.importorskip("faker")
    rules = schema_rules(SCHEMA_FILE)

    class World:
        data = {"Customer": [{"email": ""} for _ in range(200)]}

    apply_faker_fields(World(), [parse_spec("Customer.email=email")], seed=1, rules=rules)
    emails = [row["email"] for row in World.data["Customer"]]
    assert len(set(emails)) == len(emails)

    class Tiny:
        data = {"Customer": [{"email": ""} for _ in range(10)]}

    with pytest.raises(ValueError, match="ran out of unique values"):
        apply_faker_fields(Tiny(), [parse_spec("Customer.email=boolean")], seed=1, rules=rules)
