import json
from pathlib import Path
import unittest

from speech_normalizer import (
	ALL_RULES,
	Date,
	Duration,
	Money,
	Number,
	Ratio,
	Span,
	Time,
	Version,
	normalize,
	read,
	scan,
)


class NormalizerTests(unittest.TestCase):
	def test_shared_decimal_thresholds(self):
		rows = (Path(__file__).parent / "shared/decimals.tsv").read_text(encoding="utf-8").splitlines()
		for row in rows:
			source, threshold, chinese, english = row.split("\t")
			for locale, expected in (("zh-CN", chinese), ("en-US", english)):
				with self.subTest(source=source, locale=locale, threshold=threshold):
					self.assertEqual(normalize(source, locale, spell_from=int(threshold)), expected)
		self.assertEqual(read(Number("164.50"), "yue-Hant-HK", spell_from=2), "一 六 四 點 五 零")

	def test_shared_versions(self):
		rows = (Path(__file__).parent / "shared/versions.tsv").read_text(encoding="utf-8").splitlines()
		for row in rows:
			source, chinese, english = row.split("\t")
			for locale, expected in (("zh-CN", chinese), ("en-US", english)):
				for threshold in (2, 4, 9, 16):
					with self.subTest(source=source, locale=locale, threshold=threshold):
						self.assertEqual(normalize(source, locale, spell_from=threshold), expected)

	def test_language_corpus(self):
		for language, locale in (("zh", "zh-CN"), ("yue", "yue-Hant-HK"), ("en", "en-US")):
			cases = json.loads(
				(Path(__file__).parent / "cases" / (language + ".json")).read_text(encoding="utf-8")
			)
			for case in cases:
				with self.subTest(locale=locale, source=case["input"]):
					self.assertEqual(
						normalize(case["input"], locale, currencies=case.get("currencies")), case["output"]
					)

	def test_explicit_semantics_disambiguate_the_same_digits(self):
		self.assertEqual(read(Time(1, 30), "zh-CN"), "一点三十分")
		self.assertEqual(read(Duration(1, "30"), "zh-CN"), "一分三十秒")
		self.assertEqual(read(Date(2026, 3, 4), "zh-CN"), "二 零 二 六年三月四日")
		self.assertEqual(read(Money("1.23", "USD"), "en-US"), "one US dollar twenty three cents")
		self.assertEqual(read(Money("1.23", "HKD"), "en-US"), "one Hong Kong dollar twenty three cents")

	def test_digit_threshold_does_not_change_semantic_amounts(self):
		for threshold in (2, 4, 16):
			with self.subTest(threshold=threshold):
				self.assertEqual(
					read(Money("1234.05", "USD"), "zh-CN", spell_from=threshold), "一千二百三十四美元五美分"
				)
				self.assertEqual(read(Number("0012"), "zh-CN", spell_from=threshold), "零 零 一 二")
		self.assertEqual(read(Number("1234"), "zh-CN", spell_from=4), "一 二 三 四")

	def test_offsets_cover_original_unicode_text(self):
		source = "💬费用USD １２.０５，2024-02-29。\n剩余01:02"
		spans = list(scan(source))
		self.assertTrue(all(source[span.start : span.end] for span in spans))
		self.assertEqual(spans[0].start, 0)
		self.assertEqual(spans[-1].end, len(source))
		self.assertTrue(all(a.end <= b.start for a, b in zip(spans, spans[1:])))
		self.assertTrue(any(isinstance(span.value, Money) for span in spans))
		self.assertTrue(any(isinstance(span.value, Duration) for span in spans))

	def test_invalid_explicit_values_are_rejected(self):
		for factory in (
			lambda: Date(2026, 2, 29),
			lambda: Date(2026, 0, 1),
			lambda: Date(2026, 1, 0),
			lambda: Time(25),
			lambda: Time(12, 60),
			lambda: Duration(1, "60"),
		):
			with self.subTest(factory=factory), self.assertRaises(ValueError):
				factory()
		for value in (Money("1.23", "ZZZ"), Number("1,23"), Number("NaN")):
			with self.subTest(value=value), self.assertRaises(ValueError):
				read(value, "en-US")
		with self.assertRaises(ValueError):
			read(Number("1"), "xx-XX")

	def test_large_numbers_preserve_digits(self):
		source = "1234567890" * 1000
		result = read(Number(source), "zh-CN")
		self.assertEqual(len(result.split()), len(source))
		self.assertTrue(result.startswith("一 二 三 四 五 六 七 八 九 零"))
		ratio = "比例" + source + ":2"
		self.assertEqual(normalize(ratio, "zh-CN"), ratio)

	def test_version_readings_and_boundaries(self):
		for locale, expected in (
			("zh-CN", "零 点 一 点 一 二"),
			("yue-Hant-HK", "零 點 一 點 一 二"),
			("en-US", "zero dot one dot one two"),
		):
			with self.subTest(locale=locale):
				self.assertEqual(read(Version(("0", "1", "12")), locale), expected)
				self.assertEqual(normalize("0.1.12", locale), expected)
		self.assertEqual(normalize("v1.2.3.4", "en-US"), "v one dot two dot three dot four")
		self.assertEqual(normalize("version 3.10", "en-US"), "version three dot one zero")
		self.assertEqual(normalize("0.01.012", "en-US"), "zero dot zero one dot zero one two")
		self.assertEqual(read(Version(("1", "1234")), "en-US", spell_from=4), "one dot one two three four")
		for text in (
			"192.168.1.1",
			"1.2.3.4",
			"03/04/2026",
			"2026.12.16T08:05",
			"version 2026-12-16",
			"https://example.org/v1.2.3",
			"www.example.org/0.1.12",
			"v1.2.3@example.org",
			"abc1.2.3def",
			"buildv1.2.3",
			"_v1.2.3",
			"file.1.2.3",
			"-0.1.12",
			"1,2.3.4",
		):
			with self.subTest(text=text):
				self.assertEqual(normalize(text, "en-US"), text)
		self.assertEqual(normalize("2026.12.16", "zh-CN"), "二 零 二 六 点 一 二 点 一 六")
		self.assertEqual(normalize("3.14", "zh-CN"), "三 点 一 四")
		for parts in ((), ("1",), ("1", ""), ("-1", "2"), ("１", "2"), ("1", "x")):
			with self.subTest(parts=parts), self.assertRaises(ValueError):
				Version(parts)
		text = "💬 NewAISound-0.1.12.nvda-addon"
		spans = list(scan(text))
		versions = [s for s in spans if isinstance(s.value, Version)]
		self.assertEqual(len(versions), 1)
		self.assertEqual(text[versions[0].start : versions[0].end], "0.1.12")
		self.assertEqual(
			[(s.start, s.end) for s in spans],
			[(s.start, s.end) for s in scan(text, enabled_rules=ALL_RULES - {"version"})],
		)
		large = "1." + "2" * 10000 + ".3"
		self.assertEqual(normalize(large, "en-US").count("two"), 10000)

	def test_number_threshold_does_not_change_fractions_or_versions(self):
		for threshold in (2, 4, 9, 16):
			for source, expected in (
				("0.12", "零 点 一 二"),
				("12.34", "一 二 点 三 四" if threshold == 2 else "十二 点 三 四"),
				("0.1.12", "零 点 一 点 一 二"),
				("2026.12.16", "二 零 二 六 点 一 二 点 一 六"),
				("03.04.2026", "零 三 点 零 四 点 二 零 二 六"),
				("2026.02.30", "二 零 二 六 点 零 二 点 三 零"),
				("2026-12-16", "二 零 二 六年十二月十六日"),
				("2026/12/16", "二 零 二 六年十二月十六日"),
				("2026年12月16日", "二 零 二 六年十二月十六日"),
			):
				with self.subTest(threshold=threshold, source=source):
					self.assertEqual(normalize(source, "zh-CN", spell_from=threshold), expected)
		for source in ("2026.12.16", "03.04.2026", "2026.02.30", "２０２６．１２．１６"):
			with self.subTest(source=source):
				self.assertIsInstance(list(scan(source))[0].value, Version)
				self.assertEqual(normalize(source, "zh-CN", enabled_rules={"date"}), source)
		self.assertEqual(
			normalize("12345678", "en-US", spell_from=9),
			"twelve million three hundred forty five thousand six hundred seventy eight",
		)
		self.assertEqual(
			normalize("123456789", "en-US", spell_from=9), "one two three four five six seven eight nine"
		)

	def test_rule_selection_preserves_whole_expressions(self):
		for rule, source in (
			("number", "0012 3.50"),
			("version", "NewAISound-0.1.12.nvda-addon"),
			("money", "USD 12.05"),
			("date", "2024-02-29"),
			("time", "08:05 AM"),
			("duration", "elapsed 01:02"),
			("datetime", "2024-02-29T08:05"),
			("percent", "12.5% 0.5‰"),
			("ratio", "ratio 12:30"),
		):
			with self.subTest(rule=rule):
				expected = normalize(source, "en-US")
				self.assertNotEqual(expected, source)
				self.assertEqual(normalize(source, "en-US", enabled_rules=ALL_RULES), expected)
				self.assertEqual(normalize(source, "en-US", enabled_rules={rule}), expected)
				self.assertEqual(normalize(source, "en-US", enabled_rules=ALL_RULES - {rule}), source)
		for source in ("08:00–09:30", "1:02 / 3:45"):
			self.assertEqual(normalize(source, "en-US"), source)
			self.assertEqual(normalize(source, "en-US", enabled_rules={"time_range", "progress"}), source)
		self.assertEqual(
			normalize("💬USD １２.０５\t2024-02-29  42\n", "en-US", enabled_rules={"number"}),
			"💬USD １２.０５\t2024-02-29  forty two\n",
		)

	def test_scan_filters_by_meaning_without_changing_offsets(self):
		source = "💬USD １２.０５\t2024-02-29\nelapsed 01:02; ratio 12:30; 42"
		original = list(scan(source))
		selected = list(scan(source, enabled_rules={"duration", "ratio"}))
		self.assertEqual([(s.start, s.end) for s in selected], [(s.start, s.end) for s in original])
		self.assertEqual(
			[s.value for s in selected if s.value is not None], [Duration(1, "2"), Ratio(12, 30)]
		)

	def test_empty_rules_and_invalid_rule_names(self):
		source = "💬 USD 12.05\t2024-02-29  42\n"
		self.assertEqual(normalize(source, "en-US", enabled_rules=set()), source)
		self.assertEqual(list(scan(source, enabled_rules=())), [Span(0, len(source), None)])
		self.assertEqual(list(scan("", enabled_rules=())), [])
		for source in ("", "plain text", "USD 12.05"):
			with self.subTest(source=source):
				with self.assertRaisesRegex(ValueError, "monye"):
					normalize(source, "en-US", enabled_rules={"monye"})
				with self.assertRaisesRegex(ValueError, "monye"):
					list(scan(source, enabled_rules={"monye"}))
		with self.assertRaises(TypeError):
			normalize("USD 12.05", "en-US", enabled_rules="money")


if __name__ == "__main__":
	unittest.main()
