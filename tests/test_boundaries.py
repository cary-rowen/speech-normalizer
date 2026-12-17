import unittest

from speech_normalizer import ALL_RULES, Number, normalize, read, scan


class BoundaryTests(unittest.TestCase):
	def test_chinese_words_are_not_clocks_or_currencies(self):
		for digits in ("0", "2", "22", "222", "0.6"):
			for suffix in (
				"时间",
				"時區",
				"时尚",
				"时候",
				"点心",
				"點亮",
				"点钟",
				"时半",
				"点整",
				"圆形",
				"圓形",
				"元件",
				"元数据",
				"美元素",
				"万元件",
				"亿元素",
			):
				text = "补" + digits + suffix
				for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
					for threshold in (2, 4, 9):
						with self.subTest(text=text, locale=locale, threshold=threshold):
							self.assertEqual(
								normalize(text, locale, spell_from=threshold),
								"补"
								+ (
									digits
									if suffix[0] in "十百千万亿兆萬億"
									else read(Number(digits), locale, spell_from=threshold)
								)
								+ suffix,
							)
		self.assertEqual(normalize("补0时间", "zh-CN"), "补零时间")
		self.assertEqual(normalize("2点心", "zh-CN"), "二点心")
		for space in (" ", "     ", "\t", "\n", "\u00a0", "\u3000"):
			text = "补0" + space + "时间啊"
			self.assertEqual(normalize(text, "zh-CN"), "补零" + space + "时间啊")
		for text in ("3时", "2点", "3时半", "2点整"):
			self.assertEqual(normalize(text, "zh-CN", enabled_rules=ALL_RULES - {"number"}), text)

	def test_labeled_clocks_do_not_consume_a_word_prefix(self):
		for text in ("12时30分配", "12点30分外", "12点30分开始", "12时30分20秒杀"):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				self.assertEqual(normalize(text, locale, spell_from=9, preserve_integers=True), text)
			self.assertTrue(all(span.value is None or isinstance(span.value, Number) for span in scan(text)))

	def test_attached_identifiers_do_not_normalize_fragments(self):
		for text in (
			"v8:00",
			"id12:30",
			"id12:30:45",
			"id12：30",
			"12:30suffix",
			"08:05Zoom",
			"2026-12-15T08:05Zone",
			"id2026年12月16日",
			"2026/12/16suffix",
			"2026年12月16日_id",
			"id12.5%",
			"12.5%suffix",
			"08:00–09:30suffix",
			"https://example.org/12:30",
			"user12:30@example.org",
		):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				with self.subTest(text=text, locale=locale):
					self.assertEqual(normalize(text, locale), text)

	def test_uri_schemes_protect_the_whole_address(self):
		for scheme in ("http", "https", "ftp", "file", "ssh", "custom+v2", "CUSTOM"):
			for path in ("host/file-12.5", "host/2026/12/17", "host/12345?rate=164.50", "host/12:30"):
				for prefix in ("", "地址 ", "URL: "):
					text = prefix + scheme + "://" + path
					for threshold in (2, 9):
						self.assertEqual(
							normalize(text, "zh-CN", spell_from=threshold, preserve_integers=True), text
						)

	def test_explicit_formats_and_offsets_remain_supported(self):
		for source, expected in (
			("3时15分", "三点十五分"),
			("2点30分", "两点三十分"),
			("03:15", "03:15"),
			("1 PM", "下午一点整"),
			("2026/12/16", "二 零 二 六年十二月十六日"),
			("CNY3.4", "三元四角"),
			("USD3.4", "三美元四十美分"),
			("3.4元", "三元四角"),
			("3圆", "三元"),
			("3圓", "三元"),
			("CNY3圆", "三元"),
			("人民币3圓", "三元"),
		):
			with self.subTest(source=source):
				self.assertEqual(normalize(source, "zh-CN"), expected)
		for label in ("圆", "圓"):
			self.assertEqual(normalize("￥3" + label, "zh-CN", currencies={"￥": "CNY"}), "三元")
		text = "😀补0时间 2点心 222元件 03:15 0.1.12"
		spans = list(scan(text))
		self.assertTrue(all(0 <= s.start < s.end <= len(text) for s in spans))
		self.assertTrue(all(a.end <= b.start for a, b in zip(spans, spans[1:])))
		self.assertEqual(normalize(text, "zh-CN", enabled_rules=()), text)

	def test_invalid_clock_candidates_are_preserved_whole(self):
		from pathlib import Path

		cases = (
			Path(__file__)
			.with_name("shared")
			.joinpath("invalid-clocks.txt")
			.read_text(encoding="utf-8")
			.splitlines()
		)
		for case in cases:
			for prefix, suffix in (("", ""), ("（", "）"), ("时间 ", "。"), ("clock ", ";")):
				text = prefix + case + suffix
				for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
					for threshold in (2, 9):
						with self.subTest(text=text, locale=locale, threshold=threshold):
							self.assertEqual(
								normalize(text, locale, spell_from=threshold, preserve_integers=True), text
							)


if __name__ == "__main__":
	unittest.main()
