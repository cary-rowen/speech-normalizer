# Integration and API

## Python installation

Install a pinned wheel from the public index:

```sh
python -m pip install --index-url https://cary-rowen.github.io/speech-normalizer/simple/ speech-normalizer==0.2.0
```

For a requirements file that also uses PyPI dependencies, use a direct wheel URL without changing its package index:

```text
speech-normalizer @ https://cary-rowen.github.io/speech-normalizer/packages/0.2.0/speech_normalizer-0.2.0-py3-none-any.whl
```

No login or registry token is required. Each version's [source commit and SHA-256 manifest](https://cary-rowen.github.io/speech-normalizer/releases/0.2.0.json) covers both Python and Kotlin artifacts. Pin the same version on both platforms. These packages are hosted on GitHub Pages; they are not PyPI or Maven Central releases.

Source installations remain supported: `python -m pip install .`, or a Git dependency pinned to a full commit hash.

Import public functions and value types from `speech_normalizer`. The internal recognition and parsing modules supply the implementation and generated Kotlin grammar.

## Python text operations

```python
normalize(text, locale, *, currencies=None, spell_from=17,
          preserve_integers=False, enabled_rules=None,
          preserve_unicode_numbers=False, spell_digits=None) -> str

scan(text, *, currencies=None, enabled_rules=None,
     preserve_unicode_numbers=False) -> Iterator[Span]

read(value, locale, *, spell_from=17, preserve_integers=False,
     spell_digits=None) -> str
```

| Parameter | Meaning |
| --- | --- |
| `locale` | An exact supported tag from the table below. It selects output wording, not the input date convention or currency. |
| `currencies` | A symbol-to-code mapping, such as `{"$": "USD", "¥": "CNY"}`. Explicit compatible currency labels take precedence. An unresolved symbol leaves the amount unchanged. |
| `spell_from` | Integer digit count at which ordinary numbers, unlabeled dotted numbers (`DottedNumber`), and individual IPv4 octets spell their digits. Commas and signs do not count. Defaults to 17; fractional and explicit `Version` digits always spell, while money/date/time/percent/temperature wording is independent. |
| `preserve_integers` | Leave ordinary integers below the threshold unchanged, including leading zeros. With the default `False`, read them as numbers and spell leading-zero forms. |
| `preserve_unicode_numbers` | Preserve unsupported Unicode and mixed-width numeric forms. Explicitly supported Unicode money still normalizes. Set `True` to match Kotlin's policy. |
| `enabled_rules` | `None` for all rules; a collection for selected rules; an empty collection to keep all text. Python only. |
| `spell_digits` | Optional callback `(digits: str) -> str` called with each nonempty ASCII digit sequence (`[0-9]+`) that is spelled digit by digit (over-threshold or >16-digit integers, fractional digits, explicit `Version` components, spelled `DottedNumber` and `IPv4` segments, and Chinese/Cantonese date years). Cardinal/ordinal quantities and preserved text are not passed to the callback. Defaults to `None` (built-in language words). |

```pycon
>>> from speech_normalizer import normalize
>>> normalize("3.14; v1.12; 100%", "zh-CN", spell_digits=lambda d: " ".join(d))
'三 点 1 4; v1 点 1 2; 百分之一百'

```

| Language | Accepted tags |
| --- | --- |
| Mandarin | `zh-CN`, `zh_CN`, `zh`, `zh-Hans` |
| Cantonese | `yue-Hant-HK`, `yue`, `zh-HK`, `zh_HK` |
| US English | `en-US`, `en_US`, `en` |

Unsupported locale tags and unknown rule names raise `ValueError`. A single string passed as `enabled_rules` raises `TypeError`; use a collection. Invalid explicit values are rejected at construction or when read. Rejected text candidates stay unchanged. Validation in `scan` runs when its iterator is consumed.

### Select rules

Available names: `number`, `version`, `ipv4`, `money`, `date`, `time`, `duration`, `datetime`, `percent`, `temperature`, `ratio`, `time_range`, `progress`. `Rule` is the exported type for these names; `ALL_RULES` is their frozen set.

```pycon
>>> from speech_normalizer import ALL_RULES, normalize
>>> normalize("USD 12.05; 42", "en-US", enabled_rules=ALL_RULES - {"number"})
'twelve US dollars five cents; 42'

```

