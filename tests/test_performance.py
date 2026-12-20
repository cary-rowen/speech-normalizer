from time import perf_counter
import unittest

from speech_normalizer import normalize


class PerformanceTests(unittest.TestCase):
	def test_quantity_and_money_operator_spaces_stay_linear(self):
		start = perf_counter()
		space = " " * 16000
		for text in (
			"10%-" + space + "abc",
			"10% -" + space + "abc",
			"50%/" + space + "items",
			"¥100 +" + space + "abc",
			"¥100 + -" + space + "abc",
		):
			normalize(text, "zh-CN", currencies={"¥": "CNY"}, preserve_integers=True)
		self.assertLess(perf_counter() - start, 5)

	def test_monetary_whitespace_does_not_backtrack_between_optional_fields(self):
		start = perf_counter()
		space = " " * 16000
		for tail in ("+ 1", "abc", "50%", "200", "- 200"):
			text = "¥100" + space + tail
			self.assertEqual(text, normalize(text, "zh-CN", currencies={"¥": "CNY"}, preserve_integers=True))
		text = "USD" + space + "100+1"
		self.assertEqual(text, normalize(text, "en-US", preserve_integers=True))
		self.assertEqual("一百美元", normalize("USD" + space + "100", "zh-CN"))
		self.assertLess(perf_counter() - start, 5)

	def test_path_like_and_spaced_clock_chains_remain_whole(self):
		for fragment in ("a-", "a.", ".-", "1: 1:"):
			text = fragment * 10000 + ("a" if ":" in fragment else "0")
			self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)


if __name__ == "__main__":
	unittest.main()
