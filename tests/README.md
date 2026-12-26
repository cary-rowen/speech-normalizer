# Tests and Shared Fixtures

This directory holds the Python `unittest` suite, language reading corpora (`cases/`), and cross-platform fixture files (`shared/`). The Kotlin/JVM JUnit 4 suite lives under `kotlin/src/test/kotlin/org/speechnormalizer/` and mounts `tests/shared/` on its test classpath.

## Test layout

### Python (`tests/`)

| Module | Focus |
| --- | --- |
| `test_ipv4.py` | IPv4 octet thresholds, address/URI boundaries, rule selection and source offsets; handwritten `ipv4.tsv` shared with Kotlin and both hosts |
| `test_normalizer.py` | Public API (`normalize`, `scan`, `read`), explicit values, offsets, rule selection, language corpora (`cases/*.json`), `decimals.tsv`, `versions.tsv` |
| `test_boundaries.py` | Ordinary Chinese word boundaries, attached identifiers, URI protection, `invalid-clocks.txt` |
| `test_data_units.py` | Attached data-unit suffixes, thresholds, identifier protection and span offsets |
| `test_engine_fallback.py` | `preserve_integers=True` host fallback policy and `fallback.tsv` |
| `test_money_shared.py` | Shared monetary corpus (`money.tsv`) with `enabled_rules={"money"}` |
| `test_money_boundaries.py` | Malformed money tails, punctuation/newline boundaries, Unicode spaces, scales and qualifiers |
| `test_clock_date_validation.py` | Clock/duration tails, timezone validation, calendar signs, address labels and exhaustive clock/calendar grids |
| `test_quantity_and_version_boundaries.py` | Quantity/percent operator chains, version ranges, grouping zeros and punctuation separation |
| `test_ranges.py` | Percentage/per-mille and plain number ranges, explicit `Pair` readings, telephone protection, ambiguity fallback and offsets |
| `test_spell_digits.py` | Optional `spell_digits` callback across all spelled paths, ASCII-digit invariants, unchanged defaults and non-spelled guards |
| `test_rule_parity.py` | Generator freshness (`--check`), independent `rules-contract.tsv` expectations, `Temperature` validation and `rules-parity.tsv` verification |
| `test_performance.py` | Coarse linear-time / non-backtracking guards for pathological whitespace and repeated chains |
| `test_distribution.py` | Package-index integrity, immutable releases, checksum validation and documented version coordinates |
| `test_documentation.py` | Standard `doctest` verification of Python examples in `README.md` and `docs/integration.md` |

For verifying built wheels and Maven artifacts independently of source checkouts, see [tests/consumers/README.md](consumers/README.md).

### Kotlin/JVM (`kotlin/src/test/kotlin/org/speechnormalizer/`)

| Test class | Focus |
| --- | --- |
| `NumberWordsTest` | Chinese and English cardinal, ordinal and digit-spelling helpers |
| `MoneyTest` | Shared `money.tsv` corpus and bounded long monetary inputs |
| `SharedCorporaTest` | Shared `ipv4.tsv`, `versions.tsv`, `decimals.tsv`, `invalid-clocks.txt`, `fallback.tsv`, `kotlin-money-widths.tsv` and `kotlin-readings.tsv` |
| `MoneyBoundariesTest` | Malformed money tails, punctuation/newline separation and Unicode money boundaries |
| `ClockAndDateValidationTest` | Clock/duration tails, timezone/date validation, word/identifier boundaries and exhaustive clock/calendar grids |
| `QuantityAndVersionBoundariesTest` | Quantity/percent chains, version ranges, mixed-width tokens, fullwidth percent and extreme quantities |
| `RangesTest` | Percentage/per-mille and plain number ranges, telephone protection, ambiguity fallback and UTF-16 offsets |
| `SpellDigitsTest` | Optional `spellDigits` callback across `NumberWords`, `Match.render` and `TextFormats.normalize`, default/ABI compatibility and no per-instance `Regex` |
| `RuleParityTest` | Independent `rules-contract.tsv` expectations and exact `rules-parity.tsv` parity against Python host policy |
| `PerformanceTest` | Coarse timeout-guarded backtracking and bounded-context checks |

## Run commands

Run from the repository root (see [CONTRIBUTING.md](../CONTRIBUTING.md) for environment setup):

```sh
# Full Python suite
python -m unittest discover -s tests -v

# Focused Python module, class, or test method
python -m unittest tests.test_rule_parity -v
python -m unittest tests.test_money_boundaries.MoneyBoundaryTests -v
python -m unittest tests.test_performance.PerformanceTests.test_quantity_and_money_operator_spaces_stay_linear -v

# Static checks and generator freshness
python -m ruff check .
python -m ruff format --check .
python -m pyright
python tools/sync_money_grammar.py --check
python tools/sync_text_grammar.py --check
python tools/sync_rule_fixtures.py --check

# Full Kotlin/JVM suite
gradle -p kotlin test --no-daemon --max-workers=1

# Focused Kotlin/JVM test class or method
gradle -p kotlin test --no-daemon --max-workers=1 --tests org.speechnormalizer.RuleParityTest
gradle -p kotlin test --no-daemon --max-workers=1 --tests org.speechnormalizer.RuleParityTest.sharedRuleContractExpectations
```

