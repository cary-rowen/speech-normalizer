import re
import unittest

from speech_normalizer import Money, normalize, scan
from speech_normalizer.money import HORIZONTAL_SPACE


class MoneyBoundaryTests(unittest.TestCase):
	def test_malformed_money_tail_consumes_complete_endpoints(self):
		for prefix in ("¥", "USD ", "-¥", "+USD "):
			for operand in ("-2", "2万", "2万元", "2 million USD", "2百万", "2m"):
				text = "¥1—- " + prefix + operand + "— ¥3"
				self.assertEqual(text, normalize(text, "en-US", currencies={"¥": "CNY"}))
				for separator in ("至", " 到 "):
					text = "¥1—- " + prefix + operand + separator + " ¥3"
					self.assertEqual(
						"¥1—- " + prefix + operand + separator + " three yuan",
						normalize(text, "en-US", currencies={"¥": "CNY"}),
					)
		self.assertEqual("一元—二元", normalize("¥1—¥2", "zh-CN", currencies={"¥": "CNY"}))
		self.assertEqual(
			"¥1—- ¥2万\n百分之五十", normalize("¥1—- ¥2万\n50%", "zh-CN", currencies={"¥": "CNY"})
		)

	def test_money_punctuation_keeps_following_expressions_independent(self):
		for locale in ("zh-CN", "en-US"):
			for threshold in (2, 4, 9):

				def render(text):
					return normalize(
						text,
						locale,
						currencies={"$": "USD", "¥": "CNY"},
						spell_from=threshold,
						preserve_integers=True,
					)

				for first in ("$100", "100元", "¥100+20", "¥100/20", "¥100-20"):
					for separator in (". ", ", ", ".\t", ",\u3000"):
						for last in ("50%", "2026", "1,000,000", "2026-03-04", "200 USD", ".5"):
							text = first + separator + last
							self.assertEqual(render(first) + separator + render(last), render(text), text)

	def test_english_scale_amounts_use_the_same_path_as_decimals(self):
		for scale in ("thousand", "million", "billion", "trillion"):
			for currency in ("USD", "EUR"):
				for locale in ("zh-CN", "en-US"):
					for threshold in (2, 4, 9):
						options = {"spell_from": threshold, "preserve_integers": True}
						self.assertEqual(
							normalize(f"100.0 {scale} {currency}", locale, **options),
							normalize(f"100 {scale} {currency}", locale, **options),
						)

	def test_horizontal_spaces_share_monetary_boundaries(self):
		space_pattern = re.compile(HORIZONTAL_SPACE)
		for space in map(chr, range(0x3100)):
			if not space_pattern.fullmatch(space):
				continue
			for source, expected in (
				("价格 USD{0}12.50", "价格 十二美元五十美分"),
				("100{0}元", "一百元"),
				("满 100{0}-20元", "满 一 零 零{0}-二 零元"),
				("100{0}-$20", "100{0}-$20"),
				("5000{0}～{0}1万元", "5000{0}～{0}1万元"),
			):
				self.assertEqual(
					normalize(
						source.format(space),
						"zh-CN",
						currencies={"$": "USD"},
						spell_from=2,
						preserve_integers=True,
					),
					expected.format(space),
				)

	def test_money_does_not_consume_the_next_line(self):
		for newline in ("\n", "\r\n", "\r", "\v", "\f", "\x85", "\u2028", "\u2029"):
			for source, expected in (
				("日期：2026-03-04", "日期：二 零 二 六年三月四日"),
				("2026-03-04", "二 零 二 六年三月四日"),
				("第二项：¥200", "第二项：二百元"),
				("折扣：50%", "折扣：百分之五十"),
				("12345678", "一 二 三 四 五 六 七 八"),
				("万", "万"),
			):
				text = "¥100" + newline + source
				self.assertEqual(
					normalize(text, "zh-CN", currencies={"¥": "CNY"}, spell_from=2, preserve_integers=True),
					"一百元" + newline + expected,
				)

	def test_unicode_money_boundaries_and_invalid_groups(self):
		currencies = {"¥": "CNY", "$": "USD", "£": "GBP"}
		spaces = ("", " ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009", "\n", "\r", "\u2028")
		for label, reading in (
			("¥", "二元五角"),
			("人民币", "二元五角"),
			("$", "二美元五十美分"),
			("USD", "二美元五十美分"),
			("£", "二英镑五十便士"),
			("EUR", "二欧元五十欧分"),
		):
			for space in spaces:
				for suffix in ("万左右", "mil", "lakh", "仟", "角", "美分", "cents", "个亿", "items"):
					text = label + "2.5" + space + suffix
					self.assertEqual(
						normalize(text, "zh-CN", currencies=currencies, spell_from=2, preserve_integers=True),
						reading + space + suffix if space in ("\n", "\r", "\u2028") else text,
					)
		for space in spaces[:-3]:
			self.assertEqual(normalize("¥2.5" + space + "万", "zh-CN", currencies=currencies), "二万五千元")
		for prefix in ("", "¥", "USD "):
			for number in ("0,100", "00,100", "000,100", "0,100.50"):
				text = prefix + number
				self.assertEqual(
					normalize(text, "zh-CN", currencies=currencies, spell_from=2, preserve_integers=True),
					text,
				)

	def test_monetary_qualifiers_never_shrink_the_amount(self):
		currencies = {"¥": "CNY", "$": "USD", "£": "GBP"}
		for label in ("¥", "人民币", "$", "USD", "£", "EUR"):
			for space in ("", " ", "\t", "\u00a0", "\u202f"):
				for suffix in ("亿元投资", "百万预算", "M", "bn", "millions", "billions"):
					text = label + "2.5" + space + suffix
					self.assertEqual(
						normalize(text, "zh-CN", currencies=currencies, spell_from=2, preserve_integers=True),
						text,
					)
		for space in ("", " ", "\t", "\u00a0", "\u202f"):
			text = "¥1.2" + space + "万"
			self.assertEqual([s.value for s in scan(text, currencies=currencies)], [Money("12000", "CNY")])


if __name__ == "__main__":
	unittest.main()
