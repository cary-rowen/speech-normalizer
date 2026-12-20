import base64
from pathlib import Path
import subprocess
import sys
import unittest

from speech_normalizer import Temperature, normalize, read


class RuleParityTests(unittest.TestCase):
	def test_generated_grammars_are_current(self):
		root = Path(__file__).resolve().parents[1]
		for tool in ("sync_money_grammar.py", "sync_text_grammar.py", "sync_rule_fixtures.py"):
			subprocess.run(
				[sys.executable, "-B", str(root / "tools" / tool), "--check"], check=True, capture_output=True
			)

	def test_shared_readings_and_conservative_candidates(self):
		for row in (
			(Path(__file__).parent / "shared/rules-contract.tsv").read_text(encoding="utf-8").splitlines()
		):
			source, *expected = row.split("\t")
			for locale, spoken in zip(("zh-CN", "en-US"), expected):
				for threshold in (2, 4, 9, 17):
					with self.subTest(source=source, locale=locale, threshold=threshold):
						self.assertEqual(
							normalize(
								source,
								locale,
								spell_from=threshold,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
							spoken,
						)
		self.assertEqual(read(Temperature("-3.5", "℃"), "yue"), "零下三 點 五攝氏度")
		self.assertEqual(normalize("25℃", "zh-CN", enabled_rules={"number"}), "25℃")
		with self.assertRaises(ValueError):
			Temperature("1", "K")

	def test_parity_fixture_matches_python_host_policy(self):
		path = Path(__file__).parent / "shared/rules-parity.tsv"
		for row in path.read_text(encoding="utf-8").splitlines():
			threshold, *encoded = row.split("\t")
			source, *expected = [base64.b64decode(value).decode("utf-8") for value in encoded]
			for locale, spoken in zip(("zh-CN", "en-US"), expected):
				with self.subTest(source=source, locale=locale, threshold=threshold):
					self.assertEqual(
						normalize(
							source,
							locale,
							currencies={"$": "USD", "¥": "CNY", "￥": "CNY", "£": "GBP"},
							spell_from=int(threshold),
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
						spoken,
					)
