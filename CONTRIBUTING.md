# Contributing

## Setup and checks

Use Python 3.11 or later, JDK 17 or later, and Gradle 9.1.0. From the repository root:

```sh
python -m venv .venv
```

Activate with `source .venv/bin/activate` on Unix or `.venv\Scripts\Activate.ps1` in PowerShell, then:

```sh
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pyright
python -m unittest discover -s tests -v
gradle -p kotlin test --no-daemon --max-workers=1
python -m build
```

The Python suite includes documentation examples and generated-file checks. [CI](.github/workflows/tests.yml) builds a wheel from the source archive, installs it, and runs the extracted archive’s tests against that wheel. Missing fixtures and documentation therefore fail CI as well. See [tests/README.md](tests/README.md) for focused commands and fixture formats.

Use tabs, UTF-8 and LF line endings. Preserve the existing Python snake_case and Kotlin camelCase public names. Runtime code must remain independent of NVDA, Android and any particular speech engine.

## Code map

| Location | Responsibility |
| --- | --- |
| `speech_normalizer/__init__.py` | Python public exports |
| `core.py` | Scanning, context boundaries, rule selection and text reconstruction |
| `recognize.py` | Candidate and protected-text patterns |
| `parsing.py` | Candidate validation into semantic values |
| `values.py` | Explicit semantic types and field validation |
| `verbalize.py`, `languages/` | Locale dispatch and spoken wording |
| `money.py`, `currencies.py` | Currency grammar, aliases, scales and amount validation |
| `kotlin/.../TextFormats.kt` | Kotlin scanning, validation and text reconstruction |
| `kotlin/.../NumberWords.kt`, `Money.kt` | Kotlin wording and money semantics |
| `tools/` | Generation of Kotlin grammar and cross-language fixtures |
| `tests/`, `kotlin/src/test/` | Independent expectations, parity and regression tests |

The pipeline is candidate recognition → validation → rendering. Rejected candidates preserve their source text. The Python and Kotlin validators/renderers are separate implementations; sharing grammar does not by itself establish equivalent output.

## Change a rule

1. Describe the accepted input, an ambiguous near-match and expected readings in both languages. Put manually reviewed expectations in the relevant corpus; use `tests/shared/rules-contract.tsv` for cross-language policy cases.
2. Change Python recognition/validation and the corresponding Kotlin semantic code when needed. Keep ambiguous candidates whole. Do not add exceptions tied to a particular app, voice or phrase.
3. Regenerate derived files:

```sh
python tools/sync_money_grammar.py
python tools/sync_text_grammar.py
python tools/sync_rule_fixtures.py
```

4. Inspect the fixture diff before running both suites. A generated Python result is evidence of parity, not an independent correctness oracle. Never regenerate expectations merely to turn a failing test green.
5. Check long failed matches as well as successful input when changing token/context patterns. Retain source offsets, newline boundaries and complete fallback. A new wording choice should cite its source or explicitly identify it as policy in [the rules document](docs/rules.md).

| Generated file | Source |
| --- | --- |
| `kotlin/.../MoneyGrammar.kt` | `money.py`, `currencies.py` via `sync_money_grammar.py` |
| `kotlin/.../TextGrammar.kt` | `recognize.py`, `parsing.py`, `core.py` via `sync_text_grammar.py` |
| `tests/shared/rules-parity.tsv` | Existing corpora and generator cases via `sync_rule_fixtures.py` |

Commit generated files with their sources. Each generator supports `--check` and exits unsuccessfully on stale output. Consumers never run the generators.

## Packaging and consumer updates

Published dependencies and release steps are described in [releasing](docs/releasing.md). `VERSION` supplies both the Python and Maven version. Never replace an existing published version.

`python -m build` creates a Python wheel and a source archive in `dist/`. The wheel contains the runtime package, type marker and license. The source archive also contains documentation, test data, generation tools and the Kotlin project, so it can run the repository checks after extraction.

When updating a vendored copy, copy from one committed revision and retain the license and source revision. Compare both Python and Kotlin sources with that revision; do not update just one runtime. Run the host's own annotation, offset and performance checks when runtime behavior changes. Library JVM tests do not cover Android ART, Binder, NVDA speech sequences or audible output.

To add a Python language, implement its reading functions in `languages/`, register exact locale tags in `verbalize.py`, and add cases under `tests/cases/`. Have the wording reviewed by a speaker of that language. Kotlin language support is a separate change; document any difference in availability.
