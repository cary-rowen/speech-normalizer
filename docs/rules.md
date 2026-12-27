# Recognition rules

Recognition depends on explicit written structure and immediate boundaries, not speculative prose inference. The output language does not establish an input date convention, currency or unit. When the recognizer rejects a protected or malformed candidate, it preserves the candidate whole instead of reading a valid-looking fragment inside it.

These are supported conventions, not a proof that arbitrary prose has only one meaning. Use [explicit values](integration.md#supply-known-semantics) (`read(...)`) when the caller knows more than the text provides.

## Supported and unchanged forms

| Rule | Recognized examples | Unchanged or treated differently |
| --- | --- | --- |
| Number | `12.50`, `.5`, `1,234.50`, `164.50 KB/s`, `6/100`, unlabeled dotted numbers (`0.1.12`, `192.168.10.1`, `10.0.19045.4046` as `DottedNumber`), safe bare colon fields (`08:05`, `16:9`) and year-last dates (`29/02/2024`, `03/04/2026`) split into ordinary numbers | Invalid grouping (`1,23`); scientific notation; numbers inside identifiers, filenames and paths; malformed separator chains (`192.168..1.1`, `1.2.3.4.5/24`, `12:30.5`) |
| Version | Explicitly labeled versions: `v1.2`, `v1.2.345`, `version 3.10`, `build 2.0`, `release 1.0`, `版本1.2` | Unlabeled dotted strings (`0.1.12` uses neutral `DottedNumber` under `number`); filenames and hyphen-attached suffixes (`package-0.1.12.zip`, `0.1.12-1`, `version 1.2-3`, `1.2.3/100`); version range chains |
| Money | `USD 12.05`, `100元`, `１００．５０元`; independent matching amounts (`¥531-¥699`, `10元到20元`, `10元至20元`, `50元～80元/人`) keeping original connectors | Unmapped `$12`; conflicting currencies (`10元-20美元`); unknown scales and ambiguous word suffixes; omitted left unit (`50-80元`, `满100-20元`) falls back to ordinary numbers; scale-guarded forms (`1～2万元`, `¥1～2万元`) stay protected |
| IPv4 | Explicit network contexts only: URI hosts (`https://192.168.10.1/a`) and canonical endpoints (`192.168.10.1:8080`, `192.168.10.1/24`) without multi-digit leading zeros | Bare 4-part dotted strings (`192.168.10.1` uses neutral `DottedNumber` under `number`); multi-digit leading zeros in URIs/endpoints (`https://192.168.01.1/a`, `192.168.01.1:80`); file names, identifiers, malformed endpoints, IPv6 |
| Date | Year-first numeric calendar dates (`2026-03-04`, `2026/03/04`), Chinese full and month-day dates (`2026年3月4日`, `3月4日`) | Year-last dates (`29/02/2024`, `02/29/2024`, `03/04/2026`, `04/04/2026`) no longer guess day/month order and split into ordinary numbers; `2026.03.04` is a `DottedNumber`; partial year/month labels (`2026年`, `2026年12月`) use ordinary number policy |
| Time | Explicit `AM`/`PM` (`08:05 AM`, `8.05 PM`) and Chinese `点`/`點` clock forms (`12点30分`, `9点2分32秒`, `12點30分`) | Bare `08:05` splits into ordinary numbers; single-character `时`/`時` (`3时15分`, `时长1時30分`) is not recognized as a clock; `12:30.5`, lone `2点`, and labels beginning a longer word stay unchanged or ordinary numbers |
| Date-time | `2026-03-04T08:05Z`, `2026-03-04T08:05+08:00` | Invalid dates, invalid offsets, combined ISO and AM/PM forms |
| Percent / per mille | Standalone quantities (`12.5%`, `10％`, `0.5‰`, `100%`) and independent matching pairs (`5%-15%`, `50%–10%`, `5%～15%`, `3‰–14‰`) keeping original connectors | Omitted left unit (`5-15%`, `3–14%`) degrades to ordinary numbers plus the original `%`/`‰`; mixed/conflicting units (`3%–14‰`, `10%℃`), arithmetic tails (`10%–20% + 30%`), incomplete tails (`3–14%–`) and 3+ chains (`3–14–20%`) stay protected |
| Temperature / degrees | Standalone quantities (`25℃`, `-3.5℃`, `1.00℉`, `-18°`, `45°`) and independent matching pairs (`10℃-20℃`, `10°-18°`) keeping original connectors | Omitted left unit (`10-18°`, `10-18℃`) degrades to ordinary numbers plus the original unit; compound units/coordinates (`18°C`, `45°30′`) and conflicting units (`10℃-20℉`) stay protected |

Free-text automatic recognition does not infer `Pair` ranges, keyword-driven `Duration` (`elapsed 01:30`, `countdown 01:30`, `耗时1时30分`) or `Ratio` (`ratio 3:2`, `比例16:9`), `time_range` (`08:00–09:30`), `progress` (`1:02 / 3:45`), or new explicit-unit Chinese durations (`1小时30分钟`). Use explicit `Duration`, `Ratio` and `Pair` values with `read(...)` when the caller knows the meaning. The `duration`, `ratio`, `time_range` and `progress` rule names remain accepted in `ALL_RULES` for API compatibility.

## Numbers, dotted numbers and versions

`spell_from` counts digits in the integer part, excluding signs and grouping commas. It affects ordinary integers, decimal integer parts, unlabeled `DottedNumber` segments, and `IPv4` octets. Fractional digits keep trailing zeros; explicit `Version` components always spell each digit, including leading zeros.

| Input category | Number policy |
| --- | --- |
| Ordinary numbers, including valid two-operand `/` pairs, bare colon fields, and year-last slash dates | Apply `spell_from` to each numeric field; preserve `/`, `:`, connectors and spacing without inferring a fraction, clock, duration, ratio, range or date |
| Unlabeled 3+ segment dotted numbers (`DottedNumber`, under `number`) | Read separators as “点” / “dot”; apply `spell_from` independently to each segment, always spelling multi-digit leading zeros; no 255/256 octet cliff (`1.2.3.255` and `1.2.3.256` use the same policy) |
| Explicit `IPv4` (URI hosts and canonical `:port`/`/prefix` endpoints, under `ipv4`) | Strict four decimal octets `0..255` without multi-digit leading zeros; apply `spell_from` to each octet; keep port, prefix length and URI path protected |
| Explicit `Version` (`v`, `version`, `build`, `release`, `版本`, under `version`) | Always spell each digit in every component (product convention, independent of `spell_from`) |
| Explicit dates, clocks, amounts, percentages and temperatures | Keep their semantic readings; `spell_from` does not turn `100%` into individual digits |
| Paths, filenames, identifiers and malformed or conflicting compound expressions | Preserve the protected text whole; do not retry a numeric fragment inside it |

At threshold 2, `16/100`, `16 /100`, `16/ 100` and `16 / 100` all spell both operands. Tight two-operand slash handling only pairs a valid ordinary number with an immediately attached right-hand ordinary number (`16/100`, `16 /100`); whitespace after `/` separates independent items without claiming right-hand dates, clocks, versions, addresses or amounts (`100 / 2026-03-04`, `16/100 / 2026-03-04`). Calendar recognition still precedes ordinary-number handling. Three-or-more tight non-year-last slash segments (`10/20/30`, `100/200/300`, `03/04/26`) and malformed/compound tails (`16/100.txt`, `16/100+20%`, `16/100-200`, `16/100:200`, `100MB/200MB`, `1.2.3/100`, `version 1.2/100`, `1.2.3/24`) remain protected whole. Word-attached signs (`评分-100`, `章节-100`, `涨幅-12.5%`) and tight slash-attached data units (`100MB/200MB`) stay protected.

At threshold 2, `164.50 KB/s` reads `一 六 四 点 五 零 KB/s`; at threshold 4, it reads `一百六十四 点 五 零 KB/s`. Attached data units such as `222kb/s`, `222Mbps` and `222KiB` follow the same policy. Bare `b`/`B` can be an identifier and is not a unit hint. Chinese scale text without a complete currency, such as `1000万人`, stays unchanged.

Unlabeled dotted numbers with three or more components (`0.1.12`, `2026.12.16`, `192.168.10.1`, `10.0.19045.4046`) produce neutral `DottedNumber` values under `number`. They do not switch category at 255/256 and are never split into partial dates or decimals. Explicit version labels (`v`, `version`, `build`, `release`, `版本`) also allow two components (`v1.2`, `version 3.10`) and retain digit-by-digit `Version` spelling as a product convention (SemVer 2.0.0 does not mandate spoken wording). Filenames and symmetrically hyphen-attached technical suffixes (`package-0.1.12.zip`, `NewAISound-0.1.12.nvda-addon`, `file-192.168.10.1`, `0.1.12-1`, `1.2.3-20260101`, `version 1.2-3`, `192.168..1.1`, `1.2.3.4.5/24`) remain protected whole without restarting on an internal numeric prefix.

Python's default API accepts Unicode decimal digits and supported fullwidth separators. Kotlin, and Python with `preserve_unicode_numbers=True`, preserve unsupported Unicode and mixed-width forms. Supported Unicode money remains an exception with explicit grammar. See the [shared contracts](../tests/README.md) for both readings and preservation cases.

### IPv4

Explicit IPv4 recognition (`ipv4` rule) is limited to network authority/endpoint contexts: canonical port numbers (`0..65535` without leading zeros), CIDR prefix lengths (`0..32` without leading zeros), and `scheme://` URI authority hosts. Per RFC 3986 §3.2.2, each octet must be a canonical decimal `0..255` without multi-digit leading zeros; `https://192.168.01.1/a`, `192.168.01.1:80`, and `192.168.01.1/24` stay protected unchanged.

IPv4 separators read as “点” / “dot”. Each octet follows `spell_from` independently: at threshold 3, `192.168.10.1:8080` reads “一 九 二 点 一 六 八 点 十 点 一:8080”. Below the threshold an octet reads as a cardinal even when `preserve_integers=True`. Trailing sentence punctuation and unmatched closing delimiters around URIs remain outside the protected address; ports, CIDR prefixes, paths, query strings and fragments remain protected. Non-hex labels such as `IP:` or `地址:` may precede an IPv4 endpoint, while hex-only prefixes, chained colons, port-plus-CIDR combinations, file/identifier attachments, Unicode operators/digit suffixes, signed addresses and address ranges are not inferred. Explicit `version` / `v` labels suppress bare endpoints without suppressing `scheme://` URIs. No address lookup or network access occurs; Unicode address spellings and IPv6 are outside this rule.

## Connectors and unit non-inheritance

Free-text connectors (`-`, `–`, `—`, `~`, `～`) are never inferred as semantic `"to"` / `"至"` ranges, regardless of digit length, ascending/descending order, equality or horizontal spacing (`表2-8`, `3-14`, `99-1000`, `100-1000`, `GB/T 15834—2011`). Original natural-language words (`至`, `到`, `to`) are preserved verbatim and each side is normalized independently (`10元到20元` → `十元到二十元`, `10元至20元` → `十元至二十元`).

- **Two-endpoint plain numeric pairs**: valid two-endpoint ordinary numeric expressions (`3-14`, `1234-5678`, `555-1234`, `1000-2000`) follow `spell_from` and `preserve_integers`, leaving the original connector and spacing untouched (`3-14` → `3-一 四` at threshold 2, `3-14` at threshold 4).
- **Two independent explicit unit quantities**: across `%`/`‰`, `°`/`℃`/`℉` and money, when both sides carry valid matching units without conflict, each side reads semantically and the original connector stays untouched (`5%-15%` → `百分之五-百分之十五`, `5%～15%` → `百分之五～百分之十五`, `10元-20元` → `十元-二十元`, `¥531-¥699` → `五百三十一元-六百九十九元`, `10℃-20℃` → `十摄氏度-二十摄氏度`, `10°-18°` → `十度-十八度`). The right endpoint does not absorb a binary connector `-` as a unary minus; downstream host symbol rules (such as NVDA's built-in `negative number` symbol rule on `-` after `%`) remain owned by the host.
- **Omitted left unit**: when only the right side carries a suffix unit across `-`/`–`/`—`/`~`/`～` (with optional horizontal whitespace), no unit is inherited leftward and the right side is not half-promoted; both sides degrade to ordinary numbers with original connectors and unit text preserved (`5-15%` → `5-一 五%`, `50-80元` → `五 零-八 零元`, `10-18°` → `一 零-一 八°` at threshold 2; unchanged at threshold 4).
- **Whole-chain protection**: conflicting units (`3%–14‰`, `10%℃`, `10℃-20℉`, `10元-20美元`), scale-guarded money forms (`1～2万元`, `¥1～2万元`, `10-20 million`, `10-20万人`), arithmetic tails (`10%–20% + 30%`), word-attached leading signs (`评分-10 - 20`, `涨幅-3–14%`), malformed double operators (`3--14%`, `10 --20`), incomplete trailing connectors (`3-14-`, `3–14%–`), all 3+ segment connector chains (`3 - 14 - 20`, `10–20–30`, `1.2–1.3–1.4`, `3-14-20%`, `10%–20%–30%`, and unlabeled 3+ segment hyphenated numbers such as `010-123-456` and `138-0013-8000` — outside existing calendar precedence — trading off digit-threshold spelling on unlabeled multi-segment phone numbers rather than guessing phone vs. expression syntax by width or spacing), and unsupported minus operators (`－`, `−`) remain protected whole. Under host mode (`preserve_unicode_numbers=True`), legacy mixed-width pairs (`3%–14％`, `3％–14%`) and non-ASCII-hyphen year-last dates (`29–02–2024`, `29—02—2024`, `29−02−2024`) also remain protected whole.

Supply explicit `Pair` values with `read(...)` when the caller knows the text represents a range.

## Money

Supported currencies are CNY, USD, HKD, EUR, GBP and JPY. Configure ambiguous symbols through `currencies`; output locale does not resolve them. `$12 HKD` explicitly selects Hong Kong dollars, while `USD 12 EUR` is rejected. Ordinary nouns such as `dollar` and `pound` do not uniquely identify a currency.

- Grouping commas must delimit groups of three. `¥0,100` and `1.234,56 EUR` are rejected. Chinese `，` is punctuation, not a grouping separator.
- Supported scales are 万/萬, 亿/億, 万亿/萬億 and English thousand/million/billion/trillion. Unknown abbreviations such as `m` and plural scale words are rejected.
- A monetary suffix needs a word boundary. `3圆形`, `222元件` and `0.6元数据` use ordinary number policy, not monetary units. `3.4美元购买` does not establish an amount boundary; separate the amount or supply `Money`. Explicit `至`/`到` boundaries remain allowed after Chinese currency suffixes so `10元到20元` and `10元至20元` normalize both amounts independently while preserving `到`/`至`.
- Unknown trailing words, scales and minor units are preserved. `¥2.5　万` is supported, while `¥2.5　万左右`, `$50 cents` and `Pay $12.50 today` remain unchanged. Whitespace alone is not sufficient to resolve these cases; punctuation or an explicit value establishes the boundary.
- No currency or scale is inherited across a connector (`1～2万元`, `¥1～2万元`, `¥531–699` stay protected); two independent explicit matching amounts keep their original connector (`5000元～1万元` → `五千元～一万元`, `¥100～¥200` → `一百元～两百元`, `¥531-¥699` → `五百三十一元-六百九十九元`).
- Decimal string operations preserve precision. Fractional units follow the currency: CNY uses 元/角/分; JPY has no fractional currency unit. Excess fractional digits are read without rounding. Expanded scales discard only insignificant fractional zeros.

## Degrees and temperatures

A standalone amount with an optional sign followed by `°` is read as degrees: `-18°` becomes `负十八度` / `minus eighteen degrees`. The symbol alone does not specify Celsius or Fahrenheit, so no scale is inferred. This uses the `temperature` rule; `℃` and `℉` retain their readings. Recognition depends on numeric and unit boundaries, not weather labels. Independent matching degree/temperature pairs (`10°-18°`, `10℃-20℃`) normalize both sides while preserving the connector; omitted left units (`10-18°`, `10-18℃`) degrade to ordinary numbers; compound units, degree/minute/second notation, identifiers, conflicting units, and adjacent arithmetic (`18°C`, `45°30′`, `10℃-20℉`, `10 + 18°`) remain protected. A separated single uppercase ASCII letter is conservatively treated as a possible unit symbol; longer words may follow a degree amount.

## Dates, clocks and colons

Full numeric dates require a year-first valid calendar date and a consistent separator (`2026-03-04`, `2026/03/04`). Slash dates, non-zero-padded dates, omitted seconds/timezones and AM/PM dot clocks (`8.05 PM`) are accepted as product conventions, not RFC 3339 syntax. Year-last dates (`29/02/2024`, `02/29/2024`, `03/04/2026`, `04/04/2026`) are not disambiguated by day/month magnitude or equality and split into ordinary numbers with `/` left to the host. A lone `2026年` or `2026年12月` may describe elapsed years or months, so it follows ordinary number policy. Chinese full and month/day dates (`2026年3月4日`, `3月4日`) are supported; an omitted year is validated against a leap year.

Clocks require explicit `AM`/`PM` (`08:05 AM`, `8.05 PM`) or standalone Chinese `点`/`點` hour/minute labels (`12点30分`, `9点2分32秒`, `12點30分`). Single-character `时`/`時` (`3时15分`, `时长1時30分`) is excluded from `Time` so deleted duration contexts are not misread as clock times. `12点30分外` does not establish a clock because the unit begins a longer word. Bare Chinese hour labels (`2点`, `2点整`) follow ordinary number policy. `12:30.5` and invalid explicit clocks (`008:00 AM`, `12点60分`) stay protected whole.

Keyword windows for duration and ratio are removed: safe bare colon digit sequences (`08:05`, `countdown 01:30`, `ratio 3:2`, `比例16:9`) all split into ordinary `Number` fields with `:` left to the host (under `preserve_integers=True` and `spell_from=4`, short fields stay `08:05`; under Python's default `preserve_integers=False`, they render as `零 八:零 五` / `zero eight:zero five`). Technical address structures (IPv6, MAC, URI hosts and `:port` endpoints) take precedence and remain protected. Tight multi-part connector chains are protected whole (`10~2026-03-04`); a delimiter with horizontal whitespace on both sides can separate an independent date (`10 ~ 2026-03-04`). Two independently recognized valid dates retain their connector and both readings.

English years use cardinal readings. Chinese clocks include `整` at exact hours; negative Celsius temperatures use `零下`. These are wording choices, separate from input recognition.

## Protected text and caller intent

URLs, email addresses, paths, filenames, address-like forms and identifier boundaries protect their embedded digits. Protection includes `scheme://` addresses with custom schemes. `id12:30`, `08:05Zoom`, `package-0.1.12.zip`, `0.1.12-1`, `192.168..1.1`, `1.2.3.4.5/24`, and `https://example.org/v1.2.3` must not expose independently read numbers.

Callers must preserve gaps and rejected spans, honor host annotations and avoid rescanning generated speech; see [Speech-engine integration](integration.md#speech-engine-integration). Punctuation pronunciation is outside this library.

## Sources and policy

- Numeric and currency wording draws on pinned Unicode CLDR [number rules](https://github.com/unicode-org/cldr/tree/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/rbnf), [currency data](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/supplementalData.xml) and [day periods](https://github.com/unicode-org/cldr/blob/dcd3a6bf709b98824148aac44e2417e3fc12ce94/common/supplemental/dayPeriods.xml).
- The Unicode Standard §6.2.4 documents the ambiguity of hyphen-minus and dashes; NIST SP 811 recommends explicit `to` to avoid sign confusion and defines `%` as `0.01`. Removing free-text range inference is this library's product choice.
- [RFC 3339 §5.2 & §5.6](https://www.rfc-editor.org/rfc/rfc3339#section-5.6) documents day/month regional ambiguity and specifies Internet date/time syntax. Keeping dotted text and year-last dates out of automatic calendar interpretation — and accepting slash/non-padded dates and `8.05 PM` — are this library's policy conventions.
- [RFC 3986 §3.2.2](https://www.rfc-editor.org/rfc/rfc3986#section-3.2.2) specifies URI host IPv4 syntax (four decimal octets without multi-digit leading zeros); restricting automatic `IPv4` recognition to explicit network contexts while using neutral `DottedNumber` elsewhere follows that boundary.
- [SemVer 2.0.0](https://semver.org/spec/v2.0.0.html) defines version syntax and ordering, not spoken wording. Digit spelling for explicitly labeled `Version` values is a product convention.
- [SSML 1.1 say-as](https://www.w3.org/TR/speech-synthesis11/#S3.1.9) and [Android TtsSpan](https://developer.android.com/reference/android/text/style/TtsSpan) separate semantic intent from source text. Python's structured values (`read(...)`) provide this distinction without an SSML parser.
- AM/PM forms also draw on [NeMo's time grammar](https://github.com/NVIDIA/NeMo-text-processing/blob/f884147ccf39f2ccac3485288ce1246f15c5bf98/nemo_text_processing/text_normalization/en/taggers/time.py).

### Mandarin 二 and 两

Generated Mandarin cardinal values use 两 in the hundreds and thousands places and for a leading 2 before 万、亿、兆: `2026` → `两千零二十六`, `1200` → `一千两百`, `20000` → `两万`. Tens, units, and a lower group after 零 retain 二: `22` → `二十二`, `120000` → `十二万`, `100020000` → `一亿零二万`. These are the same value readings used by the reference speech engine; 二百 is also a valid reading, but the library consistently chooses 两百.

Digit spelling, decimal fractional digits, explicit years and versions keep 二. The ordinary-number threshold still decides between a value and individual digits. Percentages and amounts retain their explicit value semantics. Kotlin `NumberWords.ordinal` keeps 第二千. Cantonese readings and literal Chinese text are unchanged; this is a formatter policy, not a text substitution or a new recognition rule.

Unicode CLDR separates [cardinal, alternate-two cardinal and ordinal rules](https://github.com/unicode-org/cldr/blob/3d0650797424d10f79250c6b951fcd1d748c3835/common/rbnf/zh.xml). This library uses the bounded place policy above, not the full alternate-two mode (which also changes standalone 2). Shared handwritten examples are in `tests/shared/cardinal-two.tsv`.
