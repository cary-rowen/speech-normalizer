from time import perf_counter
import unittest

from speech_normalizer import normalize, scan


class PerformanceTests(unittest.TestCase):
	def test_integer_sequences_preserve_spacing_and_number_policy(self):
		for space in (" ", "\t", "\n", "\r", "\u0085", "\u00a0", "\u2028", "\u2029", "\u3000"):
			text = space.join(("1", "12", "123", "1234"))
			for threshold, expected in (
				(2, ("1", "一 二", "一 二 三", "一 二 三 四")),
				(4, ("1", "12", "123", "一 二 三 四")),
			):
				self.assertEqual(
					space.join(expected),
					normalize(text, "zh-CN", spell_from=threshold, preserve_integers=True),
				)

	def test_plain_chunks_preserve_following_candidates(self):
		cases = (
			("$12.50", "十二美元五十美分", True),
			("1.2.3", "一 点 二 点 三", True),
			("12:30.5", "12:30.5", True),
			("12:99", "十二:九十九", False),
			("2026-03-04", "二 零 二 六年三月四日", True),
			("https://example.com/v1", "https://example.com/v1", True),
		)
		for size in (254, 255, 256, 257, 511, 512, 4000):
			prefix = "文" * size + " "
			for source, spoken, single_span in cases:
				with self.subTest(size=size, source=source):
					text = prefix + source
					self.assertEqual(prefix + spoken, normalize(text, "zh-CN", currencies={"$": "USD"}))
					spans = list(scan(text, currencies={"$": "USD"}))
					if single_span:
						self.assertEqual((len(prefix), len(text)), (spans[-1].start, spans[-1].end))
						self.assertTrue(
							all(
								not text[left.end : right.start].strip()
								for left, right in zip(spans, spans[1:])
							)
						)
					else:
						self.assertEqual(len(text), spans[-1].end)
					self.assertTrue(all(left.end <= right.start for left, right in zip(spans, spans[1:])))

	def test_quantity_and_money_operator_spaces_stay_linear(self):
		start = perf_counter()
		space = " " * 16000
		for text, expected in (
			("10%-" + space + "abc", "百分之十-" + space + "abc"),
			("10% -" + space + "abc", "百分之十 -" + space + "abc"),
			("25℃+" + space + "x", "二十五摄氏度+" + space + "x"),
			("50%/" + space + "items", "百分之五十/" + space + "items"),
			("¥100 +" + space + "abc", "一百元 +" + space + "abc"),
			("¥100 + -" + space + "abc", "一百元 + -" + space + "abc"),
		):
			self.assertEqual(
				expected, normalize(text, "zh-CN", currencies={"¥": "CNY"}, preserve_integers=True)
			)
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
		start = perf_counter()
		for fragment in ("a-", "a.", ".-", "1: 1:"):
			text = fragment * 10000 + ("a" if ":" in fragment else "0")
			self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		self.assertLess(perf_counter() - start, 5)

	def test_repeated_version_suffixes_stay_linear(self):
		start = perf_counter()
		for text in (
			"version 1.2-3 " * 4000,
			"1.2.3" + "+1.2.3" * 4000 + "x",
			"1.2.3" + "-v1.2.3" * 4000 + "x",
		):
			self.assertEqual(text, normalize(text, "zh-CN", preserve_integers=True))
		self.assertLess(perf_counter() - start, 5)

	def test_long_failed_range_chains_stay_linear(self):
		start = perf_counter()
		for text in (
			"1-" * 16000 + "a",
			"1 - " * 10000 + "1a",
			"1–" * 10000 + "1%",
			"1 – " * 10000 + "1%",
			"1 – " * 10000 + "1a",
			"1%-" * 10000 + "1%",
			"1%" + "-2" * 10000,
			"18°" * 10000,
			"18°" + " " * 32000 + "C",
			"1–" + " " * 32000 + "abc",
			"1" + "0" * 10000 + "–" + "2" + "0" * 10000 + "–3%",
		):
			self.assertEqual(
				text,
				normalize(text, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
			)
		long_pair = "1" + "0" * 10000 + "–" + "2" + "0" * 10000 + "%"
		expected_pair = "一" + " 零" * 10000 + "–二" + " 零" * 10000 + "%"
		self.assertEqual(
			expected_pair,
			normalize(
				long_pair, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertLess(perf_counter() - start, 5)

	def test_long_address_and_url_candidates_stay_linear(self):
		start = perf_counter()
		for text in (
			"https://example.org/a1234?q=1234 " * 1000,
			"192.168.10.1:" + "9" * 32000,
			"https://" + "a" * 32000 + "/192.168.10.1",
			"a" * 32000 + ":192.168.10.1:8080",
			"1.2.3.9999..5 " * 1000,
		):
			self.assertEqual(
				text,
				normalize(text, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
			)
		self.assertLess(perf_counter() - start, 5)

	def test_long_slash_chains_and_spaced_slash_stay_linear(self):
		start = perf_counter()
		space = " " * 16000
		for text in (
			"1/" * 16000 + "1",
			"16/1e5 " * 4000,
			"16/100" + space + "AM",
			"16/100" + space + "- 200",
			"16/100 - " + space + "200",
			"16/100" + space + "- " + space + "200",
			"16/100-" + "1" * 16000,
			"16/100" + space + "USD",
		):
			self.assertEqual(
				text,
				normalize(text, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
			)
		self.assertEqual(
			"一 零 零 零 - 二 零 零 零 " * 4000,
			normalize(
				"1000 - 2000 " * 4000,
				"zh-CN",
				spell_from=2,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)
		self.assertEqual(
			"一 六/一 零 零" + space + "abc",
			normalize(
				"16/100" + space + "abc",
				"zh-CN",
				spell_from=2,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)
		self.assertEqual(
			"6/一 零 零 " * 4000,
			normalize(
				"6/100 " * 4000,
				"zh-CN",
				spell_from=2,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)
		self.assertEqual(
			"1 " * 16000 + "/",
			normalize(
				"1 " * 16000 + "/",
				"zh-CN",
				spell_from=2,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)
		self.assertLess(perf_counter() - start, 5)


if __name__ == "__main__":
	unittest.main()
