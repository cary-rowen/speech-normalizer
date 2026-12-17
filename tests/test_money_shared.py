from pathlib import Path
import unittest
from speech_normalizer import normalize


class SharedMoneyTests(unittest.TestCase):
	def test_shared_android_python_corpus(self):
		currencies = {"¥": "CNY", "￥": "CNY", "$": "USD", "£": "GBP"}
		for row in (Path(__file__).parent / "shared/money.tsv").read_text(encoding="utf-8").splitlines():
			source, chinese, english = row.split("\t")
			for locale, expected in (("zh-CN", chinese), ("en-US", english)):
				with self.subTest(source=source, locale=locale):
					self.assertEqual(
						expected, normalize(source, locale, currencies=currencies, enabled_rules={"money"})
					)
