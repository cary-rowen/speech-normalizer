"""Check package-index integrity without contacting a registry."""

from contextlib import contextmanager
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from xml.etree import ElementTree
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_repository", ROOT / "tools/build_repository.py")
assert spec and spec.loader
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


@contextmanager
def packages():
	with TemporaryDirectory() as directory:
		root = Path(directory)
		yield root / "python", root / "maven", root / "site"


def artifacts(python, maven, version):
	python.mkdir(exist_ok=True)
	with ZipFile(python / f"speech_normalizer-{version}-py3-none-any.whl", "w") as archive:
		archive.writestr(
			f"speech_normalizer-{version}.dist-info/METADATA",
			f"Name: speech-normalizer\nVersion: {version}\nRequires-Python: >=3.11\n",
		)
	with tarfile.open(python / f"speech_normalizer-{version}.tar.gz", "w:gz") as archive:
		info = tarfile.TarInfo(f"speech_normalizer-{version}/VERSION")
		data = version.encode()
		info.size = len(data)
		archive.addfile(info, io.BytesIO(data))
	base = maven / builder.MAVEN.relative_to("maven") / version
	base.mkdir(parents=True)
	(base / f"speech-normalizer-{version}.pom").write_text(
		f'<project xmlns="http://maven.apache.org/POM/4.0.0"><groupId>io.github.cary-rowen</groupId><artifactId>speech-normalizer</artifactId><version>{version}</version></project>',
		encoding="utf-8",
	)
	for suffix in (".jar", "-sources.jar"):
		(base / f"speech-normalizer-{version}{suffix}").write_bytes(b"artifact")
	(base / f"speech-normalizer-{version}.module").write_text(
		json.dumps(
			{
				"component": {
					"group": "io.github.cary-rowen",
					"module": "speech-normalizer",
					"version": version,
				}
			}
		),
		encoding="utf-8",
	)
	return base


class DistributionTests(unittest.TestCase):
	def test_indexes_preserve_versions_and_bind_file_hashes(self):
		with packages() as (python, maven, site):
			for version in ("0.1.9", "0.1.10", "0.1.2"):
				artifacts(python, maven, version)
				builder.build_repository(python, maven, site, version, "a" * 40)
			metadata = ElementTree.parse(site / builder.MAVEN / "maven-metadata.xml").getroot()
			self.assertEqual(metadata.findtext("versioning/release"), "0.1.10")
			self.assertEqual(
				[v.text for v in metadata.findall("versioning/versions/version")],
				["0.1.2", "0.1.9", "0.1.10"],
			)
			index = (site / "simple/speech-normalizer/index.html").read_text(encoding="utf-8")
			for path in (site / "packages").rglob("*"):
				if path.is_file():
					self.assertIn(path.name, index)
					self.assertIn("#sha256=" + hashlib.sha256(path.read_bytes()).hexdigest(), index)

	def test_release_is_idempotent_and_cannot_be_replaced(self):
		with packages() as (python, maven, site):
			base = artifacts(python, maven, "0.1.1")
			builder.build_repository(python, maven, site, "0.1.1", "a" * 40)
			before = {str(p.relative_to(site)): p.read_bytes() for p in site.rglob("*") if p.is_file()}
			builder.build_repository(python, maven, site, "0.1.1", "a" * 40)
			with self.assertRaisesRegex(ValueError, "cannot be replaced"):
				builder.build_repository(python, maven, site, "0.1.1", "b" * 40)
			(base / "speech-normalizer-0.1.1.jar").write_bytes(b"changed")
			with self.assertRaisesRegex(ValueError, "cannot be replaced"):
				builder.build_repository(python, maven, site, "0.1.1", "a" * 40)
			self.assertEqual(
				before, {str(p.relative_to(site)): p.read_bytes() for p in site.rglob("*") if p.is_file()}
			)

	def test_mixed_versions_and_bad_checksums_fail_before_writes(self):
		with packages() as (python, maven, site):
			base = artifacts(python, maven, "0.1.1")
			pom = base / "speech-normalizer-0.1.1.pom"
			original = pom.read_text(encoding="utf-8")
			pom.write_text(original.replace("<version>0.1.1", "<version>0.1.0"), encoding="utf-8")
			with self.assertRaisesRegex(ValueError, "Maven version"):
				builder.build_repository(python, maven, site, "0.1.1", "a" * 40)
			self.assertFalse(site.exists())
			pom.write_text(original, encoding="utf-8")
			(base / "speech-normalizer-0.1.1.jar.sha256").write_text("wrong", encoding="ascii")
			with self.assertRaisesRegex(ValueError, "Invalid Maven checksum"):
				builder.build_repository(python, maven, site, "0.1.1", "a" * 40)
			self.assertFalse(site.exists())

	def test_release_coordinates_are_documented(self):
		version = (ROOT / "VERSION").read_text().strip()
		for name in ("README.md", "docs/integration.md"):
			text = (ROOT / name).read_text(encoding="utf-8")
			self.assertIn(f"speech-normalizer=={version}", text)
			self.assertIn(f"io.github.cary-rowen:speech-normalizer:{version}", text)
