import unittest
from pathlib import Path

from speech_normalizer import Date, Money, Number, Percent, Time, Version, normalize, read


class EngineFallbackTests(unittest.TestCase):
	def test_shared_conservative_fallback_corpus(self):
		for row in (
			Path(__file__)
			.with_name("shared")
			.joinpath("fallback.tsv")
			.read_text(encoding="utf-8")
			.splitlines()
		):
			threshold, source = row.split("\t")
			for prefix, suffix in (("", ""), ("引用（", "）"), ("Text: ", ";")):
				text = prefix + source + suffix
				for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
					with self.subTest(text=text, locale=locale, threshold=threshold):
						self.assertEqual(
							normalize(
								text,
								locale,
								currencies={"¥": "CNY", "￥": "CNY", "$": "USD", "£": "GBP"},
								spell_from=int(threshold),
								preserve_integers=True,
							),
							text,
						)

	def test_shared_unicode_fallback_corpus(self):
		rows = (
			Path(__file__)
			.with_name("shared")
			.joinpath("kotlin-fallback.txt")
			.read_text(encoding="utf-8")
			.splitlines()
		)
		currencies = {"¥": "CNY", "￥": "CNY", "$": "USD", "£": "GBP"}
		for source in rows:
			for locale in ("zh-CN", "en-US"):
				for threshold in (2, 4, 9, 17):
					with self.subTest(source=source, locale=locale, threshold=threshold):
						self.assertEqual(
							normalize(
								source,
								locale,
								currencies=currencies,
								spell_from=threshold,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
							source,
						)

	def test_threshold_preserves_all_short_integers_and_spells_long_ones(self):
		for locale, words in (
			("zh-CN", tuple("零一二三四五六七八九")),
			("yue-Hant-HK", tuple("零一二三四五六七八九")),
			("en-US", tuple("zero one two three four five six seven eight nine".split())),
		):
			for length in range(1, 18):
				for digits in (("20260317485690123" * 2)[:length], "0" * length):
					for threshold in (2, 4, 5, 9, 16, 17):
						expected = digits if length < threshold else " ".join(words[int(d)] for d in digits)
						with self.subTest(locale=locale, digits=digits, threshold=threshold):
							self.assertEqual(
								read(Number(digits), locale, spell_from=threshold, preserve_integers=True),
								expected,
							)

	def test_context_and_grouping_survive_without_a_cardinal_guess(self):
		for text in (
			"2026",
			"编号2026",
			"2026件",
			"版本2026",
			"2000",
			"2,026",
			"-2026",
			"+2026",
			"00026",
			"2026 KB/s",
			"2点心",
			"补0时间",
			"222元件",
			"1234 5678",
			"V8",
			"file2026",
		):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				with self.subTest(text=text, locale=locale):
					self.assertEqual(normalize(text, locale, spell_from=9, preserve_integers=True), text)
		self.assertEqual(normalize("2,026", "zh-CN", spell_from=2, preserve_integers=True), "二 零 二 六")
		self.assertEqual(
			normalize("-2,026", "en-US", spell_from=2, preserve_integers=True), "minus two zero two six"
		)
		self.assertEqual(read(Number("2026"), "zh-CN"), "二千零二十六")

	def test_explicit_semantics_and_decimal_fixes_keep_their_readings(self):
		for value in (
			Date(2026, 12, 17),
			Money("3.40", "CNY"),
			Time(12, 30),
			Percent("12.50"),
			Version(("0", "1", "12")),
			Number("164.50"),
			Number(".60"),
		):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				for threshold in (2, 4, 9):
					with self.subTest(value=value, locale=locale, threshold=threshold):
						self.assertEqual(
							read(value, locale, spell_from=threshold, preserve_integers=True),
							read(value, locale, spell_from=threshold),
						)


if __name__ == "__main__":
	unittest.main()