Shared-corpus assertions include the input text, locale and threshold (when applicable) via Python `subTest` parameters and JUnit assertion messages so failing rows identify the exact case without re-running under a debugger.

## Fixture formats

All fixture files are UTF-8 with LF line endings and no header row.

### `tests/cases/*.json`

Language-specific JSON arrays (`en.json`, `zh.json`, `yue.json`) consumed by `test_normalizer.py` and seeded into `tools/sync_rule_fixtures.py` (`en.json`, `zh.json`). Each object has:

- `input`: source text
- `output`: expected normalized text for that locale
- `currencies` (optional): symbol-to-ISO-4217 currency map (for example, `{"$": "USD"}`)

### `tests/shared/`

| File | Origin | Columns / format | Used by |
| --- | --- | --- | --- |
| `rules-contract.tsv` | Handwritten | `input`, `zh-CN expected`, `en-US expected` | Python `test_rule_parity.py`, Kotlin `RuleParityTest` (host policy across thresholds 2, 4, 9, 17); input pool for `sync_rule_fixtures.py` |
| `money.tsv` | Handwritten | `input`, `zh-CN expected`, `en-US expected` | Python `test_money_shared.py`, Kotlin `MoneyTest` (`money` rule only with `$`→USD, `¥`/`￥`→CNY, `£`→GBP); input pool for `sync_rule_fixtures.py` |
| `ipv4.tsv` | Handwritten | `input`, `threshold`, `zh-CN expected`, `en-US expected` | Python `test_ipv4.py`, Kotlin `SharedCorporaTest`, NVDA and Android host tests; input pool for parity generation |
| `versions.tsv` | Handwritten | `input`, `zh-CN expected`, `en-US expected` | Python `test_normalizer.py`, Kotlin `SharedCorporaTest`; input pool for `sync_rule_fixtures.py` |
| `decimals.tsv` | Handwritten | `input`, `spell_from`, `zh-CN expected`, `en-US expected` | Python `test_normalizer.py`, Kotlin `SharedCorporaTest`; input pool for `sync_rule_fixtures.py` |
| `fallback.tsv` | Handwritten | `spell_from`, `input` (expected unchanged, including wrapped punctuation) | Python `test_engine_fallback.py`, Kotlin `SharedCorporaTest`; input pool for `sync_rule_fixtures.py` |
| `invalid-clocks.txt` | Handwritten | One `input` per line (expected unchanged, including wrapped punctuation) | Python `test_boundaries.py`, Kotlin `SharedCorporaTest` |
| `kotlin-money-widths.tsv` | Handwritten | `unicode_input`, `ascii_equivalent` (expected to render identically across thresholds 2, 4, 9) | Kotlin `SharedCorporaTest`; `unicode_input` seeded into `sync_rule_fixtures.py` |
| `kotlin-readings.tsv` | Handwritten | `spell_from`, `input`, `zh-CN expected`, `en-US expected` | Kotlin `SharedCorporaTest` (`TextFormats.normalize`); `input` seeded into `sync_rule_fixtures.py` |
| `kotlin-fallback.txt` | Handwritten | One `input` per line (Unicode/mixed-width/malformed inputs expected unchanged under host policy) | Python `test_engine_fallback.py`, Kotlin `SharedCorporaTest`; input pool for `sync_rule_fixtures.py` |
| `rules-parity.tsv` | **Generated** | `spell_from`, `base64(input)`, `base64(zh-CN output)`, `base64(en-US output)` (UTF-8 strings Base64-encoded to preserve tabs and newlines) | Python `test_rule_parity.py`, Kotlin `RuleParityTest`, freshness verified by `tools/sync_rule_fixtures.py --check` |

## Handwritten expectations vs. generated parity

Handwritten fixtures (the corpora above and `tests/cases/*.json`) define what the library *should* say; Python and Kotlin assert them directly against those human-reviewed expectations.

`rules-parity.tsv` is generated from Python by `tools/sync_rule_fixtures.py`. It checks that Python and Kotlin produce byte-for-byte identical outputs for the recorded inputs, languages (`zh-CN`, `en-US`), and thresholds (`2`, `4`, `9`, `17`), but does not independently establish that a reading is right. When changing a rule, update handwritten expectations first, regenerate `rules-parity.tsv`, and review the diff carefully before committing.

## Scope of performance tests

`tests/test_performance.py` and `PerformanceTest.kt` run coarse wall-clock / JUnit timeout checks (5 s or 10 s) on pathological inputs such as 16,000-space gaps and 10,000-element chains. They exist solely to catch obvious catastrophic regex backtracking or quadratic rescanning regressions on desktop/CI runners. Passing them does **not** benchmark or prove Android ART latency, heap allocation rate, GC pauses, or speech-engine responsiveness; host applications must measure runtime latency on their own target devices.
