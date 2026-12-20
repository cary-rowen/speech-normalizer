# speech-normalizer

Convert numeric expressions into spoken text. Requires Python 3.11 or later, with no runtime dependencies.

The caller selects the language and handles voice routing, punctuation, synthesis and playback.

Recognition is conservative: invalid or ambiguous candidates stay intact instead of exposing smaller numeric fragments. Supply structured values when the caller knows the meaning. Apply user pronunciation choices before normalization; use `preserve_integers=True` to leave ordinary integers below `spell_from` to the speech engine while spelling those at or above the threshold. Explicit money/date/time/version semantics remain independent of that ordinary-number policy.

## Kotlin/JVM

`kotlin/` provides an Android-independent implementation for Mandarin and English structured text. Its automatic Mandarin/English rules use the same recognition grammar and reading contract as the Python host policy. It does not provide the Python Cantonese renderer or all explicit-value APIs. `TextFormats.find(text, currencies)` returns ordered UTF-16 ranges; preserve gaps and replace a range only when `match.render(chinese, spellFrom)` returns a reading. A null reading preserves the entire original range. Hosts must give explicit semantic annotations precedence and must not reprocess protected ranges as plain numbers.

The spelling threshold defaults to 17. Decimal integer parts honor it, while fractional digits and dotted version components always spell their digits. Use `normalize(..., preserve_integers=True, preserve_unicode_numbers=True)` in Python and `TextFormats.normalize(...)` in Kotlin for the same host policy. Unsupported Unicode or mixed-width forms remain unchanged; explicitly supported Unicode monetary formats still normalize. Shared fixtures cover normal readings, invalid candidates, integer settings and sentence boundaries.

Build independently with JDK 17 or later and Gradle 9.1.0: `gradle -p kotlin test`. A host Gradle build can include `kotlin/` as a subproject and supply the Kotlin JVM plugin from its root build.

## Usage

```sh
python -m pip install git+https://github.com/cary-rowen/speech-normalizer.git
```

```python
from speech_normalizer import Duration, Time, normalize, read

normalize("Pay USD 12.05", "en-US")  # Pay twelve US dollars five cents
normalize("$12.05", "zh-CN", currencies={"$": "USD"})  # 十二美元五美分
read(Time(1, 30), "zh-CN")  # 一点三十分
read(Duration(minutes=1, seconds="30"), "zh-CN")  # 一分三十秒
```

- `normalize(text, locale, *, currencies=None, spell_from=17, preserve_integers=False, preserve_unicode_numbers=False, enabled_rules=None)` returns spoken text in one language.
- `scan(text, *, currencies=None, enabled_rules=None, preserve_unicode_numbers=False)` yields ordered, nonoverlapping `Span(start, end, value)` objects. Copy whitespace gaps and spans with `value=None` unchanged. Offsets count Python Unicode code points; Android callers must convert to UTF-16 offsets.
- `read(value, locale, *, spell_from=17, preserve_integers=False)` reads a recognized or explicitly supplied value. The [value types](speech_normalizer/values.py) cover numbers, versions, money, dates, times, durations, percentages, temperatures, ratios and pairs. The opt-in integer fallback leaves the generic API's default readings unchanged.

## Selecting rules

`enabled_rules=None` enables all rules. Pass a collection of names to select rules, or an empty collection to preserve all text. Unknown names raise `ValueError`.

```python
from speech_normalizer import ALL_RULES, normalize

normalize("USD 12.05; 08:05", "en-US", enabled_rules={"money"})
# twelve US dollars five cents; 08:05
normalize("USD 12.05; 42", "en-US", enabled_rules=ALL_RULES - {"number"})
# twelve US dollars five cents; 42
```

Names: `number`, `version`, `money`, `date`, `time`, `duration`, `datetime`, `percent` (including per mille), `temperature`, `ratio`, `time_range` and `progress` (elapsed / total duration). Composite rules are independent: `datetime` controls the entire date-time, `time_range` the entire range, and `progress` the entire pair.

Disabled expressions stay intact, including their digits and punctuation; `scan()` returns them with `value=None`. `read()` always reads the explicit value supplied by the caller. The exported `Rule` type lists the accepted names for type checking.

## Languages and formats

