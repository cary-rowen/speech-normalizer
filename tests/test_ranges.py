import unittest

from speech_normalizer import ALL_RULES, Money, Number, Pair, Percent, Version, normalize, read, scan


class RangeTests(unittest.TestCase):
	def test_feedback_sentence_and_percent_ranges(self):
		sentence = "已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–14%。"
		self.assertEqual(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–一 四%。",
			normalize(sentence, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
		)
		self.assertEqual(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–one four%。",
			normalize(sentence, "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
		)
		for locale in ("zh-CN", "en-US"):
			for threshold in (4, 9, 17):
				self.assertEqual(
					sentence,
					normalize(
						sentence,
						locale,
						spell_from=threshold,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)
		both_unit_cases = (
			("3%–14%", "百分之三–百分之十四", "百分之三–百分之十四", "three percent–fourteen percent"),
			("3%-14%", "百分之三-百分之十四", "百分之三-百分之十四", "three percent-fourteen percent"),
			("3‰–14‰", "千分之三–千分之十四", "千分之三–千分之十四", "three per mille–fourteen per mille"),
			(
				"10％～20.5％",
				"百分之十～百分之二十 点 五",
				"百分之十～百分之二十 點 五",
				"ten percent～twenty point five percent",
			),
			(
				"10.5 %-20.5%",
				"百分之十 点 五-百分之二十 点 五",
				"百分之十 點 五-百分之二十 點 五",
				"ten point five percent-twenty point five percent",
			),
			("50%–10%", "百分之五十–百分之十", "百分之五十–百分之十", "fifty percent–ten percent"),
		)
		for source, zh, yue, en in both_unit_cases:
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
		omitted_left_cases = (
			("3–14%", "3–一 四%", "3–一 四%", "3–one four%", "3–14%", "3–14%", "3–14%"),
			("3-14%", "3-一 四%", "3-一 四%", "3-one four%", "3-14%", "3-14%", "3-14%"),
			("3 – 14%", "3 – 一 四%", "3 – 一 四%", "3 – one four%", "3 – 14%", "3 – 14%", "3 – 14%"),
			("3– 14%", "3– 一 四%", "3– 一 四%", "3– one four%", "3– 14%", "3– 14%", "3– 14%"),
			("3 –14%", "3 –一 四%", "3 –一 四%", "3 –one four%", "3 –14%", "3 –14%", "3 –14%"),
			(
				"3\u00a0–\u00a014%",
				"3\u00a0–\u00a0一 四%",
				"3\u00a0–\u00a0一 四%",
				"3\u00a0–\u00a0one four%",
				"3\u00a0–\u00a014%",
				"3\u00a0–\u00a014%",
				"3\u00a0–\u00a014%",
			),
			(
				"3\u3000–\u300014%",
				"3\u3000–\u3000一 四%",
				"3\u3000–\u3000一 四%",
				"3\u3000–\u3000one four%",
				"3\u3000–\u300014%",
				"3\u3000–\u300014%",
				"3\u3000–\u300014%",
			),
			("3~14%", "3~一 四%", "3~一 四%", "3~one four%", "3~14%", "3~14%", "3~14%"),
			("3～14%", "3～一 四%", "3～一 四%", "3～one four%", "3～14%", "3～14%", "3～14%"),
			("3—14%", "3—一 四%", "3—一 四%", "3—one four%", "3—14%", "3—14%", "3—14%"),
			(
				"3.5–14.2%",
				"三 点 五–一 四 点 二%",
				"三 點 五–一 四 點 二%",
				"three point five–one four point two%",
				"三 点 五–十四 点 二%",
				"三 點 五–十四 點 二%",
				"three point five–fourteen point two%",
			),
			(
				"3.5-14.2%",
				"三 点 五-一 四 点 二%",
				"三 點 五-一 四 點 二%",
				"three point five-one four point two%",
				"三 点 五-十四 点 二%",
				"三 點 五-十四 點 二%",
				"three point five-fourteen point two%",
			),
			(
				".5–1.5%",
				"零 点 五–一 点 五%",
				"零 點 五–一 點 五%",
				"zero point five–one point five%",
				"零 点 五–一 点 五%",
				"零 點 五–一 點 五%",
				"zero point five–one point five%",
			),
			("-3–14%", "-3–一 四%", "-3–一 四%", "-3–one four%", "-3–14%", "-3–14%", "-3–14%"),
			("-10–-2%", "负一 零–-2%", "負一 零–-2%", "minus one zero–-2%", "-10–-2%", "-10–-2%", "-10–-2%"),
			("-10–+5%", "负一 零–+5%", "負一 零–+5%", "minus one zero–+5%", "-10–+5%", "-10–+5%", "-10–+5%"),
			("3–14‰", "3–一 四‰", "3–一 四‰", "3–one four‰", "3–14‰", "3–14‰", "3–14‰"),
			("14–3%", "一 四–3%", "一 四–3%", "one four–3%", "14–3%", "14–3%", "14–3%"),
			("10–-2%", "一 零–-2%", "一 零–-2%", "one zero–-2%", "10–-2%", "10–-2%", "10–-2%"),
		)
		for source, zh2, yue2, en2, zh4, yue4, en4 in omitted_left_cases:
			for threshold, expected_map in (
				(2, (("zh-CN", zh2), ("yue-Hant-HK", yue2), ("en-US", en2))),
				(4, (("zh-CN", zh4), ("yue-Hant-HK", yue4), ("en-US", en4))),
				(9, (("zh-CN", zh4), ("yue-Hant-HK", yue4), ("en-US", en4))),
				(17, (("zh-CN", zh4), ("yue-Hant-HK", yue4), ("en-US", en4))),
			):
				for locale, expected in expected_map:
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
			("3-14", "3-一 四", "3-一 四", "3-one four", "3-14", "3-14", "3-14"),
			("50-80", "五 零-八 零", "五 零-八 零", "five zero-eight zero", "50-80", "50-80", "50-80"),
			("3–14", "3–一 四", "3–一 四", "3–one four", "3–14", "3–14", "3–14"),
			("3– 14", "3– 一 四", "3– 一 四", "3– one four", "3– 14", "3– 14", "3– 14"),
			("3 –14", "3 –一 四", "3 –一 四", "3 –one four", "3 –14", "3 –14", "3 –14"),
			("0-100", "0-一 零 零", "0-一 零 零", "0-one zero zero", "0-100", "0-100", "0-100"),
			(
				"100-200",
				"一 零 零-二 零 零",
				"一 零 零-二 零 零",
				"one zero zero-two zero zero",
				"100-200",
				"100-200",
				"100-200",
			),
			(
				"1-1000",
				"1-一 零 零 零",
				"1-一 零 零 零",
				"1-one zero zero zero",
				"1-1000",
				"1-1000",
				"1-1000",
			),
			(
				"10-2000",
				"一 零-二 零 零 零",
				"一 零-二 零 零 零",
				"one zero-two zero zero zero",
				"10-2000",
				"10-2000",
				"10-2000",
			),
			(
				"1,000-2,000",
				"一 零 零 零-二 零 零 零",
				"一 零 零 零-二 零 零 零",
				"one zero zero zero-two zero zero zero",
				"1,000-2,000",
				"1,000-2,000",
				"1,000-2,000",
			),
			(
				"1000–2000",
				"一 零 零 零–二 零 零 零",
				"一 零 零 零–二 零 零 零",
				"one zero zero zero–two zero zero zero",
				"1000–2000",
				"1000–2000",
				"1000–2000",
			),
			(
				"10000–20000",
				"一 零 零 零 零–二 零 零 零 零",
				"一 零 零 零 零–二 零 零 零 零",
				"one zero zero zero zero–two zero zero zero zero",
				"10000–20000",
				"10000–20000",
				"10000–20000",
			),
			(
				"3.5-14.2",
				"三 点 五-一 四 点 二",
				"三 點 五-一 四 點 二",
				"three point five-one four point two",
				"三 点 五-十四 点 二",
				"三 點 五-十四 點 二",
				"three point five-fourteen point two",
			),
			(
				"3.5–14.2",
				"三 点 五–一 四 点 二",
				"三 點 五–一 四 點 二",
				"three point five–one four point two",
				"三 点 五–十四 点 二",
				"三 點 五–十四 點 二",
				"three point five–fourteen point two",
			),
			("-5–10", "-5–一 零", "-5–一 零", "-5–one zero", "-5–10", "-5–10", "-5–10"),
			("-10–-2", "负一 零–-2", "負一 零–-2", "minus one zero–-2", "-10–-2", "-10–-2", "-10–-2"),
			("10–3", "一 零–3", "一 零–3", "one zero–3", "10–3", "10–3", "10–3"),
			(
				"10-20KB/s",
				"一 零-二 零KB/s",
				"一 零-二 零KB/s",
				"one zero-two zero KB/s",
				"10-20KB/s",
				"10-20KB/s",
				"10-20KB/s",
			),
			("3–14年", "3–一 四年", "3–一 四年", "3–one four年", "3–14年", "3–14年", "3–14年"),
			(
				"3–14%—见下文",
				"3–一 四%—见下文",
				"3–一 四%—见下文",
				"3–one four%—见下文",
				"3–14%—见下文",
				"3–14%—见下文",
				"3–14%—见下文",
			),
			(
				"3–14%——见下文",
				"3–一 四%——见下文",
				"3–一 四%——见下文",
				"3–one four%——见下文",
				"3–14%——见下文",
				"3–14%——见下文",
				"3–14%——见下文",
			),
			(
				"3–14%—\n50%",
				"3–一 四%—\n百分之五十",
				"3–一 四%—\n百分之五十",
				"3–one four%—\nfifty percent",
				"3–14%—\n百分之五十",
				"3–14%—\n百分之五十",
				"3–14%—\nfifty percent",
			),
		)
		for source, zh2, yue2, en2, zh9, yue9, en9 in cases:
			for threshold, expected_map in (
				(2, (("zh-CN", zh2), ("yue-Hant-HK", yue2), ("en-US", en2))),
				(9, (("zh-CN", zh9), ("yue-Hant-HK", yue9), ("en-US", en9))),
				(17, (("zh-CN", zh9), ("yue-Hant-HK", yue9), ("en-US", en9))),
			):
				for locale, expected in expected_map:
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
		with self.subTest(source="Pages 10-20: 30 items", threshold=9):
			self.assertEqual(
				"Pages 10-20: 30 items",
				normalize("Pages 10-20: 30 items", "en-US", spell_from=9, preserve_integers=True),
			)
		with self.subTest(source="Pages 10-20: 30 items", threshold=2):
			self.assertEqual(
				"Pages one zero-two zero: three zero items",
				normalize("Pages 10-20: 30 items", "en-US", spell_from=2, preserve_integers=True),
			)
		with self.subTest(source="Phase 1 - 2026-03-04"):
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
		self.assertEqual("3–14%", normalize("3–14%", "zh-CN", enabled_rules={"percent"}))
		self.assertEqual("三–十四%", normalize("3–14%", "zh-CN", enabled_rules={"number"}))
		self.assertEqual("3–14%", normalize("3–14%", "zh-CN", enabled_rules=ALL_RULES - {"number"}))
		self.assertEqual("百分之三–百分之十四", normalize("3%–14%", "zh-CN", enabled_rules={"percent"}))
		self.assertEqual("3%–14%", normalize("3%–14%", "zh-CN", enabled_rules=ALL_RULES - {"percent"}))
		self.assertEqual("3%–14%", normalize("3%–14%", "zh-CN", enabled_rules={"number"}))
		self.assertEqual("三-十四", normalize("3-14", "zh-CN", enabled_rules={"number"}))
		self.assertEqual("3-14", normalize("3-14", "zh-CN", enabled_rules=ALL_RULES - {"number"}))
		self.assertEqual("3-14", normalize("3-14", "zh-CN", enabled_rules={"percent"}))

	def test_telephone_numbers_and_four_digit_ascii_hyphens_preserve_integer_policy(self):
		two_part_hyphens = (
			("1234-5678", 4, "一 二 三 四-五 六 七 八", "one two three four-five six seven eight"),
			("9876-5432", 4, "九 八 七 六-五 四 三 二", "nine eight seven six-five four three two"),
			("555-1234", 4, "555-一 二 三 四", "555-one two three four"),
			("555-1234", 2, "五 五 五-一 二 三 四", "five five five-one two three four"),
			("876-5432", 4, "876-五 四 三 二", "876-five four three two"),
			("400-1234567", 4, "400-一 二 三 四 五 六 七", "400-one two three four five six seven"),
			("852-12345678", 4, "852-一 二 三 四 五 六 七 八", "852-one two three four five six seven eight"),
			("010-12345678", 4, "010-一 二 三 四 五 六 七 八", "010-one two three four five six seven eight"),
			("1950-1960年", 4, "一 九 五 零-一 九 六 零年", "one nine five zero-one nine six zero年"),
			("1000-2000", 4, "一 零 零 零-二 零 零 零", "one zero zero zero-two zero zero zero"),
		)
		for source, threshold, zh, en in two_part_hyphens:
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
		# All unlabeled 3+ hyphen chains stay protected whole rather than guessing phone vs. expression
		# syntax by digit width or spacing; existing calendar precedence remains separate.
		for source in ("010-123-456", "400-123-4567", "138-0013-8000", "1-800-555-0199"):
			with self.subTest(source=source):
				spans = list(scan(source, preserve_unicode_numbers=True))
				self.assertEqual([], [s for s in spans if s.value is not None])
				for threshold in (2, 4):
					for locale in ("zh-CN", "en-US"):
						self.assertEqual(
							source,
							normalize(
								source,
								locale,
								spell_from=threshold,
								preserve_integers=True,
								preserve_unicode_numbers=True,
							),
						)

	def test_ambiguities_whole_chain_fallback_and_incomplete_expressions(self):
		unchanged = (
			# Malformed operators, mathematical minus, fullwidth dash, 3+ chains
			"3 - 14 - 20",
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
			# Dates, versions, scale guards, clocks, arithmetic, slash tails
			"v1.2-1.3",
			"version 1.2-1.3",
			"version 1.2 - 3",
			"1.2.3-1.4",
			"1.2.3 - 1.2.4",
			"1～2万元",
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
		# Independent matching units keep their original connectors regardless of order or equality.
		for source, zh, en in (
			("50%-10%", "百分之五十-百分之十", "fifty percent-ten percent"),
			("50%-50%", "百分之五十-百分之五十", "fifty percent-fifty percent"),
			("50%–50%", "百分之五十–百分之五十", "fifty percent–fifty percent"),
			(
				"¥531-¥699",
				"五百三十一元-六百九十九元",
				"five hundred thirty one yuan-six hundred ninety nine yuan",
			),
			("50元～80元/人", "五十元～八十元/人", "fifty yuan～eighty yuan/人"),
		):
			for locale, expected in (("zh-CN", zh), ("en-US", en)):
				with self.subTest(source=source, locale=locale):
					self.assertEqual(
						expected,
						normalize(
							source,
							locale,
							currencies={"¥": "CNY", "$": "USD"},
							spell_from=2,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)
		# Omitted left suffix units and plain numeric pairs follow ordinary number thresholds.
		for source, zh2, en2 in (
			("3 - 14%", "3 - 一 四%", "3 - one four%"),
			("3 -14%", "3 -一 四%", "3 -one four%"),
			("3- 14%", "3- 一 四%", "3- one four%"),
			("-3-14%", "-3-一 四%", "-3-one four%"),
			("03–14%", "零 三–一 四%", "zero three–one four%"),
			("03–14", "零 三–一 四", "zero three–one four"),
			("03 - 14", "零 三 - 一 四", "zero three - one four"),
			("50-80元/人", "五 零-八 零元/人", "five zero-eight zero元/人"),
			("200-100元", "二 零 零-一 零 零元", "two zero zero-one zero zero元"),
			("100 - 20 USD", "一 零 零 - 二 零 USD", "one zero zero - two zero USD"),
			("200 - 100 USD", "二 零 零 - 一 零 零 USD", "two zero zero - one zero zero USD"),
			("3–14℃", "3–一 四℃", "3–one four℃"),
			("3-14℃", "3-一 四℃", "3-one four℃"),
			("x = 3-14", "x = 3-一 四", "x = 3-one four"),
		):
			for locale, expected2 in (("zh-CN", zh2), ("en-US", en2)):
				with self.subTest(source=source, locale=locale, threshold=2):
					self.assertEqual(
						expected2,
						normalize(
							source,
							locale,
							currencies={"¥": "CNY", "$": "USD"},
							spell_from=2,
							preserve_integers=True,
							preserve_unicode_numbers=True,
						),
					)
				with self.subTest(source=source, locale=locale, threshold=4):
					self.assertEqual(
						source,
						normalize(
							source,
							locale,
							currencies={"¥": "CNY", "$": "USD"},
							spell_from=4,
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
					self.assertTrue(all(0 <= s.start < s.end <= len(source) for s in spans))
					self.assertTrue(all(a.end <= b.start for a, b in zip(spans, spans[1:])))
					self.assertEqual(
						[
							(0, len(first), Number(first)),
							(len(source) - len(last), len(source), Number(last)),
						],
						[(s.start, s.end, s.value) for s in spans if s.value is not None],
					)

	def test_numeric_version_suffixes_keep_their_reading(self):
		for source in (
			"0.1.12-1",
			"1.2.3-4",
			"version 1.2.3-4",
			"1.2.3-20260101",
		):
			with self.subTest(source=source):
				self.assertEqual(
					source,
					normalize(
						source, "zh-CN", spell_from=4, preserve_integers=True, preserve_unicode_numbers=True
					),
				)

	def test_labeled_versions_keep_numeric_suffix_policy(self):
		source = "build 2.0-100"
		spans = list(scan(source, preserve_unicode_numbers=True))
		self.assertEqual([], [s for s in spans if isinstance(s.value, Version)])
		for rules in (None, {"version"}, {"number"}):
			self.assertEqual(
				source,
				normalize(source, "zh-CN", spell_from=2, preserve_integers=True, enabled_rules=rules),
			)
		self.assertEqual(
			"version 1.2-100, 3-一 四",
			normalize("version 1.2-100, 3-14", "zh-CN", spell_from=2, preserve_integers=True),
		)

	def test_source_offsets_with_non_bmp_prefix(self):
		source = "💬耗时增加约 3–14%，50-80。"
		spans = list(scan(source, preserve_unicode_numbers=True))
		self.assertFalse(any(isinstance(s.value, Pair) for s in spans))
		values = [(s.start, s.end, source[s.start : s.end], s.value) for s in spans if s.value is not None]
		self.assertEqual(
			values,
			[
				(7, 8, "3", Number("3")),
				(9, 11, "14", Number("14")),
				(13, 15, "50", Number("50")),
				(16, 18, "80", Number("80")),
			],
		)
		self.assertEqual(
			"💬耗时增加约 3–一 四%，五 零-八 零。",
			normalize(source, "zh-CN", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
		)
		self.assertEqual(
			"💬耗时增加约 3–one four%，five zero-eight zero。",
			normalize(source, "en-US", spell_from=2, preserve_integers=True, preserve_unicode_numbers=True),
		)
		units_source = "💬耗时增加约 3%–14%，50元～80元。"
		unit_values = [
			(s.start, s.end, units_source[s.start : s.end], s.value)
			for s in scan(units_source, preserve_unicode_numbers=True)
			if s.value is not None
		]
		self.assertEqual(
			unit_values,
			[
				(7, 9, "3%", Percent("3")),
				(10, 13, "14%", Percent("14")),
				(14, 17, "50元", Money("50", "CNY")),
				(18, 21, "80元", Money("80", "CNY")),
			],
		)


if __name__ == "__main__":
	unittest.main()
