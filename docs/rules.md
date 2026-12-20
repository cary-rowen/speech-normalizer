# Recognition rules

Recognition depends on the written expression and its immediate context. The output language does not establish an input date convention, currency or unit. When the recognizer rejects a candidate, it preserves the candidate instead of reading a valid-looking fragment inside it.

These are supported conventions, not a proof that arbitrary prose has only one meaning. Use [explicit values](integration.md#supply-known-semantics) when the caller knows more than the text provides.

## Supported and unchanged forms

| Rule | Recognized examples | Unchanged or treated differently |
| --- | --- | --- |
| Number | `12.50`, `.5`, `1,234.50`, `164.50 KB/s` | Invalid grouping such as `1,23`; scientific notation; numbers inside identifiers and paths |
| Version | `0.1.12`, `v1.2`, `version 3.10`, `package-0.1.12.zip` | Bare IPv4-shaped text; malformed or arithmetic version chains |
| Money | `USD 12.05`, `100元`, `１００．５０元` | Unmapped `$12`; conflicting currencies; unknown scales and ambiguous word suffixes |
| Date | `2026-03-04`, `2026/03/04`, `2026年3月4日`, `3月4日`, `29/02/2024` | `03/04/2026` is ambiguous; `2026.03.04` is dotted text, read as a version; partial year/month labels use ordinary number policy |
| Time | `08:05 AM`, `8.05 PM`, `12点30分`, `12點30分` | Bare `08:05`, `12:30.5`, a lone `2点` or `3时`, labels beginning a longer word |
| Duration | `elapsed 01:30`, `耗时1时30分` | A colon alone does not establish elapsed time |
| Date-time | `2026-03-04T08:05Z`, `2026-03-04T08:05+08:00` | Invalid dates, invalid offsets, combined ISO and AM/PM forms |
| Percent / per mille | `12.5%`, `10％`, `0.5‰` | Malformed numbers and arithmetic/range chains such as `10%-20.5%` |
| Temperature | `25℃`, `-3.5℃`, `1.00℉` | Bare degree signs and ambiguous ranges such as `10℃ -20℃` |
| Ratio | `ratio 3:2`, `score 2:1`, `比例3:2` | A bare colon does not distinguish a clock, ratio or citation |

Time ranges (`08:00–09:30`) and elapsed/total pairs (`1:02 / 3:45`) remain unchanged. Use explicit `Pair` values to read them. The `time_range` and `progress` rule names are retained for compatibility.

## Numbers and versions

`spell_from` counts digits in the integer part, excluding signs and grouping commas. It affects ordinary integers and decimal integer parts. Fractional digits keep trailing zeros; version components always spell each digit, including leading zeros.

At threshold 2, `164.50 KB/s` reads `一 六 四 点 五 零 KB/s`; at threshold 4, it reads `一百六十四 点 五 零 KB/s`. Attached data units such as `222kb/s`, `222Mbps` and `222KiB` follow the same policy. Bare `b`/`B` can be an identifier and is not a unit hint. Chinese scale text without a complete currency, such as `1000万人`, stays unchanged.

Three or more dotted components can establish a version. The labels `v`, `version`, `build`, `release` and `版本` also allow two components. A product name alone does not. Four components each in the IPv4 range stay unchanged unless a version label is present. Version reading preserves written components; it does not validate SemVer or interpret prerelease/build suffixes.

Python's default API accepts Unicode decimal digits and supported fullwidth separators. Kotlin, and Python with `preserve_unicode_numbers=True`, preserve unsupported Unicode and mixed-width forms. Supported Unicode money remains an exception with explicit grammar. See the [shared contracts](../tests/README.md) for both readings and preservation cases.

## Money

Supported currencies are CNY, USD, HKD, EUR, GBP and JPY. Configure ambiguous symbols through `currencies`; output locale does not resolve them. `$12 HKD` explicitly selects Hong Kong dollars, while `USD 12 EUR` is rejected. Ordinary nouns such as `dollar` and `pound` do not uniquely identify a currency.

- Grouping commas must delimit groups of three. `¥0,100` and `1.234,56 EUR` are rejected. Chinese `，` is punctuation, not a grouping separator.
- Supported scales are 万/萬, 亿/億, 万亿/萬億 and English thousand/million/billion/trillion. Unknown abbreviations such as `m` and plural scale words are rejected.
- A monetary suffix needs a word boundary. `3圆形`, `222元件` and `0.6元数据` use ordinary number policy, not monetary units. `3.4美元购买` does not establish an amount boundary; separate the amount or supply `Money`.
- Unknown trailing words, scales and minor units are preserved. `¥2.5　万` is supported, while `¥2.5　万左右`, `$50 cents` and `Pay $12.50 today` remain unchanged. Whitespace alone is not sufficient to resolve these cases; punctuation or an explicit value establishes the boundary.
- Textual ranges require independently resolved, matching currencies and ascending amounts. With different scales, both endpoints also need a unit: `5000元～1万元` is explicit; `1～2万元` and `¥5000～1万元` are not. No currency or scale is inherited from another endpoint. A hyphen is not interpreted as a range because it can mean subtraction.
- Decimal string operations preserve precision. Fractional units follow the currency: CNY uses 元/角/分; JPY has no fractional currency unit. Excess fractional digits are read without rounding. Expanded scales discard only insignificant fractional zeros.

## Dates, clocks and context

Full numeric dates require a valid calendar date and a consistent separator. Day-first and month-first forms need an unambiguous order. A lone `2026年` or `2026年12月` may describe elapsed years or months, so it follows ordinary number policy. Chinese month/day dates such as `3月4日` are supported; an omitted year is validated against a leap year.

Clocks need AM/PM or standalone hour/minute labels. `12时30分配` does not establish a clock because the unit can begin a word. Bare Chinese hour labels, including `半` and `整`, follow ordinary number policy. `12:30.5` stays whole rather than exposing a `12:30` prefix.

Duration and ratio labels are checked within the preceding 24 Unicode code points. Duration labels include `duration`, `elapsed`, `remaining`, `countdown`, `时长`, `耗时` and `剩余时间`; explicit hour units retain their meaning. Ratio labels include `ratio`, `score`, `odds`, `比例`, `比值` and `比分`. The exact label patterns are in [parsing.py](../speech_normalizer/parsing.py) and generate the Kotlin equivalents.

English years use cardinal readings. Chinese clocks include `整` at exact hours; negative Celsius temperatures use `零下`. These are wording choices, separate from input recognition.

## Protected text and caller intent

URLs, email addresses, paths, address-like forms and identifier boundaries protect their embedded digits. Protection includes `scheme://` addresses with custom schemes. `id12:30`, `08:05Zoom` and `https://example.org/v1.2.3` must not expose independently read numbers.

The caller must preserve gaps and rejected spans, honor explicit annotations, and avoid scanning generated speech again. NVDA may already have replaced punctuation or dictionary entries; Android may receive `TtsSpan` and `LocaleSpan`. Equal rules cannot make different preprocessed inputs identical. Punctuation pronunciation is outside this library.

## Sources and policy

- Numeric and currency wording draws on pinned Unicode CLDR [number rules](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf), [currency data](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/supplementalData.xml) and [day periods](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/dayPeriods.xml).
- [RFC 3339 §5.6](https://www.rfc-editor.org/rfc/rfc3339#section-5.6) specifies the Internet date form. Other conventions exist, including CLDR's [German dotted dates](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main/de.xml). Keeping dotted text out of automatic calendar interpretation is this library's policy.
- [SemVer 2.0.0](https://semver.org/spec/v2.0.0.html) defines version syntax and ordering, not spoken wording. Digit spelling is a library choice.
- [SSML 1.1 say-as](https://www.w3.org/TR/speech-synthesis11/#S3.1.9) and [Android TtsSpan](https://developer.android.com/reference/android/text/style/TtsSpan) separate semantic intent from source text. Python's structured values provide this distinction without an SSML parser.
- AM/PM forms also draw on [NeMo's time grammar](https://github.com/NVIDIA/NeMo-text-processing/blob/f884147ccf39f2ccac3485288ce1246f15c5bf98/nemo_text_processing/text_normalization/en/taggers/time.py).