| Language | Locale | Aliases |
| --- | --- | --- |
| Mandarin | `zh-CN` | `zh`, `zh_CN`, `zh-Hans` |
| Cantonese | `yue-Hant-HK` | `yue`, `zh-HK`, `zh_HK` |
| US English | `en-US` | `en`, `en_US` |

Unsupported locale tags and invalid explicit values raise `ValueError`. Recognized expressions that cannot be resolved, such as `03/04/2026` or an unmapped `$12`, retain their original text.

- **Numbers:** decimal points and three-digit comma grouping, including Unicode decimal digits. `spell_from` applies to ordinary integer and decimal integer parts, including grouped numbers. At threshold 2, `164.50 KB/s` reads “一 六 四 点 五 零 KB/s”; at threshold 4, it reads “一百六十四 点 五 零 KB/s”. Fractional digits retain trailing zeros. Explicit money/date/time semantics remain independent of this threshold. Numbers followed by Chinese scale characters without a complete monetary unit stay unchanged (`1000万人`); the library does not split their magnitude into spelled digits. Bare `b`/`B` is ambiguous with identifiers, unlike `KB/s`, and stays unchanged.
- **Versions:** `0.1.12` reads as “零 点 一 点 一 二” / “zero dot one dot one two”, including in `package-0.1.12.zip`. Three or more digit groups separated by dots are read as written; a version label such as `v`, `version` or `版本` also allows two groups. IPv4-shaped sequences stay unchanged without a version label; URL/email protection remains in effect. Components are always spelled digit by digit, preserving leading zeros independently of `spell_from`. `Version(("0", "1", "12"))` supplies explicit semantics. This is a reading of numeric version components, not a SemVer validator; it permits leading zeros and does not interpret prerelease/build suffixes. This rule is synchronized with Kotlin.
- **Money:** CNY, USD, HKD, EUR, GBP and JPY, with regular or nonbreaking spaces. Map ambiguous symbols (`$`, `¥`, `￥`, `£`) through `currencies`. An explicit currency takes precedence: `$12 HKD` means Hong Kong dollars. Conflicting labels (`USD 12 EUR`), comma decimals (`1.234,56 EUR`) and scale suffixes (`$1.5m`) remain unchanged. Excess fractional digits are read without rounding.
- **Dates:** full year-first numeric dates with hyphens or slashes, and Chinese dates with month/day labels. Day-first or month-first forms require an unambiguous order. A lone `2026年` or `2026年12月` no longer establishes a calendar date: it can describe elapsed years or months. These use ordinary number policy. Dotted text such as `2026.12.16` is read as written, not as a calendar date. Use `Date(year, month, day)` for caller-supplied semantics; explicit partial `Date` values remain supported.
- **Time and duration:** AM/PM or standalone hour/minute labels establish clocks. Bare `HH:MM` stays intact because it can also be a citation or a score. `duration`, `elapsed`, `remaining` and their Chinese equivalents identify durations within the preceding 24 characters. Explicit units keep their meaning: `耗时1时30分` is one hour and thirty minutes. Units immediately followed by Han text are not sufficient, because they may begin a word.
- **Time ranges, progress and zones:** unlabelled colon ranges and `MM:SS / MM:SS` stay intact. The old `time_range` and `progress` rule names remain accepted for compatibility, but no longer infer these meanings from text. Supply `Pair(Time(...), Time(...), "to")` or `Pair(Duration(...), Duration(...), "of")` when the caller knows the meaning. ISO date-times and `Time(8, 5, utc_offset=-300)` retain explicit time-zone support.
- **Temperatures:** explicit `℃` and `℉` units use Celsius/Fahrenheit readings. Mandarin negative temperatures use “零下”. Bare degree signs, malformed numbers and arithmetic/range chains are not guessed.
- **Percentages and ratios:** `%` and `‰` mark percentages and per mille. `ratio`, `score`, `odds`, `比例`, `比值` or `比分` distinguish a ratio from a clock.

English years use cardinal readings, such as "two thousand twenty six". Chinese clocks include "整" at exact hours; amounts retain a zero major unit, as in "零元五分". The [language corpus](tests/cases) contains further examples and unsupported formats.

## Conservative recognition boundaries

Bare Chinese hour labels (`3时`, `2点`, including `半`/`整`) use the ordinary number policy and keep their original characters. They cannot turn `补0时间` into a midnight reading. Standalone `3时15分`, AM/PM and caller-supplied `Time` values remain supported. `12时30分配` does not establish a clock. Invalid colon candidates such as `12:30.5` remain whole rather than exposing a valid `12:30` prefix.

