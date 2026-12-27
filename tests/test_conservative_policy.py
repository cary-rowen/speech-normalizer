"""Handwritten contracts for explicit formats and ordinary-number fallback."""

import itertools
import unittest

from speech_normalizer import (
	DottedNumber,
	IPv4,
	Money,
	Number,
	Pair,
	Percent,
	Temperature,
	Version,
	normalize,
	read,
	scan,
)


class ConservativePolicyTests(unittest.TestCase):
	def values(self, text, **options):
		return [span.value for span in scan(text, **options) if span.value is not None]

	def test_connectors_do_not_infer_ranges(self):
		for first, last, sep, space in itertools.product(
			("0", "01", "3", "99", "100", "1000"),
			("0", "01", "3", "1000"),
			("-", "–", "—", "~", "～"),
			("", " ", "\u00a0", "\u3000"),
		):
			text = first + space + sep + space + last
			with self.subTest(text=text):
				self.assertEqual([Number(first), Number(last)], self.values(text))
				self.assertEqual([], self.values(text, enabled_rules={"percent"}))
		for text in ("表2-8", "GB/T 15834—2011", "99-1000", "100-1000"):
			self.assertFalse(any(isinstance(v, Pair) for v in self.values(text)))

	def test_units_are_independent_or_both_ordinary(self):
		for sep, space in itertools.product(("-", "–", "—", "~", "～"), ("", " ", "\u00a0", "\u3000")):
			connector = space + sep + space
			for suffix, make in (
				("%", Percent),
				("‰", lambda n: Percent(n, True)),
				("℃", lambda n: Temperature(n, "℃")),
				("℉", lambda n: Temperature(n, "℉")),
				("°", lambda n: Temperature(n, "°")),
				("元", lambda n: Money(n, "CNY")),
			):
				with self.subTest(connector=connector, suffix=suffix):
					self.assertEqual(
						[make("10"), make("20")], self.values("10" + suffix + connector + "20" + suffix)
					)
					self.assertEqual(
						[Number("10"), Number("20")], self.values("10" + connector + "20" + suffix)
					)
		for text in ("1～2万元", "3%–14‰", "10%℃", "10元-20美元", "3-14-20%", "10℃-20℉"):
			with self.subTest(text=text):
				self.assertEqual([], self.values(text))
		self.assertEqual(
			[Temperature("-10", "℃"), Temperature("20", "℃")],
			self.values("温度-10℃-20℃"),
		)
		self.assertEqual("十元到二十元", normalize("10元到20元", "zh-CN"))
		self.assertEqual("ten yuan至twenty yuan", normalize("10元至20元", "en-US"))
		self.assertEqual("百分之一百", normalize("100%", "zh-CN", spell_from=2))
		self.assertEqual("5-一 五%", normalize("5-15%", "zh-CN", spell_from=2, preserve_integers=True))

	def test_money_boundaries_do_not_cross_lines(self):
		for newline in ("\n", "\r\n", "\v", "\f", "\x85", "\u2028", "\u2029"):
			for text, reading in (("¥100", "一百元"), ("¥1—¥2", "一元—二元")):
				with self.subTest(text=text, newline=newline):
					self.assertEqual(
						reading + newline + "百分之五十",
						normalize(text + newline + "50%", "zh-CN", currencies={"¥": "CNY"}),
					)

	def test_labels_do_not_guess_colon_semantics(self):
		for label in ("", "时长", "比例", "countdown ", "duration: ", "duration:", "ratio ", "score "):
			for text, fields in (("08:05", ("08", "05")), ("01:30", ("01", "30")), ("16:9", ("16", "9"))):
				with self.subTest(label=label, text=text):
					self.assertEqual([Number(x) for x in fields], self.values(label + text))
		self.assertEqual("零 八:零 五", normalize("08:05", "zh-CN", spell_from=2, preserve_integers=True))
		self.assertEqual("时长1時30分", normalize("时长1時30分", "zh-CN", preserve_integers=True))

	def test_dates_do_not_guess_day_month_order(self):
		for first, last in itertools.product(("02", "03", "04", "13", "29"), ("02", "03", "04", "13", "29")):
			text = first + "/" + last + "/2026"
			self.assertEqual([Number(first), Number(last), Number("2026")], self.values(text))
		self.assertEqual("二 零 二 六年三月四日", normalize("2026-03-04", "zh-CN"))
		self.assertEqual("九点零二分三十二秒", normalize("9点2分32秒", "zh-CN"))

	def test_dotted_numbers_have_no_octet_cliff(self):
		for last in ("0", "00", "1", "255", "256", "19045", "123456789"):
			text = "1.2.3." + last
			self.assertEqual([DottedNumber(("1", "2", "3", last))], self.values(text))
			self.assertEqual([], self.values(text, enabled_rules={"ipv4"}))
			self.assertEqual([], self.values(text, enabled_rules={"version"}))
		self.assertEqual([Version(("1", "2", "345"))], self.values("v1.2.345"))
		self.assertEqual([IPv4(("192", "168", "1", "1"))], self.values("https://192.168.1.1/a"))
		self.assertEqual([], self.values("https://192.168.01.1/a"))
		self.assertEqual("一 点 二 点 三百四十五", normalize("1.2.345", "zh-CN", spell_from=4))
		self.assertEqual("v一 点 二 点 三 四 五", normalize("v1.2.345", "zh-CN", spell_from=4))

	def test_protected_text_has_no_partial_rewrite(self):
		for text in (
			"package-0.1.12.zip",
			"file-192.168.10.1",
			"0.1.12-1",
			"1.2.3-20260101",
			"version 1.2-3",
			"192.168..1.1",
			"1.2.3.4.5/24",
			"user@10.0.0.1",
			"1.2.3/24",
			"file-12-34",
			"AB-12-34",
			"12-34 + 56",
			"¥10-¥20 + ¥30",
			"10°-18° C",
			"10-18° C",
			"10°-18° /s",
		):
			with self.subTest(text=text):
				self.assertEqual([], self.values(text, currencies={"¥": "CNY"}))
				self.assertEqual(text, normalize(text, "zh-CN", spell_from=2, currencies={"¥": "CNY"}))
		for text in ("10.0.19045.4046", "192.168..1.1", "5-15%", "08:05", "03/04/2026"):
			spans = list(scan(text))
			self.assertTrue(all(0 <= s.start < s.end <= len(text) for s in spans))
			self.assertTrue(all(a.end <= b.start for a, b in zip(spans, spans[1:])))

	def test_explicit_pair_api_is_preserved(self):
		self.assertEqual("五至十五", read(Pair(Number("5"), Number("15"), "to"), "zh-CN", spell_from=2))

	def test_currency_prefixes_do_not_bypass_compound_protection(self):
		for number, prefix, space, connector in itertools.product(
			("100", "100.5"),
			("USD ", "人民币", "-¥", "US$", "+CNY "),
			("", " ", "\u00a0", "\u3000"),
			("-", "–", "~"),
		):
			text = number + space + connector + space + prefix + "200"
			with self.subTest(text=text):
				self.assertEqual([], self.values(text, currencies={"¥": "CNY", "$": "USD"}))
		self.assertEqual([], self.values("100 - USD 200 million"))

	def test_explicit_money_connectors_preserve_spacing(self):
		for left, right, connector, before, after in itertools.product(
			("10元", "¥10"),
			("20元", "¥20"),
			("至", "到"),
			("", " ", "\u00a0", "\u3000"),
			("", " ", "\u00a0", "\u3000"),
		):
			text = left + before + connector + after + right
			with self.subTest(text=text):
				self.assertEqual(
					"十元" + before + connector + after + "二十元",
					normalize(text, "zh-CN", currencies={"¥": "CNY"}),
				)
		for connector in (" to ", " TO ", "\u00a0to\u00a0"):
			self.assertEqual(
				"ten US dollars" + connector + "twenty US dollars",
				normalize("$10" + connector + "$20", "en-US", currencies={"$": "USD"}),
			)

	def test_compound_dates_and_long_chains_stay_whole(self):
		for text in (
			"100-1234-5678-90",
			"010-1234-5678-9012",
			"1-8000-555-0199",
			"10–2026-03-04",
			"10-2026/03/04",
			"10-2026-03-04T08:05",
			"2025-2026年3月4日",
			"1.2.3– 2026-03-04",
		):
			with self.subTest(text=text):
				self.assertEqual([], self.values(text))
		for text, expected in (
			("Phase 1 - 2026-03-04", "Phase 1 - 二 零 二 六年三月四日"),
			("10 ~ 2026-03-04", "10 ~ 二 零 二 六年三月四日"),
		):
			self.assertEqual(expected, normalize(text, "zh-CN", preserve_integers=True))

	def test_compound_colons_distinguish_prose_from_numeric_tails(self):
		for text, expected in (
			("5%-15%：限时", "百分之五-百分之十五：限时"),
			("10元-20元：优惠", "十元-二十元：优惠"),
			("10℃-20℃：适宜", "十摄氏度-二十摄氏度：适宜"),
			("10-20：完成", "一 零-二 零：完成"),
			("Pages 10-20:", "Pages 一 零-二 零:"),
			("08：05", "零 八：零 五"),
		):
			with self.subTest(text=text):
				self.assertEqual(
					expected,
					normalize(
						text,
						"zh-CN",
						spell_from=2,
						preserve_integers=True,
						preserve_unicode_numbers=True,
					),
				)
		for prefix, colon, tail in itertools.product(
			("10-20", "5%-15%", "03/04/2026"),
			(":", "："),
			("30%", "30元", "30℃", "12点30分", "v1.2.3", "USD200"),
		):
			text = prefix + colon + tail
			with self.subTest(text=text):
				self.assertEqual([], self.values(text))

	def test_rejected_tails_and_quantity_boundaries_are_symmetric(self):
		for text in (
			"–10%-20%",
			"—10℃-20℃",
			"℃10℃-20℃",
			"3-14-.",
			"3–14% –.",
			"3-14--",
			"3-14%--",
			"1.2.3／100元",
			"1.2.3＋100",
			"03/04/2026+ .5",
		):
			with self.subTest(text=text):
				self.assertEqual([], self.values(text))
		for operator, endpoints in itertools.product(("+", "/"), ("20%-30%", "10°-18°", "10℃-20℃")):
			text = "10 " + operator + " " + endpoints
			self.assertEqual([Number("10")], self.values(text))

	def test_dates_keep_independent_neighbors(self):
		for connector in (" - ", " ~ ", "～", " / "):
			self.assertEqual(
				"二 零 二 六年三月四日" + connector + "二 零 二 六年三月五日",
				normalize("2026-03-04" + connector + "2026-03-05", "zh-CN"),
			)
		self.assertEqual("三月四日~三月五日", normalize("3月4日~3月5日", "zh-CN"))
		self.assertEqual(
			"2026-03-04 - 五百",
			normalize(
				"2026-03-04 - 500",
				"zh-CN",
				enabled_rules={"number"},
			),
		)
		for text in ("2026-03-04+ .5", "03/04/2026+ .5"):
			self.assertEqual([], self.values(text))
		for connector, tail in itertools.product(
			("-", "–", "~", "～"),
			(
				"1234-5678-90",
				"2026-99-99",
				"2026-03-04",
				"123-456-789",
			),
		):
			self.assertEqual([], self.values("10" + connector + tail))
