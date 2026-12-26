# Recognition rules

Recognition depends on the written expression and its immediate context. The output language does not establish an input date convention, currency or unit. When the recognizer rejects a candidate, it preserves the candidate instead of reading a valid-looking fragment inside it.

These are supported conventions, not a proof that arbitrary prose has only one meaning. Use [explicit values](integration.md#supply-known-semantics) when the caller knows more than the text provides.

## Supported and unchanged forms

| Rule | Recognized examples | Unchanged or treated differently |
| --- | --- | --- |
| Number | `12.50`, `.5`, `1,234.50`, `164.50 KB/s`, `3-14`, `3–14`, `1,000-2,000` | Invalid grouping such as `1,23`; scientific notation; numbers inside identifiers and paths; phone-shaped or spaced hyphen pairs such as `1234-5678`, `1000-2000`, `3 - 14` |
| Version | `0.1.12`, `v1.2`, `version 3.10`, `package-0.1.12.zip` | Malformed or arithmetic version chains |
| Money | `USD 12.05`, `100元`, `１００．５０元` | Unmapped `$12`; conflicting currencies; unknown scales and ambiguous word suffixes |
| IPv4 | `192.168.10.1`, `192.168.10.1:8080`, `192.168.10.1/24`, URI hosts | File names, identifiers, malformed endpoints, IPv6 |
| Date | `2026-03-04`, `2026/03/04`, `2026年3月4日`, `3月4日`, `29/02/2024` | `03/04/2026` is ambiguous; `2026.03.04` is dotted text, read as a version; partial year/month labels use ordinary number policy |
| Time | `08:05 AM`, `8.05 PM`, `12点30分`, `12點30分` | Bare `08:05`, `12:30.5`, a lone `2点` or `3时`, labels beginning a longer word |
| Duration | `elapsed 01:30`, `耗时1时30分` | A colon alone does not establish elapsed time |
| Date-time | `2026-03-04T08:05Z`, `2026-03-04T08:05+08:00` | Invalid dates, invalid offsets, combined ISO and AM/PM forms |
| Percent / per mille | `12.5%`, `10％`, `0.5‰`, `3–14%`, `3-14%`, `3%–14%`, `3–14‰` | Malformed numbers, descending/equal pairs (`50%-10%`), spaced ASCII `-` (`3 - 14%`), signed ASCII `-` (`-3-14%`), mixed or conflicting units (`3%–14‰`, `10%℃`, `10%°`, `℃10%`, `3-14%℃`), and 3+ chains (`3–14–20%`) |
| Temperature / degrees | `25℃`, `-3.5℃`, `1.00℉`, `-18°`, `45°` | Compound units and coordinates such as `18°C`, `45°30′`; ambiguous ranges such as `10℃ -20℃` |
| Ratio | `ratio 3:2`, `score 2:1`, `比例3:2` | A bare colon does not distinguish a clock, ratio or citation |

Time ranges (`08:00–09:30`) and elapsed/total pairs (`1:02 / 3:45`) remain unchanged. Use explicit `Pair` values to read them. The `time_range` and `progress` rule names are retained for compatibility.

## Numbers and versions

`spell_from` counts digits in the integer part, excluding signs and grouping commas. It affects ordinary integers and decimal integer parts. Fractional digits keep trailing zeros; version components always spell each digit, including leading zeros.

| Input category | Number policy |
| --- | --- |
| Ordinary numbers, including valid two-operand `/` pairs | Apply the threshold to each integer part; preserve the slash and its spacing without inferring a fraction, date or progress value |
| IPv4 | Apply the threshold to each octet; always spell leading zeros |
| Explicit dates, clocks, amounts, percentages and ranges | Keep their semantic readings; a plain-number threshold does not turn `100%` into individual digits |
| Paths, identifiers and rejected compound expressions | Preserve the protected text; do not retry a numeric fragment inside it |

At threshold 2, `16/100`, `16 /100`, `16/ 100` and `16 / 100` all spell both operands. Tight two-operand slash handling only pairs a valid ordinary number with an immediately attached right-hand ordinary number (`16/100`, `16 /100`); whitespace after `/` already separates independent items without claiming right-hand dates, clocks, versions, addresses or amounts (`100 / 2026-03-04`, `16/100 / 2026-03-04`). Calendar recognition still precedes ordinary-number handling, three-or-more tight slash segments (`10/20/30`, `100/200/300`, `03/04/26`) and malformed/compound tails (`16/100.txt`, `16/100+20%`, `16/100-200`, `100MB/200MB`) remain protected whole, and recognized left versions keep their version reading (`1.2.3/100`, `version 1.2/100`). Word-attached signs (`评分-100`, `章节-100`) and tight slash-attached data units (`100MB/200MB`) stay conservatively protected rather than guessing negative labels or unit-pair syntax. The library preserves punctuation; NVDA or Android applies the user's symbol pronunciation and dictionary choices.

At threshold 2, `164.50 KB/s` reads `一 六 四 点 五 零 KB/s`; at threshold 4, it reads `一百六十四 点 五 零 KB/s`. Attached data units such as `222kb/s`, `222Mbps` and `222KiB` follow the same policy. Bare `b`/`B` can be an identifier and is not a unit hint. Chinese scale text without a complete currency, such as `1000万人`, stays unchanged.

Three or more dotted components can establish a version. The labels `v`, `version`, `build`, `release` and `版本` also allow two components. A product name alone does not. Four ASCII decimal components of one to three digits each, all from 0 to 255, establish IPv4 unless a version label is present. Version reading preserves written components; it does not validate SemVer or interpret prerelease/build suffixes.

Python's default API accepts Unicode decimal digits and supported fullwidth separators. Kotlin, and Python with `preserve_unicode_numbers=True`, preserve unsupported Unicode and mixed-width forms. Supported Unicode money remains an exception with explicit grammar. See the [shared contracts](../tests/README.md) for both readings and preservation cases.

### IPv4

IPv4 separators read as “点” / “dot”. Each octet follows `spell_from` independently: at threshold 3, `192.168.10.1` reads “一 九 二 点 一 六 八 点 十 点 一”. Below the threshold an octet reads as a cardinal even when `preserve_integers=True`; leading zeros always spell to preserve the written address. No address lookup or network access occurs.

Valid canonical port numbers (0–65535 without leading zeros), CIDR prefix lengths (0–32 without leading zeros), and URI authority hosts are recognized without changing their suffixes. Trailing sentence punctuation and unmatched closing delimiters around URIs remain outside the protected address; paths, query strings and fragments remain protected. Non-hex labels such as `IP:` or `地址:` may precede an IPv4 address or endpoint, while hex-only prefixes, chained colons, port-plus-CIDR combinations, file/identifier attachments, Unicode operators/digit suffixes, signed addresses and address ranges are not inferred. Out-of-range dotted groups retain the existing version policy; explicit `version` / `v` labels keep version digit spelling on dotted numbers and suppress bare endpoints, without suppressing `scheme://` URIs. Unicode address spellings and IPv6 are outside this rule.


## Numeric and percentage ranges

Numeric and percentage/per-mille ranges produce `Pair(Number, Number, "to")` (under the `"number"` rule) and `Pair(Percent, Percent, "to")` (under the `"percent"` rule). Numeric range endpoints express quantities rather than digit strings, so they read as cardinals/decimals regardless of `spell_from` or `preserve_integers`, while endpoints longer than 16 integer digits still spell safely.

- **Unambiguous separators (`–`, `—`, `~`, `～`)** accept optional horizontal whitespace on either side (`3–14%`, `3 – 14%`, `3– 14%`, `3 –14%`, `10％～20.5％`, `1000–2000`, `3–14`), tightly attached signed endpoints (`-3–14%`, `-10–-2%`, `-5–10`) when the leading sign is not attached to a preceding word character (`涨幅-3–14%` stays unchanged), and both ascending and descending distinct endpoints (`3–14%`, `14–3%`, `50%–10%`, `10–3`). Equal numeric pairs (`10–10`, `0.00–0`) abstain from range wording and preserve the separator while each valid endpoint follows ordinary number policy; equal percentage pairs (`50%–50%`) stay unchanged.
- **Percentage and per-mille ranges** require a unit on the right endpoint (`3–14%`, `3%–14%`, `3–14‰`, `3‰–14‰`). When both endpoints carry units, they must match (`3%–14‰` stays unchanged; under `preserve_unicode_numbers=True` / Kotlin, mixed widths such as `3%–14％` also stay unchanged).
- **Whole-chain fallback and boundary guards**: Multi-element chains (`3–14–20%`, `10–20–30`, `1.2–1.3–1.4`), leading-zero multi-digit endpoints (`03–14%`, `03–14`, `03 - 14`), incomplete expressions (`3-14-`, `3–14%–`, `–14%`), mathematical minus `−` (`U+2212`), fullwidth `－`, and ranges adjacent to arithmetic operators, scales, meridiem markers, temperatures, currencies, versions or clock/date tails (`10%–20% + 30%`, `3-14=-11`, `10-20 million`, `10-20万人`, `3-5 PM`, `3–14℃`, `3–14:30`, `10–12点30分`, `3–12月31日`, `100 - 20 USD`, `version 1.2 - 3`) remain unchanged as whole rejected spans.
- **ASCII hyphen (`-`) trade-offs**: ASCII `-` is heavily overloaded with subtraction, phone numbers, dates, versions and identifiers. Automatic ASCII `-` ranges therefore require tight attachment with no spaces (`3-14%`, `3%-14%`, `3-14`, `50-80`, `3.5-14.2`, `1,000-2,000`), unsigned endpoints (`-3-14%` and `3--14%` stay unchanged), and strictly ascending values (`first < last`). When a bare numeric hyphen pair abstains from `"to"` only because of horizontal spaces (`3 - 14`, `1000 - 2000`, `10.5 - 20.5`), descending order (`10-3`, `200-100`) or equality (`10-10`, `100-100`) — with two valid ordinary-number endpoints and no surrounding structural/unit/date/version/arithmetic contamination — it preserves the separator untouched and applies ordinary `Number` policy (including `spell_from` and decimal reading) to each endpoint, matching `1000-2000` and `1234-5678`. Spaced/descending percentage pairs (`10% - 20%`, `50%-10%`) still return whole rejected spans. Bare ungrouped ASCII `-` integer pairs with leading zeros (`010-12345678`), 3+ segments (`400-123-4567`, `138-0013-8000`), `3-4` widths (`555-1234`), `4-4` widths (`1234-5678`, `1000-2000`, `1950-1960年`) or 5+-digit right endpoints (`400-1234567`) likewise bypass range matching and keep ordinary integer/threshold handling; use grouping commas (`1,000-2,000`), decimals (`3.5-14.2`) or unambiguous separators (`1000–2000`, `1950–1960年`) when a range is intended. Monetary forms with ASCII `-` such as `50-80元/人`, `满100-20元` and `¥531-¥699` remain governed by the money rule below.

These rules capture common range conventions and do not eliminate every ambiguity in unconstrained text (for example, unspaced ASCII subtraction `3-14` in mathematical prose, `1000-2000` vs telephone `1234-5678`, or en-dash sports scores such as `10–3`). Supply explicit `Pair` values when the caller knows the exact semantics.

## Money

Supported currencies are CNY, USD, HKD, EUR, GBP and JPY. Configure ambiguous symbols through `currencies`; output locale does not resolve them. `$12 HKD` explicitly selects Hong Kong dollars, while `USD 12 EUR` is rejected. Ordinary nouns such as `dollar` and `pound` do not uniquely identify a currency.

- Grouping commas must delimit groups of three. `¥0,100` and `1.234,56 EUR` are rejected. Chinese `，` is punctuation, not a grouping separator.
- Supported scales are 万/萬, 亿/億, 万亿/萬億 and English thousand/million/billion/trillion. Unknown abbreviations such as `m` and plural scale words are rejected.
- A monetary suffix needs a word boundary. `3圆形`, `222元件` and `0.6元数据` use ordinary number policy, not monetary units. `3.4美元购买` does not establish an amount boundary; separate the amount or supply `Money`.
- Unknown trailing words, scales and minor units are preserved. `¥2.5　万` is supported, while `¥2.5　万左右`, `$50 cents` and `Pay $12.50 today` remain unchanged. Whitespace alone is not sufficient to resolve these cases; punctuation or an explicit value establishes the boundary.
- Textual ranges require independently resolved, matching currencies and ascending amounts. With different scales, both endpoints also need a unit: `5000元～1万元` is explicit; `1～2万元` and `¥5000～1万元` are not. No currency or scale is inherited from another endpoint. A hyphen is not interpreted as a range because it can mean subtraction.
- Decimal string operations preserve precision. Fractional units follow the currency: CNY uses 元/角/分; JPY has no fractional currency unit. Excess fractional digits are read without rounding. Expanded scales discard only insignificant fractional zeros.

## Degrees and temperatures

A standalone amount with an optional sign followed by `°` is read as degrees: `-18°` becomes `负十八度` / `minus eighteen degrees`. The symbol alone does not specify Celsius or Fahrenheit, so no scale is inferred. This uses the existing `temperature` rule; `℃` and `℉` retain their previous readings. Recognition depends on numeric and unit boundaries, not weather labels. Degree candidates in compound units, degree/minute/second notation, identifiers, ranges, or adjacent arithmetic are left to the caller. Separate numbers outside those candidates retain the ordinary number and threshold policy. A separated single uppercase ASCII letter is conservatively treated as a possible unit symbol; longer words may follow a degree amount.

## Dates, clocks and context

Full numeric dates require a valid calendar date and a consistent separator. Day-first and month-first forms need an unambiguous order. A lone `2026年` or `2026年12月` may describe elapsed years or months, so it follows ordinary number policy. Chinese month/day dates such as `3月4日` are supported; an omitted year is validated against a leap year.

Clocks need AM/PM or standalone hour/minute labels. `12时30分配` does not establish a clock because the unit can begin a word. Bare Chinese hour labels, including `半` and `整`, follow ordinary number policy. `12:30.5` stays whole rather than exposing a `12:30` prefix.

Duration and ratio labels are checked within the preceding 24 Unicode code points. Duration labels include `duration`, `elapsed`, `remaining`, `countdown`, `时长`, `耗时` and `剩余时间`; explicit hour units retain their meaning. Ratio labels include `ratio`, `score`, `odds`, `比例`, `比值` and `比分`. The exact label patterns are in [parsing.py](../speech_normalizer/parsing.py) and generate the Kotlin equivalents.

English years use cardinal readings. Chinese clocks include `整` at exact hours; negative Celsius temperatures use `零下`. These are wording choices, separate from input recognition.

## Protected text and caller intent

URLs, email addresses, paths, address-like forms and identifier boundaries protect their embedded digits. Protection includes `scheme://` addresses with custom schemes. `id12:30`, `08:05Zoom` and `https://example.org/v1.2.3` must not expose independently read numbers.

Callers must preserve gaps and rejected spans, honor host annotations and avoid rescanning generated speech; see [Speech-engine integration](integration.md#speech-engine-integration). Punctuation pronunciation is outside this library.

## Sources and policy

- Numeric and currency wording draws on pinned Unicode CLDR [number rules](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf), [currency data](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/supplementalData.xml) and [day periods](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/dayPeriods.xml).
- [RFC 3339 §5.6](https://www.rfc-editor.org/rfc/rfc3339#section-5.6) specifies the Internet date form. Other conventions exist, including CLDR's [German dotted dates](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/main/de.xml). Keeping dotted text out of automatic calendar interpretation is this library's policy.
- [SemVer 2.0.0](https://semver.org/spec/v2.0.0.html) defines version syntax and ordering, not spoken wording. Digit spelling is a library choice.
- [SSML 1.1 say-as](https://www.w3.org/TR/speech-synthesis11/#S3.1.9) and [Android TtsSpan](https://developer.android.com/reference/android/text/style/TtsSpan) separate semantic intent from source text. Python's structured values provide this distinction without an SSML parser.
- AM/PM forms also draw on [NeMo's time grammar](https://github.com/NVIDIA/NeMo-text-processing/blob/f884147ccf39f2ccac3485288ce1246f15c5bf98/nemo_text_processing/text_normalization/en/taggers/time.py).