Currency suffixes, including `圆`/`圓`, need a word boundary. A suffix followed immediately by Han text is ambiguous: `3圆形` and `222元件` retain ordinary number spelling, and `0.6元数据` remains a decimal plus the original word. Explicit `￥3圆` retains one currency reading. This deliberately forgoes minor-unit expansion in `3.4美元购买`; separate the amount or supply a structured `Money` value when its boundary is known. Chinese monetary scales must end at a boundary or precede a complete currency label. There is no phrase-specific `百亿补贴` exception.

Clock/date-shaped fragments attached to ASCII identifiers stay literal (`id12:30`, `08:05Zoom`). Product names such as Python or Ubuntu do not establish version semantics; explicit version labels still do. These automatic boundaries and readings are shared with Kotlin. They do not guarantee that arbitrary prose is unambiguous.

Addresses using a `scheme://` prefix are protected as a whole, including FTP, file and custom schemes. Do not add word-specific pronunciation exceptions to recognition patterns. When text alone cannot establish a meaning, preserve it or require an explicit semantic value.

Monetary candidates are consumed before validating their tails, including whitespace-separated scales. Rejected candidates are not scanned again as smaller amounts. Unknown scale abbreviations or plural scale words remain unchanged. Ordinary `dollar` and `pound` nouns do not identify a currency; use a currency code or configure a currency symbol. Kotlin spells quantities beyond its named cardinal scales exactly instead of recursively inventing larger scale names.

Money recognition accepts Unicode horizontal spaces but rejects invalid leading-zero grouping (`¥0,100`), repeated bare currency symbols, and labels between two numbers (`2 USD 99`). A trailing unknown word, magnitude or minor unit is not discarded: `¥2.5　万` is supported, while `¥2.5　万左右`, `$50 cents` and even `Pay $12.50 today` remain unchanged. Use punctuation or a structured `Money` value when the boundary is known. This restriction deliberately trades coverage for preserving the original amount. Malformed clock and offset chains are consumed without recursive suffix retries; an ISO date-time combined with AM/PM is not accepted.

## Cross-platform rule contract

`tools/sync_text_grammar.py` generates Kotlin recognition, parsing and context patterns from the Python source; `sync_money_grammar.py` does the same for monetary grammar. Update the Python rules, regenerate both files, and commit the generated Kotlin source. Neither runtime invokes the generators. Semantic validators and renderers remain language-specific implementations, so generation alone is not proof of parity.

`tests/shared/rules-contract.tsv` contains independently specified positive and negative readings. `rules-parity.tsv` adds exact bilingual results over the existing corpora, Unicode widths, sentence boundaries and thresholds 2/4/9/17; regenerate it with `tools/sync_rule_fixtures.py`. Python and Kotlin tests compare whole strings without removing spaces or hyphens. Python tests also check that both generated grammars and the parity fixture are current. Hosts additionally test source offsets, complete fallback, dictionary/span priority and their own digit-threshold behavior.

Caller preprocessing remains authoritative: NVDA may already have replaced punctuation or user dictionary entries; Android honors explicit TtsSpan/LocaleSpan. Do not reconstruct removed punctuation to force identical results from different input. NVDA preserves fractional editing echoes without inventing a leading zero; Android receives complete utterances. These host contracts are tested separately.

## Shared monetary contract

- One grammar and currency table: edit `speech_normalizer/money.py` / `currencies.py`, then run `python tools/sync_money_grammar.py`. Commit the generated Kotlin file; production builds do not run Python.
- Both implementations read `tests/shared/money.tsv`. Keep Chinese and English expectations together; Android adds threshold/UTF-16/Binder tests.
- Supported scales: 万/萬, 亿/億, 万亿/萬億 and spelled-out English thousand/million/billion/trillion. Scale expansion uses decimal string operations, not binary floating point. Only ambiguous range comparison uses exact Decimal/BigDecimal.
- Textual ranges require two independently resolved, matching currencies and ascending amounts. Different scales also require a unit on each endpoint: `5000元～1万元` is explicit; `¥1～2万元`, `1～2万元` and `¥5000～1万元` stay unchanged. A hyphen may mean subtraction, so it is not interpreted as a monetary range. No currency or scale is inherited from the other endpoint.
- Chinese `，` is punctuation, never a grouping separator. ASCII comma grouping still requires groups of three. A scale followed by another Chinese word can be ambiguous: `¥531百亿补贴` and `¥2.5万元左右` stay unchanged instead of dropping the scale or guessing a word boundary.
- Fractions use currency precision (CNY 元/角/分, JPY no fractional currency unit). Excess precision remains decimal, without rounding. Only expanded scale fractions discard insignificant trailing zeros.
- Symbols are host configuration, independent of output language. Vocalizer maps ¥/￥ to CNY; explicit JPY/日元 overrides compatible symbols.

