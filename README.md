# speech-normalizer

Convert numeric expressions into spoken text. Requires Python 3.11 or later, with no runtime dependencies.

The caller selects the language and handles voice routing, punctuation, synthesis and playback.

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

- `normalize(text, locale, *, currencies=None, spell_from=17, enabled_rules=None)` returns spoken text in one language.
- `scan(text, *, currencies=None, enabled_rules=None)` yields ordered, nonoverlapping `Span(start, end, value)` objects. Copy whitespace gaps and spans with `value=None` unchanged. Offsets count Python Unicode code points; Android callers must convert to UTF-16 offsets.
- `read(value, locale, *, spell_from=17)` reads a recognized or explicitly supplied value. The [value types](speech_normalizer/values.py) cover numbers, money, dates, times, durations, percentages, ratios and pairs.

## Selecting rules

`enabled_rules=None` enables all rules. Pass a collection of names to select rules, or an empty collection to preserve all text. Unknown names raise `ValueError`.

```python
from speech_normalizer import ALL_RULES, normalize

normalize("USD 12.05 at 08:05", "en-US", enabled_rules={"money"})
# twelve US dollars five cents at 08:05
normalize("USD 12.05 and 42", "en-US", enabled_rules=ALL_RULES - {"number"})
# twelve US dollars five cents and 42
```

Names: `number`, `money`, `date`, `time`, `duration`, `datetime`, `percent` (including per mille), `ratio`, `time_range` and `progress` (elapsed / total duration). Composite rules are independent: `datetime` controls the entire date-time, `time_range` the entire range, and `progress` the entire pair.

Disabled expressions stay intact, including their digits and punctuation; `scan()` returns them with `value=None`. `read()` always reads the explicit value supplied by the caller. The exported `Rule` type lists the accepted names for type checking.

## Languages and formats

| Language | Locale | Aliases |
| --- | --- | --- |
| Mandarin | `zh-CN` | `zh`, `zh_CN`, `zh-Hans` |
| Cantonese | `yue-Hant-HK` | `yue`, `zh-HK`, `zh_HK` |
| US English | `en-US` | `en`, `en_US` |

Unsupported locale tags and invalid explicit values raise `ValueError`. Recognized expressions that cannot be resolved, such as `03/04/2026` or an unmapped `$12`, retain their original text.

- **Numbers:** decimal points and three-digit comma grouping, including Unicode decimal digits. Leading zeros and integers longer than 16 digits are read digit by digit. `spell_from` lowers this threshold for plain numbers only.
- **Money:** CNY, USD, HKD, EUR, GBP and JPY, with regular or nonbreaking spaces. Map ambiguous symbols (`$`, `¥`, `￥`, `£`) through `currencies`. An explicit currency takes precedence: `$12 HKD` means Hong Kong dollars. Conflicting labels (`USD 12 EUR`), comma decimals (`1.234,56 EUR`) and scale suffixes (`$1.5m`) remain unchanged. Excess fractional digits are read without rounding.
- **Dates:** year-first numeric forms and Chinese calendar notation. Day-first or month-first forms require an unambiguous order. Use `Date(year, month, day)` to supply the meaning explicitly.
- **Time and duration:** `HH:MM`, `1 PM` and `2.30 p.m.` are clocks; `2.30` alone is a decimal. `duration`, `elapsed`, `remaining` and their Chinese equivalents identify durations within the preceding 24 characters. `MM:SS / MM:SS` represents playback progress. Explicit units keep their meaning: `耗时1时30分` is one hour and thirty minutes.
- **Time ranges and zones:** use `–`, `~`, `至`, `到` or a spaced hyphen for ranges. `08:05-05:00` remains ambiguous; an ISO date-time or `Time(8, 5, utc_offset=-300)` supplies the offset in signed minutes.
- **Percentages and ratios:** `%` and `‰` mark percentages and per mille. `ratio`, `score`, `odds`, `比例`, `比值` or `比分` distinguish a ratio from a clock.

English years use cardinal readings, such as "two thousand twenty six". Chinese clocks include "整" at exact hours; amounts retain a zero major unit, as in "零元五分". The [language corpus](tests/cases) contains further examples and unsupported formats.

## Development

```sh
python -m pip install ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pyright
python -m unittest discover -s tests -v
```

`recognize.py` defines token boundaries, `parsing.py` validates their meaning, and `verbalize.py` dispatches readings to `languages/`. `core.py` supplies `scan()` and `normalize()`; `values.py` and `currencies.py` hold shared types and currency data.

For a new language, implement the reading functions in `languages/`, register its locale tags in `verbalize.py`, and add input/output cases under `tests/cases/`. Include ambiguous inputs, cite the reading rules, and have language-specific readings reviewed by speakers of that language.

## References

- [Unicode CLDR number rules](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf): cardinal and decimal readings for `zh`, `yue` and `en`.
- CLDR [currency data](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/supplementalData.xml) and [spacing](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main/root.xml): currency codes, fractional digits and nonbreaking spaces.
- [CLDR day periods](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/dayPeriods.xml) and [locale names](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main): Chinese time-of-day boundaries and wording.
- [Android TtsSpan](https://developer.android.com/reference/android/text/style/TtsSpan): explicit speech annotations, including the distinction between time and duration.
- [NVIDIA NeMo time rules](https://github.com/NVIDIA/NeMo-text-processing/blob/f884147ccf39f2ccac3485288ce1246f15c5bf98/nemo_text_processing/text_normalization/en/taggers/time.py): AM/PM spellings with hours alone, colons or decimal points.
