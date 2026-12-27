# speech-normalizer

Convert numbers, amounts, dates and times into text for a speech engine.
Python supports Mandarin, Cantonese and US English. Kotlin/JVM supports Mandarin and US English without an Android dependency.

The library recognizes explicit expressions and supplies readings. Your application owns voice selection, punctuation pronunciation, synthesis and playback. Ambiguous input such as `08:05`, `3-14`, or `03/04/2026` is not guessed as a clock, range or date: its fields follow the ordinary number policy (in host mode with `preserve_integers=True`, short integers stay unchanged). Use an explicit value when your application knows the meaning.

## Python

Requires Python 3.11 or later. There are no runtime dependencies.

```sh
python -m pip install --index-url https://cary-rowen.github.io/speech-normalizer/simple/ speech-normalizer==0.2.0
```

The public package index requires no account or token. Pin the version in your dependency file. For development from a checkout, run `python -m pip install -e ".[dev]"`.

```pycon
>>> from speech_normalizer import Time, normalize, read
>>> normalize("Pay USD 12.05", "en-US")
'Pay twelve US dollars five cents'
>>> normalize("08:05 AM", "zh-CN")
'上午八点零五分'
>>> normalize("08:05", "zh-CN")
'零 八:零 五'
>>> normalize("08:05", "zh-CN", spell_from=4, preserve_integers=True)
'08:05'
>>> read(Time(8, 5), "zh-CN")
'八点零五分'

```

For a TTS application that should keep ordinary integers below its spelling threshold:

```pycon
>>> normalize("42; 1234; 12.50", "en-US", spell_from=4, preserve_integers=True, preserve_unicode_numbers=True)
'42; one two three four; twelve point five zero'

```

## Kotlin/JVM and Android

Add the public Maven repository to your Gradle settings, then add the dependency:

```kotlin
// settings.gradle.kts, inside dependencyResolutionManagement.repositories
maven("https://cary-rowen.github.io/speech-normalizer/maven/") {
	content { includeGroup("io.github.cary-rowen") }
}
mavenCentral()

// Consuming module's build.gradle.kts
dependencies {
	implementation("io.github.cary-rowen:speech-normalizer:0.2.0")
}
```

The library targets JVM 17 and is built with Kotlin 2.3.20. See [Gradle setup](docs/integration.md#gradle-setup) for complete configuration and source-project integration.

```kotlin
import org.speechnormalizer.TextFormats

val spoken = TextFormats.normalize(
	"42; 1234; 12.50",
	chinese = false,
	spellFrom = 4,
)
// 42; one two three four; twelve point five zero
```

This is the same policy as the Python TTS example above. Kotlin does not offer Python's rule selection or Cantonese renderer.

## Integration contract

- Use `normalize` for a complete string. Use Python `scan` or Kotlin `find` when you need source ranges.
- Keep unrecognized text and rejected ranges unchanged. Do not retry their internal digits as separate numbers.
- Map ambiguous currency symbols explicitly, for example `{"$": "USD"}`. Output language does not select a currency.
- Apply user pronunciation choices and explicit speech annotations before automatic rules. Do not normalize their rendered output again.
- Preserve source offsets for highlighting: Python counts Unicode code points; Kotlin counts UTF-16 code units.

## Documentation

- [Integration and API](docs/integration.md): installation, parameters, ranges and explicit values.
- [Recognition rules](docs/rules.md): supported forms, unchanged forms and reading policy.
- [Contributing](CONTRIBUTING.md): code map, generated files and development checks.
- [Tests](tests/README.md): test suites, shared fixtures and performance checks.

Licensed under [GPL-2.0-or-later](COPYING.txt).