## Standards and reading policy

- **Language data:** numeric and currency wording is based on Unicode CLDR. The pinned [Mandarin cardinal rules](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf/zh.xml) specify `x.x: <<点>>>;`, separating the integer reading from fractional digits. `0.12` is a decimal; `0.1.12` is not. The plain-integer spelling threshold does not turn decimal fractional digits into a cardinal number.
- **Date syntax:** [RFC 3339 §5.6](https://www.rfc-editor.org/rfc/rfc3339#section-5.6) defines the Internet date form `YYYY-MM-DD`. It does not invalidate other locale formats: CLDR's [German short date](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main/de.xml) is `dd.MM.yy`. This library's output language is not proof of the input date convention. Avoiding automatic dotted-date interpretation is therefore a conservative library policy, not a claim that dotted dates are universally invalid.
- **Version semantics:** [Semantic Versioning 2.0.0](https://semver.org/spec/v2.0.0.html#spec-item-2) defines major/minor/patch components and ordering, but does not prescribe spoken wording. Reading `12` as “twelve” or “one two” is a presentation choice. This library uses digit spelling for dotted identifiers to preserve their written information and keep them independent of the ordinary-integer threshold; it does not present that choice as a universal pronunciation standard.
- **Caller intent:** [W3C SSML 1.1 §3.1.9](https://www.w3.org/TR/speech-synthesis11/#S3.1.9) distinguishes content type, format and rendering detail. The structured `Date`, `Time`, `Money` and `Version` values follow that separation without requiring an SSML parser. Host-provided semantics and user-selected textual pronunciations take priority; a voice's locale alone does not establish the source text's meaning.

New rules should document their source and examples, distinguish grammar from pronunciation policy, and include ambiguous inputs. Shared rules must not depend on a particular app name, filename extension, voice or user's dictionary. The supported renderers remain Mandarin, Cantonese and US English; this is not a universal parser for every locale.

## Development

```sh
python -m pip install ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pyright
python tools/sync_money_grammar.py --check
python tools/sync_text_grammar.py --check
python tools/sync_rule_fixtures.py --check
python -m unittest discover -s tests -v
gradle -p kotlin test --no-daemon --max-workers=1
```

`recognize.py` defines token boundaries, `parsing.py` validates their meaning, and `verbalize.py` dispatches readings to `languages/`. `core.py` supplies `scan()` and `normalize()`; `values.py` and `currencies.py` hold shared types and currency data.

For a new language, implement the reading functions in `languages/`, register its locale tags in `verbalize.py`, and add input/output cases under `tests/cases/`. Include ambiguous inputs, cite the reading rules, and have language-specific readings reviewed by speakers of that language.

## References

- [Unicode CLDR number rules](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf): cardinal and decimal readings for `zh`, `yue` and `en`.
- CLDR [currency data](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/supplementalData.xml) and [spacing](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main/root.xml): currency codes, fractional digits and nonbreaking spaces.
- [CLDR day periods](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/dayPeriods.xml) and [locale names](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main): Chinese time-of-day boundaries and wording.
- [Android TtsSpan](https://developer.android.com/reference/android/text/style/TtsSpan): explicit speech annotations, including the distinction between time and duration.
- [NVIDIA NeMo time rules](https://github.com/NVIDIA/NeMo-text-processing/blob/f884147ccf39f2ccac3485288ce1246f15c5bf98/nemo_text_processing/text_normalization/en/taggers/time.py): AM/PM spellings with hours alone, colons or decimal points.

The Python data-unit suffix matcher accepts attached forms such as `222kb/s`, `222KB/s`, `222Mbps`, and `222KiB`, so the existing plain-number threshold applies. Identifier and path boundaries remain excluded.
