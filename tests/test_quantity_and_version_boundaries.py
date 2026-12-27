import unittest

from speech_normalizer import Money, normalize, scan


class QuantityAndVersionBoundaryTests(unittest.TestCase):
	def test_operator_runs_and_detached_units_remain_in_the_quantity_chain(self):
		for operand in ("2+-", "2/-", "2//3", "2 %", "2 ％", "2 % +3"):
			text = "1%/" + operand + " +3.5"
			self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("1%/2/file.txt plus three point five", normalize("1%/2/file.txt +3.5", "en-US"))
		self.assertEqual("1%/2 %\nplus three point five", normalize("1%/2 %\n+3.5", "en-US"))

	def test_short_right_operands_in_explicit_version_ranges(self):
		for head in ("version 1.2", "v1.2", "版本1.2", "1.2.3", "version 1.２"):
			for separator in ("-", " - ", "~", " ～ "):
				text = head + separator + "1.3-1.4"
				self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("one point two-one point three", normalize("1.2-1.3", "en-US"))
		self.assertEqual("v one dot two, one point three", normalize("v1.2, 1.3", "en-US"))

	def test_complete_slash_operands_and_repeated_timezone_signs(self):
		for operand in ("-2", "+2", "−２", "2+", "2%+3", "2.5%-3.5"):
			text = "1%/" + operand + " +3.5"
			self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		for signs in ("++", "+ -", "－　−", "- + -"):
			for offset in ("08:00 +.5", ".5"):
				text = "2026-03-04T12:30" + signs + offset
				self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))

	def test_percent_arithmetic_is_not_partially_verbalized(self):
		for sign in ("+", "-", "－", "＋", "−", "–", "—", "~", "～"):
			for space in ("", " ", "\t", "\u00a0", "\u3000"):
				for middle in (sign, sign + space + "–"):
					text = "10%" + space + middle + space + "20%"
					independent = middle == sign and sign in ("-", "–", "—", "~", "～")
					for locale, first, second in (
						("zh-CN", "百分之十", "百分之二十"),
						("en-US", "ten percent", "twenty percent"),
					):
						expected = f"{first}{space}{sign}{space}{second}" if independent else text
						with self.subTest(text=text, locale=locale):
							self.assertEqual(
								expected, normalize(text, locale, spell_from=2, preserve_integers=True), text
							)
		for sign in ("-", "–", "—", "~", "～"):
			for space in ("", " "):
				text = "20%" + space + sign + space + "10%"
				for locale, first, second in (
					("zh-CN", "百分之二十", "百分之十"),
					("en-US", "twenty percent", "ten percent"),
				):
					with self.subTest(text=text, locale=locale):
						self.assertEqual(
							f"{first}{space}{sign}{space}{second}",
							normalize(text, locale, spell_from=2, preserve_integers=True),
							text,
						)
				equal = "20%" + space + sign + space + "20%"
				for locale, unit in (("zh-CN", "百分之二十"), ("en-US", "twenty percent")):
					with self.subTest(text=equal, locale=locale):
						self.assertEqual(
							f"{unit}{space}{sign}{space}{unit}",
							normalize(equal, locale, spell_from=2, preserve_integers=True),
							equal,
						)
		for separator in (",", ", ", ":", "：", ". ", " ", "\t", "\u3000"):
			self.assertEqual(
				"百分之五十" + separator + "百分之二十", normalize("50%" + separator + "20%", "zh-CN")
			)
		self.assertEqual("百分之十 百分之二十 百分之三十", normalize("10% 20% 30%", "zh-CN"))
		self.assertEqual("百分之五十 十二点三十分", normalize("50% 12点30分", "zh-CN"))
		self.assertEqual("百分之五十 零 点 五", normalize("50% .5", "zh-CN"))
		for text in (
			"10% -20.5",
			"10% - 20.5",
			"10% - 2000",
			"10% - 20% - 30%",
			"10%.5",
			"10%..5",
			"1%+2+3.5",
			"10% - 20.5 +30%",
			"1%+2+3000",
		):
			self.assertEqual(text, normalize(text, "zh-CN", spell_from=2, preserve_integers=True))
		self.assertEqual("10% - 20.5, 百分之三十", normalize("10% - 20.5, 30%", "zh-CN"))
		self.assertEqual("10% - 20.5\n正百分之三十", normalize("10% - 20.5\n+30%", "zh-CN"))
		self.assertEqual(
			"时间：十二点三十分", normalize("时间：12点30分", "zh-CN", spell_from=2, preserve_integers=True)
		)
		self.assertEqual(
			"百分之五十:十二点三十分",
			normalize("50%:12点30分", "zh-CN", spell_from=2, preserve_integers=True),
		)
		self.assertEqual("duration:twelve:thirty", normalize("duration:12:30", "en-US"))
		self.assertEqual("ratio:twelve:thirty", normalize("ratio:12:30", "en-US"))
		self.assertEqual(
			"duration:twelve:thirty, fifty percent",
			normalize("duration:12:30, 50%", "en-US"),
		)
		self.assertEqual("ratio:twelve:thirty, two point five", normalize("ratio:12:30, 2.5", "en-US"))
		self.assertEqual(
			"one yuan—\nfifty percent",
			normalize("¥1—\n50%", "en-US", currencies={"¥": "CNY"}),
		)
		self.assertEqual(
			"one yuan—two yuan—\ntwo point five",
			normalize("¥1—¥2—\n2.5", "en-US", currencies={"¥": "CNY"}),
		)
		self.assertEqual("one point two-v one dot three", normalize("1.2-v1.3", "en-US"))
		self.assertEqual("app1.2-v1.3.zip", normalize("app1.2-v1.3.zip", "en-US"))

	def test_version_ranges_and_non_ascii_scale_folding_stay_consistent(self):
		for op in ("-", "+", "－", "＋", "−", "–", "—", "~", "～"):
			for space in ("", " "):
				for text in (
					f"1.2.3{space}{op}{space}1.2.4",
					f"v1.2.3{space}{op}{space}1.2.4",
					f"app-1.2.3{space}{op}{space}1.2.4",
					f"1.2.3{space}{op}{space}1.2.4{space}{op}{space}1.2.5",
				):
					for locale in ("zh-CN", "en-US"):
						self.assertEqual(
							text, normalize(text, locale, spell_from=2, preserve_integers=True), text
						)
		self.assertEqual("app2-0.1.12.zip", normalize("app2-0.1.12.zip", "en-US", preserve_integers=True))
		for text in ("$100 thou\u017fand", "¥100 + -20.5", "¥100 / -20.5", "$100 + -50%"):
			for locale in ("zh-CN", "en-US"):
				self.assertEqual(
					text,
					normalize(
						text,
						locale,
						currencies={"$": "USD", "¥": "CNY"},
						spell_from=2,
						preserve_integers=True,
					),
					text,
				)
		for locale in ("zh-CN", "en-US"):
			self.assertEqual(
				"100 thou\u017fand USD",
				normalize("100 thou\u017fand USD", locale, spell_from=9, preserve_integers=True),
			)
		self.assertFalse(any(isinstance(s.value, Money) for s in scan("100 thou\u017fand USD")))

	def test_percentages_share_horizontal_whitespace(self):
		for space in (" ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009"):
			for number in ("10", "10.5", "-10.5", "+10.5"):
				for unit in ("%", "％", "‰"):
					for threshold in (2, 4, 9):
						self.assertEqual(
							normalize(number + space + unit, "zh-CN", spell_from=threshold),
							normalize(number + unit, "zh-CN", spell_from=threshold),
						)

	def test_group_boundaries_do_not_insert_extra_zeros(self):
		for digits, expected in (
			("101000", "十万一千"),
			("100100", "十万零一百"),
			("10001000", "一千万一千"),
			("100001000", "一亿零一千"),
			("100010001", "一亿零一万零一"),
		):
			self.assertEqual(normalize(digits, "zh-CN"), expected)

	def test_invalid_chains_are_consumed_once(self):
		text = "1,1.1," * 8000
		spans = list(scan(text))
		self.assertLessEqual(len(spans), 2)
		self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		for separator in ("-", "～"):
			text = ("¥1" + separator) * 1000 + "¥1%"
			spans = list(scan(text, currencies={"¥": "CNY"}))
			self.assertEqual([(s.start, s.end, s.value) for s in spans], [(0, len(text), None)])
		for noun in ("dollar", "pound"):
			self.assertEqual(
				normalize("50 " + noun, "en-US", spell_from=2, preserve_integers=True), "five zero " + noun
			)

	def test_punctuation_and_short_integers_keep_their_context(self):
		for threshold in (2, 4, 9):
			for source, expected in (
				("分别为100，200", "分别为一 零 零，二 零 零" if threshold == 2 else "分别为100，200"),
				("步骤1，100%完成", "步骤1，百分之一百完成"),
				("1000小时", "一 零 零 零小时" if threshold <= 4 else "1000小时"),
				("1000万人", "1000万人"),
				("1000万元", "一千万元"),
			):
				with self.subTest(source=source, threshold=threshold):
					self.assertEqual(
						normalize(source, "zh-CN", spell_from=threshold, preserve_integers=True), expected
					)

	def test_english_words_and_sentence_punctuation_stay_separate(self):
		for source, expected in (
			("v2.0", "v two dot zero"),
			("1.5GB", "one point five GB"),
			("222KB/s", "two two two KB/s"),
			("Meet at 2 am. Next sentence.", "Meet at two a m. Next sentence."),
			("12 a.m.", "twelve a m."),
		):
			with self.subTest(source=source):
				self.assertEqual(normalize(source, "en-US", spell_from=2, preserve_integers=True), expected)

	def test_plain_and_grouped_decimals_use_the_same_threshold(self):
		for threshold in (2, 4, 9):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				with self.subTest(locale=locale, threshold=threshold):
					self.assertEqual(
						normalize("1234.50", locale, spell_from=threshold),
						normalize("1,234.50", locale, spell_from=threshold),
					)


if __name__ == "__main__":
	unittest.main()
