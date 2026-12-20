# Consumer Verification

This directory verifies **installed/published artifacts** independently of the repository source test suites (`tests/` and `kotlin/src/test/`). `python -m unittest discover -s tests -v` does not run these checks because they require pre-built or published artifacts.

## Python wheel consumer

Install the built wheel into a clean environment (never editable `-e`), then run in isolated mode (`python -I`):

```sh
# From local dist/
python -m pip install --force-reinstall --no-deps --no-index --find-links dist "speech-normalizer==0.1.1"
python -I tests/consumers/python/verify_consumer.py --expected-version 0.1.1

# Or from the public simple index
python -m pip install --force-reinstall --no-deps --index-url https://cary-rowen.github.io/speech-normalizer/simple/ "speech-normalizer==0.1.1"
python -I tests/consumers/python/verify_consumer.py --expected-version 0.1.1 --shared-dir tests/shared
```

`--expected-version` defaults to the repository root `VERSION` file when omitted.

## Kotlin/JVM Maven consumer

`tests/consumers/kotlin/` is a standalone Gradle project (JDK 17, Kotlin 2.3.20) with no project dependency on `kotlin/`. It resolves `io.github.cary-rowen:speech-normalizer` exclusively from `-PrepositoryUrl` (defaulting to `kotlin/build/repository`) and resolves `kotlin-stdlib` and JUnit exclusively from Maven Central.

```sh
# Against local Maven staging (kotlin/build/repository)
gradle -p tests/consumers/kotlin test --no-daemon --max-workers=1 --refresh-dependencies -PnormalizerVersion=0.1.1

# Against the public Maven repository
gradle -p tests/consumers/kotlin test --no-daemon --max-workers=1 --refresh-dependencies \
	-PrepositoryUrl=https://cary-rowen.github.io/speech-normalizer/maven/ \
	-PnormalizerVersion=0.1.1
```

`-PnormalizerVersion` defaults to the repository root `VERSION` file when omitted.
