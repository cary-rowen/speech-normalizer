import unittest

from speech_normalizer import ALL_RULES, Number, Pair, Percent, Version, normalize, read, scan


class RangeTests(unittest.TestCase):
	def test_feedback_sentence_and_percent_ranges(self):
		sentence = "已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–14%。"
		self.assertEqual(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 百分之三至百分之十四。",
			normalize(sentence, "zh-CN", preserve_integers=True, preserve_unicode_numbers=True),
		)
		self.assertEqual(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 three percent to fourteen percent。",
			normalize(sentence, "en-US", preserve_integers=True, preserve_unicode_numbers=True),
		)
		cases = (
			("3–14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3-14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3%–14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3%-14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3 – 14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3– 14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3 –14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			(
				"3\u00a0–\u00a014%",
				"百分之三至百分之十四",
				"百分之三至百分之十四",
				"three percent to fourteen percent",
			),
			(
				"3\u3000–\u300014%",
				"百分之三至百分之十四",
				"百分之三至百分之十四",
				"three percent to fourteen percent",
			),
			("3~14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3～14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			("3—14%", "百分之三至百分之十四", "百分之三至百分之十四", "three percent to fourteen percent"),
			(
				"3.5–14.2%",
				"百分之三 点 五至百分之十四 点 二",
				"百分之三 點 五至百分之十四 點 二",
				"three point five percent to fourteen point two percent",
			),
			(
				"3.5-14.2%",
				"百分之三 点 五至百分之十四 点 二",
				"百分之三 點 五至百分之十四 點 二",
				"three point five percent to fourteen point two percent",
			),
			(
				".5–1.5%",
				"百分之零 点 五至百分之一 点 五",
				"百分之零 點 五至百分之一 點 五",
				"zero point five percent to one point five percent",
			),
			(
				"-3–14%",
				"负百分之三至百分之十四",
				"負百分之三至百分之十四",
				"minus three percent to fourteen percent",
			),
			(
				"-10–-2%",
				"负百分之十至负百分之二",
				"負百分之十至負百分之二",
				"minus ten percent to minus two percent",
			),
			(
				"-10–+5%",
				"负百分之十至正百分之五",
				"負百分之十至正百分之五",
				"minus ten percent to plus five percent",
			),
			(
				"3–14‰",
				"千分之三至千分之十四",
				"千分之三至千分之十四",
				"three per mille to fourteen per mille",
			),
			(
				"3‰–14‰",
				"千分之三至千分之十四",
				"千分之三至千分之十四",
				"three per mille to fourteen per mille",
			),
			(
				"10％～20.5％",
				"百分之十至百分之二十 点 五",
				"百分之十至百分之二十 點 五",
				"ten percent to twenty point five percent",
			),
			(
				"10.5 %-20.5%",
				"百分之十 点 五至百分之二十 点 五",
				"百分之十 點 五至百分之二十 點 五",
				"ten point five percent to twenty point five percent",
			),
			("14–3%", "百分之十四至百分之三", "百分之十四至百分之三", "fourteen percent to three percent"),
			("50%–10%", "百分之五十至百分之十", "百分之五十至百分之十", "fifty percent to ten percent"),
			("10–-2%", "百分之十至负百分之二", "百分之十至負百分之二", "ten percent to minus two percent"),
		)
		for source, zh, yue, en in cases:
			for threshold in (2, 4, 9, 17):
				for locale, expected in (("zh-CN", zh), ("yue-Hant-HK", yue), ("en-US", en)):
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

	def test_plain_number_ranges(self):
		cases = (
			("3-14", "三至十四", "三至十四", "three to fourteen"),
			("50-80", "五十至八十", "五十至八十", "fifty to eighty"),
			("3–14", "三至十四", "三至十四", "three to fourteen"),
			("3– 14", "三至十四", "三至十四", "three to fourteen"),
			("3 –14", "三至十四", "三至十四", "three to fourteen"),
			("0-100", "零至一百", "零至一百", "zero to one hundred"),
			("100-200", "一百至二百", "一百至二百", "one hundred to two hundred"),
			("1-1000", "一至一千", "一至一千", "one to one thousand"),
			("10-2000", "十至二千", "十至二千", "ten to two thousand"),
			("1,000-2,000", "一千至二千", "一千至二千", "one thousand to two thousand"),
			("1000–2000", "一千至二千", "一千至二千", "one thousand to two thousand"),
			("10000–20000", "一万至二万", "一萬至二萬", "ten thousand to twenty thousand"),
			(
				"3.5-14.2",
				"三 点 五至十四 点 二",
				"三 點 五至十四 點 二",
				"three point five to fourteen point two",
			),
			(
				"3.5–14.2",
				"三 点 五至十四 点 二",
				"三 點 五至十四 點 二",
				"three point five to fourteen point two",
			),
			("-5–10", "负五至十", "負五至十", "minus five to ten"),
			("-10–-2", "负十至负二", "負十至負二", "minus ten to minus two"),
			("10–3", "十至三", "十至三", "ten to three"),
			("10-20KB/s", "十至二十KB/s", "十至二十KB/s", "ten to twenty KB/s"),
			("3–14年", "三至十四年", "三至十四年", "three to fourteen年"),
			(
				"3–14%—见下文",
				"百分之三至百分之十四—见下文",
				"百分之三至百分之十四—见下文",
				"three percent to fourteen percent—见下文",
			),
			(
				"3–14%——见下文",
				"百分之三至百分之十四——见下文",
				"百分之三至百分之十四——见下文",
				"three percent to fourteen percent——见下文",
			),
			(
				"3–14%—\n50%",
				"百分之三至百分之十四—\n百分之五十",
				"百分之三至百分之十四—\n百分之五十",
				"three percent to fourteen percent—\nfifty percent",
			),
		)
		for source, zh, yue, en in cases:
			for threshold in (2, 4, 9, 17):
				for locale, expected in (("zh-CN", zh), ("yue-Hant-HK", yue), ("en-US", en)):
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
		self.assertEqual(
			"Pages ten to twenty: 30 items",
			normalize("Pages 10-20: 30 items", "en-US", spell_from=9, preserve_integers=True),
		)
		self.assertEqual(
			"Phase 1 - 二 零 二 六年三月四日",
			normalize("Phase 1 - 2026-03-04", "zh-CN", spell_from=9, preserve_integers=True),
		)

	def test_explicit_pair_values_read_endpoints_as_quantities(self):
		for threshold in (2, 4, 9, 17):
			for preserve in (False, True):
				with self.subTest(threshold=threshold, preserve=preserve):
					self.assertEqual(
						"百分之三至百分之十四",
						read(
							Pair(Percent("3"), Percent("14"), "to"),
							"zh-CN",
							spell_from=threshold,
							preserve_integers=preserve,
						),
					)
					self.assertEqual(
						"three percent to fourteen percent",
						read(
							Pair(Percent("3"), Percent("14"), "to"),
							"en-US",
							spell_from=threshold,
							preserve_integers=preserve,
						),
					)
					self.assertEqual(
						"五十至八十",
						read(
							Pair(Number("50"), Number("80"), "to"),
							"zh-CN",
							spell_from=threshold,
							preserve_integers=preserve,
						),
					)
					self.assertEqual(
						"fifty to eighty",
						read(
							Pair(Number("50"), Number("80"), "to"),
							"en-US",
							spell_from=threshold,
							preserve_integers=preserve,
						),
					)
		# Endpoints above 16 digits still spell safely without magnitude overflow.
		large = "1" + "0" * 16
		spoken = read(Pair(Number(large), Number("2" + "0" * 16), "to"), "zh-CN")
		self.assertIn("一 零 零 零", spoken)
		self.assertIn("至二 零 零 零", spoken)

	def test_rule_selection_controls_percent_and_number_ranges(self):
		self.assertEqual("百分之三至百分之十四", normalize("3–14%", "zh-CN", enabled_rules={"percent"}))
		self.assertEqual("3–14%", normalize("3–14%", "zh-CN", enabled_rules=ALL_RULES - {"percent"}))
		self.assertEqual("3–14%", normalize("3–14%", "zh-CN", enabled_rules={"number"}))
		self.assertEqual("三至十四", normalize("3-14", "zh-CN", enabled_rules={"number"}))
		self.assertEqual("3-14", normalize("3-14", "zh-CN", enabled_rules=ALL_RULES - {"number"}))
		self.assertEqual("3-14", normalize("3-14", "zh-CN", enabled_rules={"percent"}))

	def test_telephone_numbers_and_four_digit_ascii_hyphens_preserve_integer_policy(self):
		phones = (
			("1234-5678", 4, "一 二 三 四-五 六 七 八", "one two three four-five six seven eight"),
			("9876-5432", 4, "九 八 七 六-五 四 三 二", "nine eight seven six-five four three two"),
			("555-1234", 4, "555-一 二 三 四", "555-one two three four"),
			("555-1234", 2, "五 五 五-一 二 三 四", "five five five-one two three four"),
			("876-5432", 4, "876-五 四 三 二", "876-five four three two"),
			("400-1234567", 4, "400-一 二 三 四 五 六 七", "400-one two three four five six seven"),
			("852-12345678", 4, "852-一 二 三 四 五 六 七 八", "852-one two three four five six seven eight"),
			("010-12345678", 4, "010-一 二 三 四 五 六 七 八", "010-one two three four five six seven eight"),
			("010-123-456", 2, "零 一 零-一 二 三-四 五 六", "zero one zero-one two three-four five six"),
			(
				"400-123-4567",
				2,
				"四 零 零-一 二 三-四 五 六 七",
				"four zero zero-one two three-four five six seven",
			),
			(
				"138-0013-8000",
				4,
				"138-零 零 一 三-八 零 零 零",
				"138-zero zero one three-eight zero zero zero",
			),
			("1-800-555-0199", 4, "1-800-555-零 一 九 九", "1-800-555-zero one nine nine"),
			("1950-1960年", 4, "一 九 五 零-一 九 六 零年", "one nine five zero-one nine six zero年"),
			("1000-2000", 4, "一 零 零 零-二 零 零 零", "one zero zero zero-two zero zero zero"),
		)
		for source, threshold, zh, en in phones:
			with self.subTest(source=source, threshold=threshold):
				spans = list(scan(source, preserve_unicode_numbers=True))
				self.assertFalse(any(isinstance(s.value, Pair) for s in spans))
				self.assertTrue(
					all(isinstance(s.value, Number) for s in spans if source[s.start : s.end].isdigit())
				)
				self.assertEqual(
					zh,
					normalize(
						source,
						"zh-CN",
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)
				self.assertEqual(
					en,
					normalize(
						source,
						"en-US",
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)

	def test_ambiguities_whole_chain_fallback_and_incomplete_expressions(self):
		unchanged = (
			# Descending/equal percent ranges stay rejected whole
			"50%-10%",
			"50%-50%",
			"50%–50%",
			# Spaced/signed percent ranges, mathematical minus, fullwidth dash, 3+ chains
			"3 - 14 - 20",
			"3 - 14%",
			"3 -14%",
			"3- 14%",
			"-3-14%",
			"3--14%",
			"3−14%",
			"10％－20.5％",
			"涨幅-3–14%",
			"评分-10 - 20",
			"10 --20",
			# Mismatched units, mixed widths, missing unit
			"3%–14‰",
			"3%–14％",
			"10%-20.5",
			"10．5～20.5",
			"１０～20.5",
			"10．5%–20.5%",
			# Whole-chain 3+ fallback
			"3–14–20%",
			"3.5–14.2–20%",
			"10–20–30%",
			"10%–20%–30%",
			"10–20–30% + 40%",
			"10–20–30",
			"10 – 20 – 30",
			"1.2–1.3–1.4",
			# Leading zeros
			"03–14%",
			"03–14",
			"03 - 14",
			# Incomplete expressions
			"3-",
			"3–",
			"3—",
			"3-14-",
			"3–14–",
			"3–14—",
			"3–14 –",
			"3–14 – ",
			"3–14%— ",
			"3-14 -",
			"3–14%–",
			"3–14%—",
			"3-14%-",
			"–14%",
			"—14%",
			# Dates, versions, money, temperatures, scales, clocks, arithmetic, slash tails
			"v1.2-1.3",
			"version 1.2-1.3",
			"version 1.2 - 3",
			"1.2.3-1.4",
			"1.2.3 - 1.2.4",
			"50-80元/人",
			"200-100元",
			"100 - 20 USD",
			"200 - 100 USD",
			"¥531-¥699",
			"1～2万元",
			"3–14℃",
			"3-14℃",
			"10-20 million",
			"10-20万人",
			"3-5 PM",
			"3–14:30",
			"10–12点30分",
			"3–12月31日",
			"3–14.txt",
			"100 - 200/",
			"100 - 200/300",
			"100 - 200/foo",
			"x = 3-14",
			"10%–20% + 30%",
		)
		for source in unchanged:
			for locale in ("zh-CN", "en-US"):
				with self.subTest(source=source, locale=locale):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							currencies={"¥": "CNY", "$": "USD"},
							spell_from=2,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)
		# Equation with right-hand integer and 4-4 ASCII hyphen widths below threshold
		for source in ("3-14=-11", "1950-1960年", "1000-2000"):
			for locale in ("zh-CN", "en-US"):
				with self.subTest(source=source, locale=locale):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							spell_from=9,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)
		# Explicit money range remains supported
		self.assertEqual(
			"五十元至八十元/人",
			normalize("50元～80元/人", "zh-CN", preserve_integers=True, preserve_unicode_numbers=True),
		)

	def test_abstained_number_ranges_follow_plain_number_policy(self):
		# Spaced ASCII hyphens and equal/descending pairs abstain from "to" without suppressing
		# the plain-number threshold or decimal policy on valid endpoints.
		for source, zh2, zh17, en2, en17 in (
			(
				"1000 - 2000",
				"一 零 零 零 - 二 零 零 零",
				"1000 - 2000",
				"one zero zero zero - two zero zero zero",
				"1000 - 2000",
			),
			(
				"1000 -2000",
				"一 零 零 零 -二 零 零 零",
				"1000 -2000",
				"one zero zero zero -two zero zero zero",
				"1000 -2000",
			),
			(
				"1000- 2000",
				"一 零 零 零- 二 零 零 零",
				"1000- 2000",
				"one zero zero zero- two zero zero zero",
				"1000- 2000",
			),
			("200-100", "二 零 零-一 零 零", "200-100", "two zero zero-one zero zero", "200-100"),
			("100-100", "一 零 零-一 零 零", "100-100", "one zero zero-one zero zero", "100-100"),
			("10-3", "一 零-3", "10-3", "one zero-3", "10-3"),
			("10-10", "一 零-一 零", "10-10", "one zero-one zero", "10-10"),
			("10–10", "一 零–一 零", "10–10", "one zero–one zero", "10–10"),
			("3 - 14", "3 - 一 四", "3 - 14", "3 - one four", "3 - 14"),
			("0.00–0", "零 点 零 零–0", "零 点 零 零–0", "zero point zero zero–0", "zero point zero zero–0"),
			(
				"10.5 - 20.5",
				"一 零 点 五 - 二 零 点 五",
				"十 点 五 - 二十 点 五",
				"one zero point five - two zero point five",
				"ten point five - twenty point five",
			),
			("-10 - 20", "负一 零 - 二 零", "-10 - 20", "minus one zero - two zero", "-10 - 20"),
			("10 - -20", "一 零 - 负二 零", "10 - -20", "one zero - minus two zero", "10 - -20"),
			(
				"100 - 200MB",
				"一 零 零 - 二 零 零MB",
				"100 - 200MB",
				"one zero zero - two zero zero MB",
				"100 - 200MB",
			),
		):
			with self.subTest(source=source):
				self.assertEqual(
					zh2,
					normalize(
						source, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
					),
				)
				self.assertEqual(
					zh17,
					normalize(
						source, "zh-CN", spell_from=17, preserve_integers=True, preserve_unicode_numbers=True
					),
				)
				self.assertEqual(
					en2,
					normalize(
						source, "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True
					),
				)
				self.assertEqual(
					en17,
					normalize(
						source, "en-US", spell_from=17, preserve_integers=True, preserve_unicode_numbers=True
					),
				)
				self.assertEqual(
					source,
					normalize(
						source,
						"zh-CN",
						spell_from=2,
						enabled_rules=ALL_RULES - {"number"},
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)

	def test_horizontal_spaces_preserve_subtraction(self):
		for space in ("\t", "\u001f", "\u00a0", "\u1680", "\u2009", "\u202f", "\u205f", "\u3000"):
			for source, first, last in (
				(f"10.5{space}-{space}20.5", "10.5", "20.5"),
				(f"10.5{space}-20.5", "10.5", "20.5"),
				(f"3{space}-{space}14", "3", "14"),
			):
				with self.subTest(source=source):
					spans = list(scan(source, preserve_unicode_numbers=True))
					self.assertEqual(
						[
							(0, len(first), Number(first)),
							(len(first), len(source) - len(last), None),
							(len(source) - len(last), len(source), Number(last)),
						],
						[(s.start, s.end, s.value) for s in spans],
					)

	def test_numeric_version_suffixes_keep_their_reading(self):
		for source, expected in (
			("0.1.12-1", "零 点 一 点 一 二-1"),
			("1.2.3-4", "一 点 二 点 三-4"),
			("version 1.2.3-4", "version 一 点 二 点 三-4"),
			("1.2.3-20260101", "一 点 二 点 三-二 零 二 六 零 一 零 一"),
		):
			with self.subTest(source=source):
				self.assertEqual(
					expected,
					normalize(
						source, "zh-CN", spell_from=4, preserve_integers=True, preserve_unicode_numbers=True
					),
				)

	def test_labeled_versions_keep_numeric_suffix_policy(self):
		source = "build 2.0-100"
		spans = list(scan(source, preserve_unicode_numbers=True))
		self.assertEqual([(6, 9)], [(s.start, s.end) for s in spans if isinstance(s.value, Version)])
		for rules, expected in (
			(None, "build 二 点 零-一 零 零"),
			({"version"}, "build 二 点 零-100"),
			({"number"}, "build 2.0-一 零 零"),
		):
			self.assertEqual(
				expected,
				normalize(source, "zh-CN", spell_from=2, preserve_integers=True, enabled_rules=rules),
			)
		self.assertEqual(
			"version 一 点 二-一 零 零, 三至十四",
			normalize("version 1.2-100, 3-14", "zh-CN", spell_from=2, preserve_integers=True),
		)

	def test_source_offsets_with_non_bmp_prefix(self):
		source = "💬耗时增加约 3–14%，50-80。"
		spans = list(scan(source, preserve_unicode_numbers=True))
		pairs = [
			(s.start, s.end, source[s.start : s.end], s.value) for s in spans if isinstance(s.value, Pair)
		]
		self.assertEqual(
			pairs,
			[
				(7, 12, "3–14%", Pair(Percent("3"), Percent("14"), "to")),
				(13, 18, "50-80", Pair(Number("50"), Number("80"), "to")),
			],
		)
		self.assertEqual(
			"💬耗时增加约 百分之三至百分之十四，五十至八十。",
			normalize(source, "zh-CN", preserve_integers=True, preserve_unicode_numbers=True),
		)
		self.assertEqual(
			"💬耗时增加约 three percent to fourteen percent，fifty to eighty。",
			normalize(source, "en-US", preserve_integers=True, preserve_unicode_numbers=True),
		)


if __name__ == "__main__":
	unittest.main()
