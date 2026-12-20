"""Verify an installed speech-normalizer Python wheel in isolated mode (python -I)."""

import argparse
import base64
import importlib
import importlib.metadata
import json
from pathlib import Path
from types import ModuleType

CURRENCIES = {"$": "USD", "¥": "CNY", "￥": "CNY", "£": "GBP"}
THRESHOLDS = (2, 4, 9, 17)
LOCALES = ("zh-CN", "en-US")


def resolve_expected_version(cli_version: str | None) -> str:
	if cli_version and cli_version.strip():
		return cli_version.strip()
	version_file = Path(__file__).resolve().parents[3] / "VERSION"
	if version_file.is_file():
		value = version_file.read_text(encoding="utf-8").strip()
		if value:
			return value
	raise SystemExit("Pass --expected-version or provide the repository root VERSION file.")


def verify_installed_package(expected_version: str, source_dir: Path) -> tuple[ModuleType, Path]:
	module = importlib.import_module("speech_normalizer")
	package_file = getattr(module, "__file__", None)
	if not package_file:
		raise AssertionError("speech_normalizer.__file__ is missing")
	imported_path = Path(package_file).resolve()
	if not imported_path.is_file():
		raise AssertionError(f"Imported package path does not exist: {imported_path}")
	resolved_source = source_dir.resolve()
	if imported_path.is_relative_to(resolved_source):
		raise AssertionError(
			f"Imported speech_normalizer from repository source {imported_path}, expected installed wheel"
		)
	dist = importlib.metadata.distribution("speech-normalizer")
	if dist.version != expected_version:
		raise AssertionError(
			f"Installed speech-normalizer version is {dist.version!r}, expected {expected_version!r}"
		)
	direct_url = dist.read_text("direct_url.json")
	if direct_url and json.loads(direct_url).get("dir_info", {}).get("editable"):
		raise AssertionError("Editable installation detected; expected an installed wheel")
	if not (imported_path.parent / "py.typed").is_file():
		raise AssertionError(f"Missing py.typed marker in {imported_path.parent}")
	return module, imported_path


def verify_contract(module: ModuleType, shared_dir: Path) -> int:
	normalize = module.normalize
	rows = (shared_dir / "rules-contract.tsv").read_text(encoding="utf-8").splitlines()
	checked = 0
	for row in rows:
		if not row:
			continue
		checked += 1
		source, *expected = row.split("\t")
		for locale, spoken in zip(LOCALES, expected, strict=True):
			for threshold in THRESHOLDS:
				actual = normalize(
					source,
					locale,
					spell_from=threshold,
					preserve_integers=True,
					preserve_unicode_numbers=True,
				)
				if actual != spoken:
					raise AssertionError(
						f"contract mismatch input={source!r} locale={locale} threshold={threshold}: "
						f"expected {spoken!r}, got {actual!r}"
					)
	if checked == 0:
		raise AssertionError("rules-contract.tsv is empty")
	return checked


def verify_parity(module: ModuleType, shared_dir: Path) -> int:
	normalize = module.normalize
	rows = (shared_dir / "rules-parity.tsv").read_text(encoding="utf-8").splitlines()
	checked = 0
	failures: list[str] = []
	for row in rows:
		if not row:
			continue
		checked += 1
		threshold_raw, *encoded = row.split("\t")
		threshold = int(threshold_raw)
		source, *expected = [base64.b64decode(value).decode("utf-8") for value in encoded]
		for locale, spoken in zip(LOCALES, expected, strict=True):
			actual = normalize(
				source,
				locale,
				currencies=CURRENCIES,
				spell_from=threshold,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			)
			if actual != spoken:
				failures.append(
					f"input={source!r} locale={locale} threshold={threshold}: "
					f"expected {spoken!r}, got {actual!r}"
				)
	if checked == 0:
		raise AssertionError("rules-parity.tsv is empty")
	if failures:
		preview = "\n".join(failures[:100])
		raise AssertionError(f"{len(failures)} parity differences\n{preview}")
	return checked


def verify_semantic_flags(module: ModuleType) -> None:
	normalize = module.normalize
	scan = module.scan
	temperature_type = module.Temperature
	checks = [
		(normalize("42", "en-US", spell_from=4), "forty two"),
		(normalize("42", "en-US", spell_from=4, preserve_integers=True), "42"),
		(normalize("42", "en-US", spell_from=2, preserve_integers=True), "four two"),
		(normalize("12．56℃", "zh-CN", preserve_unicode_numbers=False), "十二 点 五 六摄氏度"),
		(normalize("12．56℃", "zh-CN", preserve_unicode_numbers=True), "12．56℃"),
		(
			normalize("１００．５０元", "zh-CN", preserve_integers=True, preserve_unicode_numbers=True),
			"一百元五角",
		),
		(normalize("$10", "en-US", preserve_integers=True, preserve_unicode_numbers=True), "$10"),
		(
			normalize(
				"$10",
				"en-US",
				currencies={"$": "USD"},
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
			"ten US dollars",
		),
		(normalize("25℃", "zh-CN", enabled_rules={"number"}), "25℃"),
	]
	for actual, expected in checks:
		if actual != expected:
			raise AssertionError(f"semantic flag mismatch: expected {expected!r}, got {actual!r}")

	text = "https://example.com/2026-03-04 -3.5℃"
	spans = list(scan(text, preserve_unicode_numbers=True))
	if len(spans) != 2:
		raise AssertionError(f"Expected 2 spans for {text!r}, got {spans!r}")
	if spans[0].value is not None or text[spans[0].start : spans[0].end] != "https://example.com/2026-03-04":
		raise AssertionError(f"Unexpected protected URI span: {spans[0]!r}")
	if spans[1].value != temperature_type("-3.5", "℃") or text[spans[1].start : spans[1].end] != "-3.5℃":
		raise AssertionError(f"Unexpected temperature span: {spans[1]!r}")


def main(argv: list[str] | None = None) -> int:
	default_shared = Path(__file__).resolve().parents[2] / "shared"
	default_source = Path(__file__).resolve().parents[3] / "speech_normalizer"
	parser = argparse.ArgumentParser(
		description="Verify an installed speech-normalizer wheel against shared fixtures."
	)
	parser.add_argument(
		"--expected-version",
		help="Expected installed metadata version (defaults to repository VERSION file).",
	)
	parser.add_argument(
		"--shared-dir",
		type=Path,
		default=default_shared,
		help="Directory containing rules-contract.tsv and rules-parity.tsv.",
	)
	parser.add_argument(
		"--source-dir",
		type=Path,
		default=default_source,
		help="Repository source package directory that must not be imported.",
	)
	args = parser.parse_args(argv)

	expected_version = resolve_expected_version(args.expected_version)
	module, imported_path = verify_installed_package(expected_version, args.source_dir)
	contract_rows = verify_contract(module, args.shared_dir)
	parity_rows = verify_parity(module, args.shared_dir)
	verify_semantic_flags(module)
	print(
		f"OK: speech-normalizer {expected_version} ({imported_path}), "
		f"{contract_rows} contract rows, {parity_rows} parity rows"
	)
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
