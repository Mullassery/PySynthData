# PySynthData

<!-- badges:start -->
[![PyPI Version](https://img.shields.io/pypi/v/pysynthdata?logo=pypi&logoColor=white)](https://pypi.org/project/pysynthdata/)
[![PyPI Downloads](https://img.shields.io/pypi/dm/pysynthdata?label=downloads%2Fmonth&logo=pypi&logoColor=white)](https://pypistats.org/packages/pysynthdata)
[![Python Versions](https://img.shields.io/pypi/pyversions/pysynthdata?logo=python&logoColor=white)](https://pypi.org/project/pysynthdata/)
[![License](https://img.shields.io/github/license/Mullassery/PySynthData)](https://github.com/Mullassery/PySynthData/blob/main/LICENSE)

[![CI](https://github.com/Mullassery/PySynthData/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Mullassery/PySynthData/actions/workflows/ci.yml)
[![Rust](https://img.shields.io/badge/rust-stable-orange.svg)](https://www.rust-lang.org/)

[![GitHub Stars](https://img.shields.io/github/stars/Mullassery/PySynthData?style=social)](https://github.com/Mullassery/PySynthData/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/Mullassery/PySynthData?style=social)](https://github.com/Mullassery/PySynthData/forks)
[![Last Commit](https://img.shields.io/github/last-commit/Mullassery/PySynthData)](https://github.com/Mullassery/PySynthData/commits/main)
[![Open Issues](https://img.shields.io/github/issues/Mullassery/PySynthData)](https://github.com/Mullassery/PySynthData/issues)
<!-- badges:end -->

A Rust-native library for generating synthetic relational datasets from a schema: real row generation with foreign keys, constraints, differential privacy support, and quality scoring.

## What it is

PySynthData generates realistic synthetic relational data from a declarative schema. It ensures foreign keys point to valid parents, enforces constraints, scores data quality, and exports to common formats. Core generation and quality scoring run in Rust with a Python API.

## Features / Highlights

- **Schema-driven generation**: Define entities, fields, relationships, and constraints (YAML or Python API).
- **Relational integrity**: Foreign keys are populated from existing parent rows in dependency order.
- **Constraint enforcement**: Supports nullability, uniqueness, ranges, lengths, patterns, and enums.
- **Differential privacy**: Laplace mechanism noise injection with a real ε-δ budget that prevents overspending.
- **Streaming generation**: Generate large datasets in chunks to bound peak memory.
- **Quality scoring**: Computes fidelity based on actual violations (not hardcoded).
- **Export formats**: Pandas DataFrames, Parquet, and JSON.
- **Schema inference**: Infer schemas from live Postgres, MySQL, or SQLite databases via SQLAlchemy.

## Who it's for / Use cases

- **Testing and demos**: Generate realistic relational fixtures without sharing production data.
- **Privacy-safe development**: Create synthetic derivatives of sensitive data with differential privacy.
- **Database prototyping**: Populate schemas with consistent relational data for development.
- **CI/testing**: Produce deterministic, reproducible test datasets from versioned schemas.

## What it is not

- **Not a full SDV replacement for all use cases**: Focused on relational schema fidelity, constraints, and privacy primitives; advanced ML-based synthesis is out of scope.
- **Not compliance certification**: Differential privacy is a technical primitive, not a guarantee of regulatory compliance.
- **Alpha maturity**: Some bundled components exist in Rust but are not exposed through the Python API (see roadmap).

## Project status

Version 0.6.0 in this repository; PyPI has 0.5.3. Core pipeline (schema definition, row generation, FKs, constraints, quality scoring, exports, differential privacy, streaming, schema inference) is implemented and tested. See [docs/internal/ROADMAP_HONEST.md](docs/internal/ROADMAP_HONEST.md) for unexposed work and limitations.

## What is tested

**Well**: automated tests run the real code, including failures, against the real database or service it needs. **Partly**: only some paths are tested, or a local stand-in replaces the outside service. **No**: no automated test runs it. Try anything not marked **Well** with your own setup before you rely on it.

| Area | Tested | How | Not tested |
|---|---|---|---|
| Making data from a schema, links, limits | **Well** | 136 Rust tests, and Python tests | Very large data sets |
| Faker fields, command line | **Partly** | Python tests | Every Faker type |
| Noise and privacy budget | **Partly** | Rust tests | An independent review of the privacy maths |
| Reading a schema from a database | **Partly** | A real SQLite file | PostgreSQL and MySQL |

Last checked: 2026-12-23.

## Faker-backed fields

Fill selected fields with locale-aware Faker providers after the Rust generator
has preserved relationships/constraints:

```bash
pip install "pysynthdata[faker]"
pysynthdata generate schema.yaml --out ./data --rows 100 \
  --faker Customer.name=name --faker Customer.email=email
```

`apply_faker_fields()`/`FakerFieldSpec` are also available from Python. Missing
Faker raises `FakerUnavailable` rather than silently leaving blanks.

Faker runs after the quality check, so the CLI keeps it from breaking what was
checked: a primary-key or relationship field, or one with a range/pattern/length
constraint, is refused with an error, and a `unique: true` field gets unique
values (`Faker.unique`), failing clearly if the provider runs out.

## Generate from the CLI

The CLI is no longer limited to schema inference:

```bash
pysynthdata generate examples/banking_schema.yaml \
  --out ./synthetic --rows 10000 --seed 42 --format parquet

# Differential privacy (numeric fields)
pysynthdata generate schema.yaml --out ./dp --rows 5000 \
  --format json --dp-epsilon 1.0
```

`generate` loads YAML/JSON schemas, preserves FK relationships/constraints,
and writes one file per entity as CSV, JSON or Parquet. It prints the real
fidelity score, constraint-violation count, and privacy spend when enabled.

### Test-data quality for the pipeline family (PAIF)

`--paif PATH` (or `-` for stdout) also writes the data's quality as PAIF 1.0,
the finding format of the Data Pipeline Reliability & Quality family, so the
merged report shows whether the fixtures other tools tested against fit their
schema:

```bash
pysynthdata generate schema.yaml --out ./fixtures --rows 1000 --paif synth.paif.json
```

It holds nullability and uniqueness checks for the world, a row-count check
and output count per entity (`synthetic.dataset:<entity>`), findings for
constraint violations (`SYNTH.QUALITY.*`), fidelity under `--min-fidelity`
(`SYNTH.FIDELITY.LOW`), entities with fewer rows than asked
(`SYNTH.COUNT.MISMATCH`), and the privacy budget spent
(`SYNTH.PRIVACY.DP_APPLIED`). Input errors exit 2 with `--paif`; findings at
`--fail-on` (default `high`) exit 1.

## Installation

```bash
pip install pysynthdata
```

With database schema inference support:

```bash
pip install pysynthdata[db]
```

## Quick start

```python
from pysynthdata import Schema, WorldGenerator

schema = Schema()
schema.add_entity("customers")
schema.add_field("customers", "id", "uuid", unique=True)
schema.add_field("customers", "name", "string")
schema.add_field("customers", "age", "int")
schema.add_field("customers", "status", "enum(active,suspended,closed)")
schema.add_constraint("range", "customers", "18-90", field="age")

schema.add_entity("orders")
schema.add_field("orders", "id", "uuid", unique=True)
schema.add_field("orders", "customer_id", "uuid")
schema.add_relationship("customers", "orders", "id", "customer_id", "1:n")

generator = WorldGenerator(schema)
world = generator.generate(num_records=1000, seed=42)

df = world.to_pandas("customers")
world.to_parquet("out/")
world.to_json("out/world.json")

print(world.fidelity_score)
print(world.quality_report)
```

Generation is deterministic: same schema + seed produces identical results. Foreign keys always reference valid parent rows.

## Usage

### From YAML

```python
generator = WorldGenerator.from_yaml("examples/banking_schema.yaml")
world = generator.generate(num_records=5000, seed=7)
```

### Schema inference from database

```bash
pysynthdata infer-schema --db-url "postgresql+psycopg://user:pass@host/dbname" \
    --table customers --output customers_schema.yaml

pysynthdata infer-schema --db-url "mysql+pymysql://user:pass@host/dbname" \
    --all-tables --output full_schema.yaml
```

Drivers (psycopg/psycopg2, pymysql) must be installed separately. Output YAML is compatible with `Schema.from_yaml()`/`WorldGenerator.from_yaml()`.

### Differential privacy

```python
from pysynthdata import PrivacyBudget

budget = PrivacyBudget(epsilon=1.0, delta=1e-5)
private_world = generator.generate_private(num_records=1000, seed=42, budget=budget, epsilon=0.3)
print(private_world.privacy_report)
print(budget.remaining_epsilon)
```

### Streaming generation

```python
for entity_name, rows in generator.generate_streaming(num_records=5_000_000, seed=1, chunk_size=50_000):
    ...

generator.to_parquet_streaming(num_records=5_000_000, seed=1, out_dir="out/", chunk_size=50_000)
```

### Data quality analysis

```python
from pysynthdata import DataQualityAnalyzer

analyzer = DataQualityAnalyzer()
df = world.to_pandas("customers")
report = analyzer.analyze(df, entity_name="customers")
print(report)
```

## Known issues and deferred work

**Blocked / failed:**
- Linux/Windows wheels, expose Rust components, SDV fidelity/privacy benchmark.

**Rejected / deferred:**
- SDV/CTGAN parity.

Full shipped/blocked/rejected detail: [`docs/internal/QUEUE_STATUS.md`](docs/internal/QUEUE_STATUS.md).

## Documentation

- [Examples](examples/)
- [Roadmap & honest limitations](docs/internal/ROADMAP_HONEST.md)
- [Contributing](CONTRIBUTING.md)
- [Security policy](SECURITY.md)
- [Code of conduct](CODE_OF_CONDUCT.md)

## Related projects

Part of the Mullassery open-source family:

- [PyDependencyCheck](../PyDependencyCheck) — dependency intelligence and supply-chain integrity
- [PyDBTGuard](../PyDBTGuard) — dbt manifest analysis (risky tests, blast radius, cost)
- [PyAirflowTester](../PyAirflowTester) — Airflow and dbt reliability platform
- [StatGuardian](../StatGuardian) — declarative data-quality framework
- [PySynthData](../PySynthData) — synthetic data generation for ML
- [PyReverseETL](../PyReverseETL) — quality-validated reverse ETL
- [PyWeatherEnriched](../PyWeatherEnriched) — weather-enriched feature engineering
- [Browse all projects](../Mullassery-profile)

## Which family tools are here: `pysynthdata family`

PySynthData is one of the 16 tools of the Data Pipeline Reliability & Quality family, which hand
findings to each other as PAIF 1.0 files ([who owns what](https://github.com/Mullassery/PyTaskWireCheck/blob/main/docs/family/ownership.md)).
`pysynthdata family` shows, from what is on this machine:

- which of the other tools are installed (in this Python environment, or on `PATH`), their
  versions and what each one covers; a tool found on `PATH` that cannot run is reported as
  broken, with the reason;
- which pipeline phases none of the installed tools covers, and which tool would;
- each tool's newest report in the findings inbox (`PAIF_OUTPUT_DIR`, or `--inbox DIR`):
  when it ran, which command, and how many findings of each severity.

```bash
pysynthdata family              # readable report
pysynthdata family --json       # family-report/1 JSON
pysynthdata family --no-probe   # do not run '<tool> --version' on the tools found
```

It exits 0, or 2 when `--inbox` names a directory that does not exist. Every PAIF report PySynthData writes carries the
same view, without running anything, under `provenance.family`; `PAIF_FAMILY=0` leaves it
out.

## License

Licensed under the Apache License, Version 2.0. See [LICENSE](LICENSE) for details.
