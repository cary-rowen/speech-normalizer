import unittest

from speech_normalizer import ALL_RULES, Temperature, normalize, read, scan


class DegreeTests(unittest.TestCase):
	def test_weather_and_degree_quantities(self):
		cases = (
			(
				"雾  最高-10° 最低-18°",
				"雾  最高负十度 最低负十八度",
				"雾  最高負十度 最低負十八度",
				"雾  最高minus ten degrees 最低minus eighteen degrees",
			),
			("-18°", "负十八度", "負十八度", "minus eighteen degrees"),
			("45°", "四十五度", "四十五度", "forty five degrees"),
			("-0.5°", "负零 点 五度", "負零 點 五度", "minus zero point five degrees"),
			("+1°", "正一度", "正一度", "plus one degree"),
			("1.0°", "一 点 零度", "一 點 零度", "one point zero degree"),
		)
		for text, zh, yue, en in cases:
			for threshold in (2, 4, 9, 17):
				for locale, expected in (("zh-CN", zh), ("yue-Hant-HK", yue), ("en-US", en)):
					with self.subTest(text=text, locale=locale, threshold=threshold):
						self.assertEqual(
							expected,
							normalize(
								text,
								locale,
								spell_from=threshold,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
						)

	def test_units_and_labels_do_not_determine_the_sign(self):
		for label in ("", "最高", "最低", "角度", "读数", "偏转", "温度:", "temperature: "):
			for space in ("", " ", "\t", "\u00a0", "\u3000"):
				for sign, spoken in (("-", "负"), ("+", "正"), ("", "")):
					text = label + sign + "18" + space + "°"
					with self.subTest(text=text):
						self.assertEqual(
							label + spoken + "十八度",
							normalize(text, "zh-CN", preserve_integers=True, preserve_unicode_numbers=True),
						)

	def test_ambiguous_expressions_and_identifiers_stay_unchanged(self):
		for text in (
			"x-18°",
			"v1.2°",
			"A18°",
			"_18°",
			"https://example.com/-18°",
			"a/-18°",
			"1e-18°",
			"10%-18°",
			"10℃-18°",
			"10度-18°",
			"18°C",
			"18°F",
			"18°N",
			"18°/s",
			"18°\\s",
			"18°%",
			"18°℃",
			"45°30′",
			"45°30′20″",
			"45° 30′ 20″",
			"18° C",
			"18° F",
			"18° /s",
			"1.2.3°",
			"1,23°",
			"18°2",
			"18°²",
			"18°°",
		):
			for locale in ("zh-CN", "en-US"):
				with self.subTest(text=text, locale=locale):
					self.assertEqual(
						text, normalize(text, locale, preserve_integers=True, preserve_unicode_numbers=True)
					)

	def test_arithmetic_with_a_degree_operand_stays_unchanged(self):
		for op in ("+", "-", "*", "/", "×", "÷", "^", "="):
			for left_space in ("", " "):
				for right_space in ("", " "):
					text = "10" + left_space + op + right_space + "18°"
					for locale in ("zh-CN", "en-US"):
						with self.subTest(text=text, locale=locale):
							self.assertEqual(
								text,
								normalize(
									text, locale, preserve_integers=True, preserve_unicode_numbers=True
								),
							)

	def test_rule_selection_and_explicit_values(self):
		self.assertEqual(
			"45° 三 零′ 二 零″", normalize("45° 30′ 20″", "zh-CN", spell_from=2, preserve_integers=True)
		)
		self.assertEqual("负十八度", read(Temperature("-18", "°"), "zh-CN"))
		self.assertEqual("-18°", normalize("-18°", "zh-CN", enabled_rules=ALL_RULES - {"temperature"}))
		spans = list(scan("雾  最高-10° 最低-18°"))
		self.assertEqual(["-10", "-18"], [s.value.amount for s in spans if isinstance(s.value, Temperature)])

	def test_following_words_are_not_unit_symbols(self):
		for text, expected in (
			("Fog  High -10° Low -18°", "Fog  High minus ten degrees Low minus eighteen degrees"),
			("It is -18° today", "It is minus eighteen degrees today"),
			("Turn -45° left", "Turn minus forty five degrees left"),
			("18° and sunny", "eighteen degrees and sunny"),
			("室温 -10° CPU 45°", "室温 minus ten degrees CPU forty five degrees"),
			("温度 -10° vs -18°", "温度 minus ten degrees vs minus eighteen degrees"),
		):
			for threshold in (2, 4, 9, 17):
				self.assertEqual(
					expected,
					normalize(
						text,
						"en-US",
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)
		for symbol in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
			text = "18° " + symbol
			self.assertEqual(text, normalize(text, "en-US", preserve_integers=True))

	def test_independent_degree_pairs_keep_connectors(self):
		for text, zh, en in (
			("10°-18°", "十度-十八度", "ten degrees-eighteen degrees"),
			("10° - 18°", "十度 - 十八度", "ten degrees - eighteen degrees"),
			("-10° -18°", "负十度 -十八度", "minus ten degrees -eighteen degrees"),
		):
			for locale, expected in (("zh-CN", zh), ("en-US", en)):
				with self.subTest(text=text, locale=locale):
					self.assertEqual(
						expected,
						normalize(text, locale, preserve_integers=True, preserve_unicode_numbers=True),
					)

	def test_all_degree_units_share_semantic_boundaries(self):
		for unit in ("°", "℃", "℉"):
			for prefix, zh2, en2 in (
				("10-18", "一 零-一 八", "one zero-one eight"),
				("30-40", "三 零-四 零", "three zero-four zero"),
				("-10–-5", "负一 零–-5", "minus one zero–-5"),
			):
				text = prefix + unit
				for locale, expected2 in (("zh-CN", zh2 + unit), ("en-US", en2 + unit)):
					with self.subTest(text=text, locale=locale, threshold=2):
						self.assertEqual(
							expected2,
							normalize(
								text,
								locale,
								spell_from=2,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
						)
					for threshold in (4, 9, 17):
						with self.subTest(text=text, locale=locale, threshold=threshold):
							self.assertEqual(
								text,
								normalize(
									text,
									locale,
									spell_from=threshold,
									preserve_integers=True,
									preserve_unicode_numbers=True,
								),
							)
			for prefix in (
				"3-14%",
				"¥100",
				"¥100 ",
				"08:00 AM",
				"12点30分",
				"时长 01:02",
				"a²-18",
			):
				text = prefix + unit
				for locale in ("zh-CN", "en-US"):
					for threshold in (2, 4, 9, 17):
						with self.subTest(text=text, locale=locale, threshold=threshold):
							self.assertEqual(
								text,
								normalize(
									text,
									locale,
									currencies={"¥": "CNY"},
									spell_from=threshold,
									preserve_integers=True,
									preserve_unicode_numbers=True,
								),
							)
		for text in ("10-20°C", "18°／s", "18° ／s"):
			self.assertEqual(
				text, normalize(text, "zh-CN", preserve_integers=True, preserve_unicode_numbers=True)
			)
