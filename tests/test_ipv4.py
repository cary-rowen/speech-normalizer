"""Independent IPv4 expectations, shared with Kotlin and both hosts."""

from pathlib import Path
import unittest

from speech_normalizer import ALL_RULES, DottedNumber, IPv4, Number, Version, normalize, read, scan


class IPv4Tests(unittest.TestCase):
	def test_shared_readings_and_boundaries(self):
		for row in (Path(__file__).parent / "shared/ipv4.tsv").read_text(encoding="utf-8").splitlines():
			text, threshold, zh, en = row.split("\t")
			for locale, expected in (("zh-CN", zh), ("en-US", en)):
				with self.subTest(text=text, threshold=threshold, locale=locale):
					self.assertEqual(
						expected,
						normalize(
							text,
							locale,
							spell_from=int(threshold),
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)

	def test_value_and_rules(self):
		value = IPv4(("192", "168", "10", "1"))
		dotted = DottedNumber(("192", "168", "10", "1"))
		self.assertEqual(dotted, list(scan("192.168.10.1"))[0].value)
		self.assertEqual(value, list(scan("192.168.10.1:80"))[0].value)
		self.assertEqual(
			"一百九十二 点 一百六十八 点 十 点 一", read(value, "zh-CN", spell_from=4, preserve_integers=True)
		)
		self.assertEqual(
			"一百九十二 點 一百六十八 點 十 點 一",
			read(value, "yue-Hant-HK", spell_from=4, preserve_integers=True),
		)
		self.assertEqual(
			"一百九十二 点 一百六十八 点 十 点 一",
			read(dotted, "zh-CN", spell_from=4, preserve_integers=True),
		)
		self.assertEqual(
			"一 九 二 點 一 六 八 點 十 點 一",
			normalize("192.168.10.1", "yue-Hant-HK", spell_from=3, preserve_integers=True),
		)
		self.assertEqual(
			"192.168.10.1", normalize("192.168.10.1", "zh-CN", enabled_rules={"version", "ipv4"})
		)
		self.assertEqual(
			"192.168.10.1", normalize("192.168.10.1", "zh-CN", enabled_rules=ALL_RULES - {"number"})
		)
		for text in (
			"192.168.10.1:80",
			"192.168.10.1/24",
			"http://192.168.10.1/path",
			"(http://192.168.10.1:8080)",
		):
			with self.subTest(text=text):
				self.assertEqual(text, normalize(text, "zh-CN", enabled_rules=ALL_RULES - {"ipv4"}))
				self.assertEqual(
					[(s.start, s.end) for s in scan(text)],
					[(s.start, s.end) for s in scan(text, enabled_rules=ALL_RULES - {"ipv4"})],
				)
		self.assertIsInstance(list(scan("256.168.10.1"))[0].value, DottedNumber)
		self.assertIsInstance(list(scan("v256.168.10.1"))[1].value, Version)
		self.assertIsInstance(list(scan("1.23"))[0].value, Number)
		for text in ("http://192.168.01.1/a", "192.168.01.1:80", "192.168.01.1/24"):
			with self.subTest(text=text):
				self.assertEqual(text, normalize(text, "zh-CN", spell_from=2, preserve_integers=True))
				self.assertFalse(any(s.value is not None for s in scan(text)))
		for parts in (
			("1", "2", "3"),
			("256", "2", "3", "4"),
			("0000", "2", "3", "4"),
			("１", "2", "3", "4"),
			("", "2", "3", "4"),
		):
			with self.assertRaises(ValueError):
				IPv4(parts)
		for parts in ((), ("1",), ("1", "2"), ("1", "2", ""), ("１", "2", "3"), ("-1", "2", "3")):
			with self.assertRaises(ValueError):
				DottedNumber(parts)

	def test_uri_source_offsets_and_trailing_punctuation(self):
		text = "😀 https://user:pass@192.168.10.1:80/a1234?q=1.2.3.4"
		spans = [s for s in scan(text) if s.value is not None]
		self.assertEqual(1, len(spans))
		self.assertEqual("192.168.10.1", text[spans[0].start : spans[0].end])
		for wrapped in (
			"(http://192.168.10.1)",
			"(http://192.168.10.1:8080)",
			"(http://192.168.10.1/path/(1))",
			"http://192.168.10.1.",
			"http://192.168.10.1?",
			"http://192.168.10.1↑",
		):
			with self.subTest(wrapped=wrapped):
				ip_spans = [s for s in scan(wrapped) if isinstance(s.value, IPv4)]
				self.assertEqual(1, len(ip_spans))
				self.assertEqual("192.168.10.1", wrapped[ip_spans[0].start : ip_spans[0].end])

	def test_long_address_candidates_keep_bounded_work(self):
		from time import perf_counter

		start = perf_counter()
		for text in (
			"1.." * 16000 + "x",
			"https://" + "a" * 32000 + "/192.168.10.1",
			"192.168.10.1:" + "9" * 32000,
			"a" * 32000 + ":192.168.10.1:8080",
		):
			self.assertEqual(
				text,
				normalize(text, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
			)
		long_parens = "http://192.168.10.1/" + "(" * 16000 + ")" * 16001
		self.assertEqual(
			"http://一 九 二 点 一 六 八 点 一 零 点 一/" + "(" * 16000 + ")" * 16001,
			normalize(
				long_parens, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertLess(perf_counter() - start, 5)
