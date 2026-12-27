"""Independent number-policy checks across syntax, settings and both host languages."""

from itertools import product
import unittest

from speech_normalizer import ALL_RULES, Number, normalize, scan


class NumberPolicyTests(unittest.TestCase):
	def test_slash_numbers_preserve_punctuation_and_source_offsets(self):
		for source, expected in (
			("容量  5 列  6/100", "容量  5 列  6/一 零 零"),
			("6/100.", "6/一 零 零."),
			("6/100。", "6/一 零 零。"),
			("Progress is 6/100.", "Progress is 6/一 零 零."),
			("Score 16/100. Next", "Score 一 六/一 零 零. Next"),
			("进度 16/100：完成", "进度 一 六/一 零 零：完成"),
			("Progress 16/100: done", "Progress 一 六/一 零 零: done"),
			("😀（16/100）", "😀（一 六/一 零 零）"),
			("16/100项", "一 六/一 零 零项"),
			("16/100.50", "一 六/一 零 零 点 五 零"),
			("16/100, 200", "一 六/一 零 零, 二 零 零"),
			("1,000/2,000", "一 零 零 零/二 零 零 零"),
			("6/100MB", "6/一 零 零MB"),
			("100/200KB/s", "一 零 零/二 零 零KB/s"),
			("16/100-完成", "一 六/一 零 零-完成"),
			("16/100 / 200", "一 六/一 零 零 / 二 零 零"),
			("16/100          200", "一 六/一 零 零          二 零 零"),
			("-16/100", "负一 六/一 零 零"),
			("16 / 100 / 200", "一 六 / 一 零 零 / 二 零 零"),
		):
			self.assertEqual(
				expected,
				normalize(
					source, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
				),
				source,
			)
			self.assertEqual(
				source, normalize(source, "zh-CN", spell_from=2, enabled_rules=ALL_RULES - {"number"}), source
			)
		self.assertEqual(
			"6/one zero zero MB",
			normalize(
				"6/100MB", "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		for protected in ("16/100%", "16/100 USD", "16/2026-03-04"):
			self.assertEqual(
				protected,
				normalize(
					protected,
					"zh-CN",
					spell_from=2,
					enabled_rules={"number"},
					preserve_integers=True,
					preserve_unicode_numbers=True,
				),
				protected,
			)
		self.assertEqual(
			[(2, 4), (5, 8)], [(s.start, s.end) for s in scan("😀（16/100）") if isinstance(s.value, Number)]
		)
		self.assertEqual(
			[(1, 3), (5, 11)], [(s.start, s.end) for s in scan("😀16 /100.50") if isinstance(s.value, Number)]
		)

	def test_slash_candidates_keep_protected_operands_whole(self):
		# Tight slash suffixes on dotted numbers or versions (e.g. 1.2.3/100) stay protected whole.
		for source in (
			"/16/100",
			"path/16/100",
			"https://example.org/16/100",
			"16/100.txt",
			"1e3/100",
			"1,23/100",
			"1234a/100",
			"16/100foo",
			"16/100/",
			"16/100%",
			"16/100+20%",
			"16/100+200",
			"16/100-200",
			"16/100-1000",
			"16/100-200-300",
			"16/100 - 200",
			"16/200-100",
			"16/100-100",
			"16/1000-2000",
			"16/100 - " + " " * 35 + "200",
			"16/100" + " " * 35 + "- " + " " * 35 + "200",
			"16/100-" + "1" * 40,
			"16/100–200–300–400–500–600–700–800–900%",
			"16/2026-03-04T08:05:00.12345678901234567890+08:00",
			"16/100" + " " * 40 + "USD",
			"16/100          - 200",
			"16/100          - 200 + 300",
			"16/100          USD",
			"16/100          AM",
			"16/100          %",
			"16/100:200",
			"16/100..5",
			"10/20/30",
			"100/200/300",
			"16/100/200/300",
			"16/100/foo/200",
			"03/04/26",
			"2026/02/29",
			"2026/13/10",
			"100/50%",
			"100/200元",
			"100/25℃",
			"100/25°",
			"100/2026-03-04",
			"100/1.2.3",
			"100/192.168.10.1",
			"100/200KB/s/foo",
			"6/100B",
			"100MB/200MB",
			"16/2000万",
			"192.168.10.1/100",
			"１２/１００",
			"16/１００",
			"16/100．5",
		):
			for locale in ("zh-CN", "en-US"):
				with self.subTest(source=source, locale=locale):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							spell_from=2,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
						(source, locale),
					)
		# Year-last slash dates no longer guess day/month order and follow ordinary number policy.
		self.assertEqual(
			"零 三/零 四/二 零 二 六",
			normalize(
				"03/04/2026", "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertEqual(
			"zero three/zero four/two zero two six",
			normalize(
				"03/04/2026", "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertEqual(
			"03/04/2026",
			normalize(
				"03/04/2026", "zh-CN", spell_from=9, preserve_integers=True, preserve_unicode_numbers=True
			),
		)

	def test_slash_preserves_versions_and_does_not_hijack_rhs_semantics(self):
		cases = (
			("1.2.3/100", "1.2.3/100", "1.2.3/100"),
			("version 1.2/100", "version 1.2/100", "version 1.2/100"),
			("v1.2/100", "v1.2/100", "v1.2/100"),
			(
				"192.168.10.1/24",
				"一 九 二 点 一 六 八 点 一 零 点 一/24",
				"one nine two dot one six eight dot one zero dot one/24",
			),
			(
				"16/100 / 2026-03-04",
				"一 六/一 零 零 / 二 零 二 六年三月四日",
				"one six/one zero zero / March fourth two thousand twenty six",
			),
			(
				"编号 100 / 2026-03-04",
				"编号 一 零 零 / 二 零 二 六年三月四日",
				"编号 one zero zero / March fourth two thousand twenty six",
			),
			(
				"编号 100 / 2026年3月4日",
				"编号 一 零 零 / 二 零 二 六年三月四日",
				"编号 one zero zero / March fourth two thousand twenty six",
			),
			("编号 100 / 3月4日", "编号 一 零 零 / 三月四日", "编号 one zero zero / March fourth"),
			("编号 100 / 12点30分", "编号 一 零 零 / 十二点三十分", "编号 one zero zero / twelve thirty"),
			(
				"编号 100 / 12:30 AM",
				"编号 一 零 零 / 凌晨零点三十分",
				"编号 one zero zero / twelve thirty a m",
			),
			("编号 100 / 8 AM", "编号 一 零 零 / 上午八点整", "编号 one zero zero / eight a m"),
			(
				"编号 100 / 192.168.10.1",
				"编号 一 零 零 / 一 九 二 点 一 六 八 点 一 零 点 一",
				"编号 one zero zero / one nine two dot one six eight dot one zero dot one",
			),
			(
				"编号 100 / 1.2.3",
				"编号 一 零 零 / 一 点 二 点 三",
				"编号 one zero zero / one dot two dot three",
			),
			("编号 100 / 200元", "编号 一 零 零 / 两百元", "编号 one zero zero / two hundred yuan"),
			("编号 100 / 25℃", "编号 一 零 零 / 25℃", "编号 one zero zero / 25℃"),
			("编号 100 / -18°", "编号 一 零 零 / -18°", "编号 one zero zero / -18°"),
			("编号 100 / 50%", "编号 一 零 零 / 50%", "编号 one zero zero / 50%"),
			("编号 100 / 1e5", "编号 一 零 零 / 1e5", "编号 one zero zero / 1e5"),
			("编号 100 / 200a", "编号 一 零 零 / 200a", "编号 one zero zero / 200a"),
			("编号 100 / 200万", "编号 一 零 零 / 200万", "编号 one zero zero / 200万"),
			("错误 16 /100/foo", "错误 一 六 /100/foo", "错误 one six /100/foo"),
			("错误 16 /100.txt", "错误 一 六 /100.txt", "错误 one six /100.txt"),
			("错误 16 /100%", "错误 一 六 /100%", "错误 one six /100%"),
			("错误 16 /2026-03-04", "错误 一 六 /2026-03-04", "错误 one six /2026-03-04"),
			("16 /１００", "一 六 /１００", "one six /１００"),
			("100MB / 200MB", "一 零 零MB / 二 零 零MB", "one zero zero MB / two zero zero MB"),
		)
		for source, zh, en in cases:
			for locale, expected in (("zh-CN", zh), ("en-US", en)):
				self.assertEqual(
					expected,
					normalize(
						source, locale, spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
					),
					(source, locale),
				)
		self.assertEqual(
			"编号 100 / 二 零 二 六年三月四日",
			normalize(
				"编号 100 / 2026年3月4日",
				"zh-CN",
				spell_from=4,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)

	def test_conservative_plain_number_contracts_stay_protected(self):
		for source in (
			"评分-100",
			"章节-100",
			"100MB/200MB",
			"涨幅-12.5%",
		):
			for locale, threshold in product(("zh-CN", "en-US"), (2, 4)):
				self.assertEqual(
					source,
					normalize(
						source,
						locale,
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
					(source, locale, threshold),
				)

	def test_threshold_boundaries_from_two_to_seventeen(self):
		locales = (
			("zh-CN", "零一二三四五六七八九", " 点 五 零"),
			("en-US", "zero one two three four five six seven eight nine".split(), " point five zero"),
		)
		for locale, words, frac in locales:
			for threshold in range(2, 18):
				for length in (threshold - 1, threshold, threshold + 1):
					digits = "1" + "".join(str((i % 8) + 2) for i in range(length - 1))
					spelled = " ".join(words[int(d)] for d in digits)
					expected_int = spelled if length >= threshold else digits
					for prefix, sep in (("", ""), ("6", "/"), ("6", " / "), ("6", " - ")):
						source = prefix + sep + digits
						self.assertEqual(
							prefix + sep + expected_int,
							normalize(
								source,
								locale,
								spell_from=threshold,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
							(source, locale, threshold),
						)
						spans = [
							s
							for s in scan(source, preserve_unicode_numbers=True)
							if isinstance(s.value, Number)
						]
						self.assertEqual(
							(len(prefix) + len(sep), len(source)),
							(spans[-1].start, spans[-1].end),
							(source, locale, threshold),
						)
					if length >= 2:
						leading_zero = "0" + "1" * (length - 1)
						spelled_lz = " ".join(words[int(d)] for d in leading_zero)
						expected_lz_keep = spelled_lz if length >= threshold else leading_zero
						for prefix, sep in (("", ""), ("6", "/"), ("6", " / ")):
							source = prefix + sep + leading_zero
							self.assertEqual(
								prefix + sep + expected_lz_keep,
								normalize(
									source,
									locale,
									spell_from=threshold,
									preserve_integers=True,
									preserve_unicode_numbers=True,
								),
								(source, locale, threshold),
							)
							self.assertEqual(
								(words[6] if prefix else "") + sep + spelled_lz,
								normalize(
									source,
									locale,
									spell_from=threshold,
									preserve_integers=False,
									preserve_unicode_numbers=True,
								),
								(source, locale, threshold),
							)
					if length >= threshold:
						dec = digits + ".50"
						for prefix, sep in (("", ""), ("6", "/"), ("6", " - ")):
							source = prefix + sep + dec
							self.assertEqual(
								prefix + sep + spelled + frac,
								normalize(
									source,
									locale,
									spell_from=threshold,
									preserve_integers=True,
									preserve_unicode_numbers=True,
								),
								(source, locale, threshold),
							)
		# Verify threshold-1 cardinal integer part on decimals with trailing zeros across 2..5.
		for threshold, digits, zh_card, en_card in (
			(2, "6", "六", "six"),
			(3, "16", "十六", "sixteen"),
			(4, "105", "一百零五", "one hundred five"),
			(5, "1205", "一千两百零五", "one thousand two hundred five"),
		):
			for prefix, sep in (("", ""), ("5", "/"), ("5", " - ")):
				source = prefix + sep + digits + ".50"
				self.assertEqual(
					prefix + sep + zh_card + " 点 五 零",
					normalize(
						source,
						"zh-CN",
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)
				self.assertEqual(
					prefix + sep + en_card + " point five zero",
					normalize(
						source,
						"en-US",
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)

	def test_percent_conflicting_units_and_width_boundaries(self):
		for source in (
			"10%℃",
			"10%°",
			"10%℉",
			"10％℃",
			"10％°",
			"10‰℃",
			"10‰°",
			"10.5%℃",
			"-10%°",
			"10%°C",
			"10%℃20",
			"10℃%",
			"10°%",
			"%10℃",
			"℃10%",
			"°10%",
			"℉10%",
			"3-14%℃",
			"3-14%℃20",
			"3–14%°",
			"１０%",
			"１０％",
			"1０%",
			"10.５%",
			"10．5%",
			"－10%",
			"＋10%",
			"−10%",
			"3%–14％",
			"3％–14%",
			"３–１４%",
			"３–１４％",
		):
			for locale, threshold in product(("zh-CN", "en-US"), (2, 4)):
				with self.subTest(source=source, locale=locale, threshold=threshold):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							spell_from=threshold,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
						(source, locale, threshold),
					)
		self.assertEqual(
			"10%℃ 二 零 零",
			normalize(
				"10%℃ 200", "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertEqual(
			"10%℃ two zero zero",
			normalize(
				"10%℃ 200", "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertEqual(
			"3-一 四% 二十五摄氏度",
			normalize(
				"3-14% 25℃", "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)
		self.assertEqual(
			"百分之三-百分之十四 二十五摄氏度",
			normalize(
				"3%-14% 25℃", "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
			),
		)

	def test_percent_ranges_exhaust_zero_to_one_hundred(self):
		zh_digits = "零一二三四五六七八九"
		en_small = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
		en_tens = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()

		def zh(n):
			if n == 100:
				return "一百"
			if n < 10:
				return zh_digits[n]
			return (zh_digits[n // 10] if n >= 20 else "") + "十" + (zh_digits[n % 10] if n % 10 else "")

		def en(n):
			if n == 100:
				return "one hundred"
			return en_small[n] if n < 20 else en_tens[n // 10] + (" " + en_small[n % 10] if n % 10 else "")

		def plain(n, threshold, words):
			raw = str(n)
			return " ".join(words[int(d)] for d in raw) if len(raw) >= threshold else raw

		for left, right, separator, threshold in product(range(101), range(101), ("-", "–"), (2, 4)):
			source = f"{left}{separator}{right}%"
			for locale, words in (("zh-CN", zh_digits), ("en-US", en_small)):
				expected = f"{plain(left, threshold, words)}{separator}{plain(right, threshold, words)}%"
				self.assertEqual(
					expected,
					normalize(
						source,
						locale,
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
					(source, locale, threshold),
				)
		for left, right, separator, threshold in product(
			(0, 1, 5, 10, 14, 50, 99, 100), (0, 1, 5, 10, 14, 50, 99, 100), ("-", "–"), (2, 4)
		):
			source = f"{left}%{separator}{right}%"
			for locale, expected in (
				("zh-CN", f"百分之{zh(left)}{separator}百分之{zh(right)}"),
				("en-US", f"{en(left)} percent{separator}{en(right)} percent"),
			):
				self.assertEqual(
					expected,
					normalize(
						source,
						locale,
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
					(source, locale, threshold),
				)

	def test_percent_rejection_does_not_expose_numeric_fragments(self):
		for value, unit in product(("0", "6", "10", "100", "1.25", "0.05", "1,000"), ("%", "％", "‰")):
			percent = value + unit
			for source in (
				"id" + percent,
				percent + "suffix",
				"_" + percent,
				percent + "_",
				"https://example.test/" + percent,
				"/tmp/" + percent,
				"x/" + percent,
				percent + unit,
				percent + "20",
				percent + "/2",
				percent + "+2",
				percent + " + 2",
				percent + "/-2 +3.5",
				percent + "–20%–30%",
				percent + " + 20%",
			):
				for locale, threshold in product(("zh-CN", "en-US"), (2, 4, 9)):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							spell_from=threshold,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
						(source, locale, threshold),
					)

	def test_slash_operands_follow_the_same_threshold(self):
		for locale, words in (
			("zh-CN", "零一二三四五六七八九"),
			("en-US", "zero one two three four five six seven eight nine".split()),
		):
			for left, right, before, after, threshold in product(
				("6", "16", "100", "001"),
				("6", "16", "100", "001"),
				("", " ", "\u00a0", "\u3000"),
				("", " ", "\u00a0", "\u3000"),
				(2, 3, 4, 9),
			):

				def spelled(digits):
					return " ".join(words[int(d)] for d in digits) if len(digits) >= threshold else digits

				source = left + before + "/" + after + right
				expected = spelled(left) + before + "/" + after + spelled(right)
				with self.subTest(source=source, locale=locale, threshold=threshold):
					self.assertEqual(
						expected,
						normalize(
							source,
							locale,
							spell_from=threshold,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)

	def test_percent_amounts_keep_their_explicit_semantics(self):
		terms = (
			("0", "零", "zero"),
			("1", "一", "one"),
			("2", "二", "two"),
			("9", "九", "nine"),
			("10", "十", "ten"),
			("11", "十一", "eleven"),
			("20", "二十", "twenty"),
			("99", "九十九", "ninety nine"),
			("100", "一百", "one hundred"),
			("101", "一百零一", "one hundred one"),
			("1000", "一千", "one thousand"),
		)
		for term, decimal, sign, space, unit, threshold in product(
			terms,
			(
				("", "", ""),
				(".0", " 点 零", " point zero"),
				(".05", " 点 零 五", " point zero five"),
				(".50", " 点 五 零", " point five zero"),
			),
			(("", "", ""), ("-", "负", "minus "), ("+", "正", "plus ")),
			("", " ", "\u00a0", "\u3000"),
			("%", "％", "‰"),
			(2, 3, 4, 9),
		):
			source = sign[0] + term[0] + decimal[0] + space + unit
			for locale, expected in (
				("zh-CN", sign[1] + ("千分之" if unit == "‰" else "百分之") + term[1] + decimal[1]),
				("en-US", sign[2] + term[2] + decimal[2] + (" per mille" if unit == "‰" else " percent")),
			):
				with self.subTest(source=source, locale=locale, threshold=threshold):
					self.assertEqual(
						expected,
						normalize(
							source,
							locale,
							spell_from=threshold,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)
