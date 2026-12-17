import unittest
from datetime import date

from speech_normalizer import Date, Money, Time, normalize, scan


class ReviewRegressionTests(unittest.TestCase):
	def test_operator_runs_and_detached_units_remain_in_the_quantity_chain(self):
		for operand in ("2+-", "2/-", "2//3", "2 %", "2 ％", "2 % +3"):
			text = "1%/" + operand + " +3.5"
			self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("1%/2/file.txt plus three point five", normalize("1%/2/file.txt +3.5", "en-US"))
		self.assertEqual("1%/2 %\nplus three point five", normalize("1%/2 %\n+3.5", "en-US"))

	def test_clock_tails_cannot_expose_partial_values(self):
		for head in ("12点30分", "duration:12:30"):
			for tail in (":5", ":５", "+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000"):
				text = head + tail
				self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("twelve thirty, plus zero point five", normalize("12点30分, +.5", "en-US"))
		self.assertEqual("twelve thirty\nplus zero point five", normalize("12点30分\n+.5", "en-US"))
		for head in ("2026-03-04T12:30+08:00", "12点30分", "duration:12:30"):
			for newline in ("\n", "\r\n", "\u2028"):
				for tail in ("+0.5", "50%", "Next sentence"):
					self.assertEqual(
						normalize(head, "en-US") + newline + normalize(tail, "en-US"),
						normalize(head + newline + tail, "en-US"),
					)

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
		self.assertEqual("1%/2/file.txt plus three point five", normalize("1%/2/file.txt +3.5", "en-US"))

	def test_malformed_money_tail_consumes_complete_endpoints(self):
		for prefix in ("¥", "USD ", "-¥", "+USD "):
			for operand in ("-2", "2万", "2万元", "2 million USD", "2百万", "2m"):
				for separator in ("—", "至", " 到 "):
					text = "¥1—- " + prefix + operand + separator + " ¥3"
					self.assertEqual(text, normalize(text, "en-US", currencies={"¥": "CNY"}))
		self.assertEqual("一元至二元", normalize("¥1—¥2", "zh-CN", currencies={"¥": "CNY"}))
		self.assertEqual(
			"¥1—- ¥2万\n百分之五十", normalize("¥1—- ¥2万\n50%", "zh-CN", currencies={"¥": "CNY"})
		)

	def test_field_labels_preserve_addresses_without_protecting_clock_labels(self):
		for label in ("mac:", "ip:", "Address:", "host_id:", "地址:", "网卡:", "mac-1:", "eth0.1:"):
			for address in ("aa:11:bb:22:cc:33", "2001:db8:0:0:0:0:0:1", "2001:db8::1"):
				text = label + address
				self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("duration:twelve minutes thirty seconds", normalize("duration:12:30", "en-US"))

	def test_invalid_timezones_do_not_expose_decimal_fragments(self):
		for sign in ("+", "-", "－", "＋", "−", "–", "—"):
			for space in ("", " ", "\t", "\u00a0", "\u3000"):
				for prefix in ("2026-03-04T12:30", "-2026.03.04T12:30"):
					text = prefix + space + sign + space + ".5"
					for locale in ("zh-CN", "en-US"):
						self.assertEqual(text, normalize(text, locale, spell_from=2, preserve_integers=True))

	def test_percent_arithmetic_is_not_partially_verbalized(self):
		for sign in ("+", "-", "－", "＋", "−", "–", "—", "~", "～"):
			for space in ("", " ", "\t", "\u00a0", "\u3000"):
				for middle in (sign, sign + space + "–"):
					text = "10%" + space + middle + space + "20%"
					for locale in ("zh-CN", "en-US"):
						self.assertEqual(text, normalize(text, locale, spell_from=2, preserve_integers=True))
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
		self.assertEqual("duration:twelve minutes thirty seconds", normalize("duration:12:30", "en-US"))
		self.assertEqual("ratio:twelve to thirty", normalize("ratio:12:30", "en-US"))
		self.assertEqual(
			"duration:twelve minutes thirty seconds, fifty percent",
			normalize("duration:12:30, 50%", "en-US"),
		)
		self.assertEqual("ratio:twelve to thirty, two point five", normalize("ratio:12:30, 2.5", "en-US"))
		self.assertEqual(
			"one yuan—\nfifty percent",
			normalize("¥1—\n50%", "en-US", currencies={"¥": "CNY"}),
		)
		self.assertEqual(
			"one yuan to two yuan—\ntwo point five",
			normalize("¥1—¥2—\n2.5", "en-US", currencies={"¥": "CNY"}),
		)
		self.assertEqual("one point two-v one dot three", normalize("1.2-v1.3", "en-US"))
		self.assertEqual("app1.2-v one dot three.zip", normalize("app1.2-v1.3.zip", "en-US"))

	def test_quantity_and_money_operator_spaces_stay_linear(self):
		from time import perf_counter

		start = perf_counter()
		space = " " * 16000
		for text in (
			"10%-" + space + "abc",
			"10% -" + space + "abc",
			"50%/" + space + "items",
			"¥100 +" + space + "abc",
			"¥100 + -" + space + "abc",
		):
			normalize(text, "zh-CN", currencies={"¥": "CNY"}, preserve_integers=True)
		self.assertLess(perf_counter() - start, 5)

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
		self.assertEqual(
			"app2-zero dot one dot one two.zip", normalize("app2-0.1.12.zip", "en-US", preserve_integers=True)
		)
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

	def test_monetary_whitespace_does_not_backtrack_between_optional_fields(self):
		from time import perf_counter

		start = perf_counter()
		space = " " * 16000
		for tail in ("+ 1", "abc", "50%", "200", "- 200"):
			text = "¥100" + space + tail
			self.assertEqual(text, normalize(text, "zh-CN", currencies={"¥": "CNY"}, preserve_integers=True))
		text = "USD" + space + "100+1"
		self.assertEqual(text, normalize(text, "en-US", preserve_integers=True))
		self.assertEqual("一百美元", normalize("USD" + space + "100", "zh-CN"))
		self.assertLess(perf_counter() - start, 5)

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
		from speech_normalizer.money import HORIZONTAL_SPACE
		import re

		space_pattern = re.compile(HORIZONTAL_SPACE)
		for space in map(chr, range(0x3100)):
			if not space_pattern.fullmatch(space):
				continue
			for source, expected in (
				("价格 USD{0}12.50", "价格 十二美元五十美分"),
				("100{0}元", "一百元"),
				("满 100{0}-20元", "满 100{0}-20元"),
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
					"¥100" + newline + expected,
				)

	def test_percentages_share_horizontal_whitespace(self):
		for space in (" ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009"):
			for number in ("10", "10.5", "-10.5", "+10.5"):
				for unit in ("%", "％", "‰"):
					for threshold in (2, 4, 9):
						self.assertEqual(
							normalize(number + space + unit, "zh-CN", spell_from=threshold),
							normalize(number + unit, "zh-CN", spell_from=threshold),
						)

	def test_calendar_signs_and_path_prefixes_do_not_change_values(self):
		for sign in ("-", "+", "－", "＋", "−", "–", "—"):
			for calendar in ("2026年03月05日", "2026-03-05", "3月5日"):
				for prefix in ("", "活动 ", "2026年03月04日"):
					text = prefix + sign + calendar
					self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		for prefix in ("-", ".", ".-", "--", ""):
			for path in ("/foo", "./foo", "../foo", "C:\\foo", "folder/"):
				for value in ("2026-03-04", "50%", "12.5", "123456"):
					text = prefix + path + "[" + value + "]"
					self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		self.assertEqual(
			normalize("-222kb/s", "zh-CN", spell_from=2, preserve_integers=True), "负二 二 二kb/s"
		)

	def test_path_like_and_spaced_clock_chains_remain_whole(self):
		for fragment in ("a-", "a.", ".-", "1: 1:"):
			text = fragment * 10000 + ("a" if ":" in fragment else "0")
			self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)

	def test_signed_structures_do_not_become_number_fragments(self):
		for sign in ("-", "+", "－", "＋", "−", "–", "—", "~", "～"):
			for space in ("", " ", "\u00a0", "\u3000"):
				for clock in ("12点30分", "12点30分45.5秒", "08:00 AM"):
					for prefix in ("", "10点30分"):
						text = prefix + sign + space + clock
						self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		for sign in ("-", "+", "－", "＋", "−", "–", "—"):
			for text in (sign + "2026.03.05", sign + "10.03.2026", sign + "2026-03-04T12:30+08.5"):
				self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		for operator in ("+", "＋", "-", "－", "−", ":", "：", "/", "／"):
			for space in ("", " ", "\u00a0", "\u3000"):
				for tail in ("20,000", "20,50%", "20,2026-03-04", "20.5", ".5", "20 + .5"):
					text = "¥100" + operator + space + tail
					self.assertEqual(normalize(text, "zh-CN", spell_from=2, preserve_integers=True), text)
		for separator in ("-", "−", "–", "－"):
			self.assertEqual(
				normalize(f"29{separator}02{separator}2024", "zh-CN", preserve_integers=True),
				"二 零 二 四年二月二十九日",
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

	def test_unicode_money_boundaries_and_invalid_groups(self):
		currencies = {"¥": "CNY", "$": "USD", "£": "GBP"}
		spaces = ("", " ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009", "\n", "\r", "\u2028")
		for label in ("¥", "人民币", "$", "USD", "£", "EUR"):
			for space in spaces:
				for suffix in ("万左右", "mil", "lakh", "仟", "角", "美分", "cents", "个亿", "items"):
					text = label + "2.5" + space + suffix
					self.assertEqual(
						normalize(text, "zh-CN", currencies=currencies, spell_from=2, preserve_integers=True),
						text,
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

	def test_long_clock_candidates_remain_whole(self):
		for fragment in ("1:", "1:1.2:", "1:1/1:"):
			text = fragment * 5000 + "1:"
			self.assertEqual(normalize(text, "zh-CN", preserve_integers=True), text)
			spans = list(scan(text))
			self.assertLessEqual(len(spans), 2)
		for hour in ("000", "008", "012", "024", "100"):
			for suffix in (" AM", " PM"):
				text = hour + ":00" + suffix
				self.assertEqual(normalize(text, "en-US", spell_from=2, preserve_integers=True), text)

	def test_clock_and_calendar_validation_grids(self):
		for hour in range(27):
			for minute in range(62):
				for second in (0, 1, 59, 60, 99):
					text = f"{hour:02}点{minute:02}分{second:02}秒"
					values = [s.value for s in scan(text) if isinstance(s.value, Time)]
					valid = (
						minute < 60 and second < 60 and (hour < 24 or hour == 24 and minute == second == 0)
					)
					self.assertEqual(bool(values), valid, text)
		for year in (0, 1900, 2000, 2024, 2026, 2100, 9999):
			for month in range(14):
				for day in range(33):
					text = f"{year:04}-{month:02}-{day:02}"
					try:
						date(year, month, day)
						valid = True
					except ValueError:
						valid = False
					values = [s.value for s in scan(text) if isinstance(s.value, Date)]
					self.assertEqual(bool(values), valid, text)
		for hour in range(26):
			for marker in ("am", "PM"):
				text = f"{hour:02}:30 {marker}"
				self.assertEqual(any(isinstance(s.value, Time) for s in scan(text)), 1 <= hour <= 12, text)

	def test_monetary_qualifiers_never_shrink_the_amount(self):
		currencies = {"¥": "CNY", "$": "USD", "£": "GBP"}
		for label in ("¥", "人民币", "$", "USD", "£", "EUR"):
			for space in ("", " ", "\t", "\u00a0", "\u202f"):
				for suffix in ("万左右", "亿元投资", "百万预算", "M", "bn", "millions", "billions"):
					text = label + "2.5" + space + suffix
					self.assertEqual(
						normalize(text, "zh-CN", currencies=currencies, spell_from=2, preserve_integers=True),
						text,
					)
		for space in ("", " ", "\t", "\u00a0", "\u202f"):
			text = "¥1.2" + space + "万"
			self.assertEqual([s.value for s in scan(text, currencies=currencies)], [Money("12000", "CNY")])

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
