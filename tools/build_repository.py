"""Assemble immutable Python/Maven releases and their public package indexes."""

import argparse
from email.parser import BytesParser
import hashlib
from html import escape
import json
from pathlib import Path
import re
import tarfile
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
MAVEN = Path("maven/io/github/cary-rowen/speech-normalizer")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)")


def build_repository(python_dist: Path, maven_repo: Path, output: Path, version: str, revision: str):
	if not VERSION.fullmatch(version) or not re.fullmatch(r"[0-9a-f]{40}", revision):
		raise ValueError("Expected a three-part version and a full source commit")
	wheel_name = f"speech_normalizer-{version}-py3-none-any.whl"
	sdist_name = f"speech_normalizer-{version}.tar.gz"
	wheel = python_dist / wheel_name
	with ZipFile(wheel) as archive:
		metadata = BytesParser().parsebytes(archive.read(f"speech_normalizer-{version}.dist-info/METADATA"))
		if metadata["Name"] != "speech-normalizer" or metadata["Version"] != version:
			raise ValueError("Python metadata does not match the release")
		if metadata["Requires-Python"] != ">=3.11" or any(
			'extra == "dev"' not in item for item in metadata.get_all("Requires-Dist", [])
		):
			raise ValueError("Unexpected Python runtime requirements")
	with tarfile.open(python_dist / sdist_name) as archive:
		prefix = f"speech_normalizer-{version}/"
		version_file = archive.extractfile(prefix + "VERSION")
		if version_file is None or version_file.read().decode().strip() != version:
			raise ValueError("Source archive version does not match the release")
	base = maven_repo / MAVEN.relative_to("maven") / version
	pom = ElementTree.parse(base / f"speech-normalizer-{version}.pom").getroot()
	ns = {"m": "http://maven.apache.org/POM/4.0.0"}
	for field, expected in (
		("groupId", "io.github.cary-rowen"),
		("artifactId", "speech-normalizer"),
		("version", version),
	):
		if pom.findtext(f"m:{field}", namespaces=ns) != expected:
			raise ValueError(f"Maven {field} does not match the release")
	for suffix in (".jar", "-sources.jar", ".module"):
		if not (base / f"speech-normalizer-{version}{suffix}").is_file():
			raise ValueError(f"Missing Maven artifact: {suffix}")
	module = json.loads((base / f"speech-normalizer-{version}.module").read_text(encoding="utf-8"))
	component = module["component"]
	if (component["group"], component["module"], component["version"]) != (
		"io.github.cary-rowen",
		"speech-normalizer",
		version,
	):
		raise ValueError("Gradle module metadata does not match the release")
	files = {
		f"packages/{version}/{name}": (python_dist / name).read_bytes() for name in (wheel_name, sdist_name)
	}
	for path in sorted(base.iterdir()):
		if not path.is_file() or path.name.startswith("."):
			continue
		data = path.read_bytes()
		if path.suffix[1:] in ("md5", "sha1", "sha256", "sha512"):
			digest = hashlib.new(path.suffix[1:], path.with_suffix("").read_bytes()).hexdigest()
			if data.decode().strip() != digest:
				raise ValueError(f"Invalid Maven checksum: {path.name}")
		files[(MAVEN / version / path.name).as_posix()] = data
	manifest = {
		"version": version,
		"revision": revision,
		"sha256": {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())},
	}
	files[f"releases/{version}.json"] = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
	# Check every collision before writing anything; published versions are never replaced.
	for name, data in files.items():
		path = output / name
		if path.exists() and path.read_bytes() != data:
			raise ValueError(f"Published file cannot be replaced: {name}")
	releases = {}
	for path in (output / "releases").glob("*.json"):
		previous = json.loads(path.read_text(encoding="utf-8"))
		if not VERSION.fullmatch(previous["version"]) or path.stem != previous["version"]:
			raise ValueError("Invalid published release manifest")
		releases[previous["version"]] = previous
	releases[version] = manifest
	versions = sorted(releases, key=lambda item: tuple(map(int, item.split("."))))
	links = []
	for item in versions:
		for name, digest in sorted(releases[item]["sha256"].items()):
			if name.startswith(f"packages/{item}/"):
				links.append(
					f'<a href="../../{escape(name)}#sha256={digest}" data-requires-python="&gt;=3.11">{escape(Path(name).name)}</a><br>'
				)
	files["simple/index.html"] = b'<!doctype html><a href="speech-normalizer/">speech-normalizer</a>\n'
	files["simple/speech-normalizer/index.html"] = ("<!doctype html>\n" + "\n".join(links) + "\n").encode()
	metadata = (
		'<?xml version="1.0" encoding="UTF-8"?>\n<metadata><groupId>io.github.cary-rowen</groupId>'
		"<artifactId>speech-normalizer</artifactId><versioning>"
		f"<latest>{versions[-1]}</latest><release>{versions[-1]}</release><versions>"
		+ "".join(f"<version>{item}</version>" for item in versions)
		+ "</versions></versioning></metadata>\n"
	).encode()
	metadata_name = (MAVEN / "maven-metadata.xml").as_posix()
	files[metadata_name] = metadata
	for algorithm in ("sha1", "sha256", "sha512"):
		files[f"{metadata_name}.{algorithm}"] = hashlib.new(algorithm, metadata).hexdigest().encode()
	files[".nojekyll"] = b""
	files["index.html"] = (
		'<!doctype html><html lang="en"><meta charset="utf-8"><title>Speech Normalizer packages</title>'
		'<h1>Speech Normalizer packages</h1><p>Python: <a href="simple/">package index</a>.</p>'
		"<p>Maven repository: <code>https://cary-rowen.github.io/speech-normalizer/maven/</code></p>"
		'<p><a href="https://github.com/cary-rowen/speech-normalizer#readme">Installation and documentation</a></p>'
		f'<p>Latest version: {versions[-1]}. <a href="releases/{versions[-1]}.json">Source and checksums</a>.</p></html>\n'
	).encode()
	for name, data in files.items():
		path = output / name
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_bytes(data)
	return manifest


if __name__ == "__main__":
	parser = argparse.ArgumentParser(description=__doc__)
	parser.add_argument("--python-dist", type=Path, required=True)
	parser.add_argument("--maven-repo", type=Path, required=True)
	parser.add_argument("--output", type=Path, required=True)
	parser.add_argument("--revision", required=True)
	args = parser.parse_args()
	manifest = build_repository(
		args.python_dist, args.maven_repo, args.output, (ROOT / "VERSION").read_text().strip(), args.revision
	)
	print(
		json.dumps(
			{
				"version": manifest["version"],
				"revision": manifest["revision"],
				"files": len(manifest["sha256"]),
			},
			indent=2,
		)
	)