A disabled expression remains whole; its digits are not reconsidered under another rule. `datetime` controls the entire date-time.

Version 0.2.0 narrows automatic recognition. Existing value types, `read(...)` and rule names remain available. The following scanning changes are intentional:

- Unlabeled three-or-more-segment dotted numbers (such as `0.1.12` and bare `192.168.10.1`) yield `DottedNumber` under the `number` rule, not `version` or `ipv4`.
- `ipv4` applies only to explicit network contexts (URI hosts and canonical `:port` / `/prefix` endpoints, rejecting multi-digit leading zeros).
- `version` applies only to explicitly labeled versions (`v`, `version`, `build`, `release`, `版本`), which keep digit-by-digit reading.
- Automatic scanning no longer infers free-text `Pair` ranges, keyword-driven `duration` or `ratio`, `time_range`, `progress`, or year-last dates. The `duration`, `ratio`, `time_range` and `progress` rule names remain accepted in `ALL_RULES` for API compatibility.
- Callers that pass a narrow `enabled_rules` subset (for example `{"ipv4"}`, `{"version"}`, `{"duration"}` or `{"ratio"}`) will see fewer automatic matches than before; use `number` for unlabeled dotted numbers and bare colon/date fields, or call `read` with explicit values. `read` is independent of rule selection.

### Supply known semantics

Use decimal strings rather than binary floating-point values. Dates use one-based months; time-zone offsets are minutes from UTC.

```pycon
>>> from speech_normalizer import Date, Duration, Money, Pair, Time, Version, read
>>> read(Money("12.05", "USD"), "en-US")
'twelve US dollars five cents'
>>> read(Date(2026, 3, 4), "zh-CN")
'二 零 二 六年三月四日'
>>> read(Duration(minutes=1, seconds="30"), "zh-CN")
'一分三十秒'
>>> read(Version(("0", "1", "12")), "en-US")
'zero dot one dot one two'
>>> read(Pair(Time(8, 5), Time(9, 30), "to"), "zh-CN")
'八点零五分至九点三十分'

```

The [value types](../speech_normalizer/values.py) also include `Number`, `DottedNumber`, `IPv4`, `DateTime`, `Percent`, `Temperature` and `Ratio`. `Pair` joins time, duration, money, percent or number values with `"to"` or `"of"`. Supplying a value asserts its meaning; it does not ask the recognizer to infer that meaning from text.

### Keep source ranges

`scan` yields ordered, nonoverlapping `Span(start, end, value)` objects. `start` is inclusive and `end` exclusive. Copy all gaps and every span with `value is None`. Do not rely on a fixed number of spans or on plain text being returned as a single span.

For example, a host can render recognized values while retaining the original ranges:

```pycon
>>> from speech_normalizer import read, scan, separate_words
>>> source = "💬 USD 12.05; 08:05"
>>> output, cursor = [], 0
>>> for span in scan(source):
... 	output.append(source[cursor : span.start])
... 	raw = source[span.start : span.end]
... 	if span.value is None:
... 		output.append(raw)
... 	else:
... 		left = source[span.start - 1 : span.start] if span.start else ""
... 		right = source[span.end : span.end + 1]
... 		output.append(separate_words(read(span.value, "en-US"), left, right))
... 	cursor = span.end
>>> output.append(source[cursor:])
>>> "".join(output)
'💬 twelve US dollars five cents; zero eight:zero five'

```

In the default Python mode above (`preserve_integers=False`), the bare colon fields `08` and `05` follow ordinary number policy and spell leading zeros. With host-style `preserve_integers=True` and `spell_from=4` (matching Kotlin below), `08:05` stays unchanged while `USD 12.05` still normalizes.

Python offsets count Unicode code points. If passing them to an API using UTF-16, convert against the original source: `len(source[:offset].encode("utf-16-le")) // 2`. Rendering changes text length; output indices cannot replace source indices.

## Gradle setup

Add the repository to the host's `settings.gradle.kts`:

```kotlin
dependencyResolutionManagement {
	repositories {
		maven("https://cary-rowen.github.io/speech-normalizer/maven/") {
			content { includeGroup("io.github.cary-rowen") }
		}
		mavenCentral()
	}
}
```

Add the dependency inside the consuming module's `dependencies` block:

```kotlin
implementation("io.github.cary-rowen:speech-normalizer:0.2.0")
```

The artifact includes Kotlin metadata and a sources JAR. It targets Java 17 and is compiled with Kotlin 2.3.20; the consumer check uses that compiler and Gradle 9.1.0. Android applications targeting API levels below 26 need core library desugaring for `java.time`. The library has no Android framework dependency. Keep the host's Java and Kotlin bytecode targets aligned at 17.

### Build from source

Check out the repository at `vendor/speech-normalizer` in your project. In the root `build.gradle.kts`, supply the Kotlin JVM plugin (merge with existing plugin declarations):

```kotlin
plugins {
	id("org.jetbrains.kotlin.jvm") version "2.3.20" apply false
}
```

Use the same Kotlin plugin version across the host build. In `settings.gradle.kts`, include the module:

```kotlin
include(":speech-normalizer")
project(":speech-normalizer").projectDir = file("vendor/speech-normalizer/kotlin")
```

The host settings need `gradlePluginPortal()` for plugin resolution and `mavenCentral()` for dependencies. The included module's own settings are used only when building it independently.

In a Kotlin/JVM consuming module's `build.gradle.kts`:

```kotlin
dependencies {
	implementation(project(":speech-normalizer"))
}
java {
	sourceCompatibility = JavaVersion.VERSION_17
	targetCompatibility = JavaVersion.VERSION_17
}
kotlin.compilerOptions.jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17)
```

In an Android module, put the Java compatibility settings in `android.compileOptions`; keep the dependency, Kotlin target and API < 26 `java.time` desugaring note above.

### Kotlin operations

`TextFormats.normalize(text, chinese, spellFrom = 17, currencies = emptyMap())` returns a complete string; an overload also accepts `spellDigits: ((String) -> String)?` to customize spelled ASCII digit sequences (`[0-9]+`) without affecting cardinal quantities or preserved text. `chinese = true` selects Mandarin and `false` selects US English. Its policy matches Python with both `preserve_integers=True` and `preserve_unicode_numbers=True`.

For custom routing, `TextFormats.find(text, currencies)` returns ordered `Match` objects with UTF-16 `start`/`end` offsets. Standalone ordinary integers are omitted: leave them to the engine or apply the host's digit threshold in the gaps. Ordinary-number pieces of separator expressions are included, so the host can preserve their source offsets and the intervening punctuation. Use `normalize` if that custom handling is unnecessary.

```kotlin
val source = "💬 USD 12.05; 08:05"
val spoken = buildString {
	var cursor = 0
	for (match in TextFormats.find(source)) {
		append(source, cursor, match.start)
		append(match.render(chinese = false) ?: source.substring(match.start, match.end))
		cursor = match.end
	}
	append(source, cursor, source.length)
}
// 💬 twelve US dollars five cents; 08:05
```

A null reading preserves the entire match, even when `numeric` is true. `numeric = false` identifies protected nonnumeric text such as a URL. `match.chinese` only signals that the matched source contains Han characters; the caller still chooses the rendering language. `render` also has an overload accepting `spellDigits: ((String) -> String)?` and already separates generated Latin words from neighboring source letters.

`NumberWords(chinese, spellDigits = null)` supplies lower-level rendering for callers with known semantics, such as Android `TtsSpan`. It does not recognize text or apply the host's integer threshold. Its `date` month is zero-based (`0..11`) and weekday uses `Calendar` numbering (`1..7`, Sunday first). When `spellDigits` is `null`, these helpers retain English cardinal hyphens and compact Chinese decimal wording; when provided, spelled ASCII digit sequences (`spellDigits`, `version`, `decimal`, `quantity`, Chinese `date` years and >16-digit cardinals) delegate to the callback. Use `TextFormats.normalize` or `Match.render` for the shared Python/Kotlin text-normalization contract.

### Speech-engine integration

Handle explicit annotations and user dictionary substitutions before automatic normalization. On Android, render supported `TtsSpan` values and honor `LocaleSpan` routing; do not scan that generated speech again. In NVDA, preserve character mode and text already processed by the user's speech settings.

Symbol names and punctuation levels belong to the host's punctuation layer. A TTS engine may omit a raw `#` even though this library preserved it. A successful text comparison does not establish its audible pronunciation.
