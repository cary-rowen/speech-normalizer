# Publishing a version

Packages are served anonymously from GitHub Pages:

- Python index: `https://cary-rowen.github.io/speech-normalizer/simple/`
- Maven repository: `https://cary-rowen.github.io/speech-normalizer/maven/`
- Maven coordinates: `io.github.cary-rowen:speech-normalizer:<version>`

The registries share one release tag, commit and root `VERSION`. They require no PyPI, Sonatype or consumer credentials. GitHub Pages is the delivery dependency; callers can mirror the standard package directories if needed. A release manifest at `releases/<version>.json` records the commit and artifact SHA-256 values.

## Maintainer steps

1. Update `VERSION` and the pinned examples in `README.md` and `docs/integration.md`. Use three numeric components without leading zeros.
2. Merge the change after Tests passes. It checks the Python source archive, installed wheel, Kotlin source suite, and an independent Gradle consumer of the staged Maven publication.
3. Tag that main-branch commit with `v<VERSION>` and push the tag. The Publish workflow runs the same checks, appends both package formats to the `gh-pages` branch, and deploys them together.
4. Confirm the public index and Maven artifact resolve before announcing the version. A workflow rerun is allowed only for identical artifact bytes and source commit; changes require a new version.

Repository setup requires GitHub Pages with **GitHub Actions** as its build source. The workflow uses the repository's `GITHUB_TOKEN` and Pages OIDC permissions; it does not use long-lived publishing secrets. Only tag builds from commits on `main` may publish. Existing package paths are checked before any write; older versions stay available. The Python index includes SHA-256 fragments, and Maven publications include standard checksums. These detect corruption; they are not an independent signing identity.

## Build without publishing

```sh
python -m pip install ".[dev]"
python -m build --outdir build/distribution/python
gradle -p kotlin test publishLibraryPublicationToStagingRepository --no-daemon --max-workers=1
python tools/build_repository.py --python-dist build/distribution/python --maven-repo kotlin/build/repository --output build/distribution/site --revision <full-commit>
```

Set `SOURCE_DATE_EPOCH` to the tagged commit's Unix timestamp for repeatable wheel timestamps. Gradle archives omit file timestamps and use reproducible entry ordering. Setuptools source archives still contain build timestamps, and toolchain upgrades may change any artifact. Retry failed publication jobs using the existing tested artifacts; rebuilding an already published version may be rejected by the immutable-file check. `tests/consumers/README.md` explains checks against installed dependencies and can be used with the public repository after deployment.

The source archive includes this documentation, test fixtures, the Kotlin source project and release tooling. Wheel/JAR runtime behavior and host-specific punctuation, annotations, voice routing and playback contracts are unchanged by distribution.
