import unittest

from speech_normalizer import (
	Date,
	DateTime,
	Duration,
	IPv4,
	Money,
	Number,
	Pair,
	Percent,
	Ratio,
	Temperature,
	Time,
	Version,
	normalize,
	read,
	scan,
	separate_words,
)

CURRENCIES = {"$": "USD", "¥": "CNY", "￥": "CNY", "£": "GBP"}


def _recorder(formatter=None):
	calls: list[str] = []

	def callback(digits: str) -> str:
		if not (digits and digits.isascii() and digits.isdecimal()):
			raise AssertionError(f"Expected nonempty ASCII digits, got {digits!r}")
		calls.append(digits)
		return f"[{digits}]" if formatter is None else formatter(digits)

	return calls, callback


class SpellDigitsTests(unittest.TestCase):
	def test_default_none_matches_omitted_behavior(self):
		text_cases = (
			("140606", "zh-CN", 4),
			("140606", "en-US", 4),
			("3.14", "zh-CN", 4),
			("3.14", "en-US", 4),
			("0.1.14", "zh-CN", 4),
			("0.1.14", "yue-Hant-HK", 4),
			("192.168.14.1", "zh-CN", 2),
			("2014-03-04", "zh-CN", 4),
			("2014-03-04T08:05:06.14Z", "zh-CN", 4),
			("12.14%", "zh-CN", 4),
			("-3.14℃", "zh-CN", 4),
			("¥12.145", "zh-CN", 4),
			("12点30分1.14秒", "zh-CN", 4),
			("elapsed 01:02:03.14", "zh-CN", 4),
			("3.14-5.16", "zh-CN", 4),
			("100%", "zh-CN", 2),
			("¥12.50", "zh-CN", 2),
		)
		for source, locale, threshold in text_cases:
			with self.subTest(source=source, locale=locale, threshold=threshold):
				omitted = normalize(
					source,
					locale,
					currencies=CURRENCIES,
					spell_from=threshold,
					preserve_integers=True,
					preserve_unicode_numbers=True,
				)
				explicit_none = normalize(
					source,
					locale,
					currencies=CURRENCIES,
					spell_from=threshold,
					preserve_integers=True,
					preserve_unicode_numbers=True,
					spell_digits=None,
				)
				self.assertEqual(omitted, explicit_none)

		for value in (
			Number("140606"),
			Number("3.14"),
			Version(("0", "1", "14")),
			IPv4(("192", "168", "14", "1")),
			Date(2014, 3, 4),
			DateTime(Date(2014, 3, 4), Time(8, 5, "6.14", utc_offset=0)),
			Money("12.145", "CNY"),
			Percent("12.14"),
			Temperature("-3.14", "℃"),
			Time(12, 30, "1.14"),
			Duration(2, "3.14", hours=1),
			Ratio(10**17, 2),
			Pair(Number("3.14"), Number("5.16"), "to"),
		):
			for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
				with self.subTest(value=value, locale=locale):
					self.assertEqual(
						read(value, locale, spell_from=4),
						read(value, locale, spell_from=4, spell_digits=None),
					)

	def test_normalize_host_policy_covers_all_spelled_sources(self):
		cases = (
			("140606", 4, "zh-CN", "[140606]", ["140606"]),
			("140606", 4, "en-US", "[140606]", ["140606"]),
			("-140606", 4, "zh-CN", "负[140606]", ["140606"]),
			("+140606", 4, "zh-CN", "正[140606]", ["140606"]),
			("1,234,567", 4, "zh-CN", "[1234567]", ["1234567"]),
			("16/100", 2, "zh-CN", "[16]/[100]", ["16", "100"]),
			("6/100", 2, "zh-CN", "6/[100]", ["100"]),
			("3.14", 4, "zh-CN", "三 点 [14]", ["14"]),
			("3.14", 4, "en-US", "three point [14]", ["14"]),
			(".14", 4, "zh-CN", "零 点 [14]", ["14"]),
			(".14", 1, "zh-CN", "[0] 点 [14]", ["0", "14"]),
			("0012.14", 6, "zh-CN", "[0012] 点 [14]", ["0012", "14"]),
			("140606.14", 4, "zh-CN", "[140606] 点 [14]", ["140606", "14"]),
			("164.50 KB/s", 2, "zh-CN", "[164] 点 [50] KB/s", ["164", "50"]),
			("164.50 KB/s", 4, "zh-CN", "一百六十四 点 [50] KB/s", ["50"]),
			("0.1.14", 2, "zh-CN", "零 点 一 点 [14]", ["14"]),
			("0.1.14", 4, "zh-CN", "零 点 一 点 十四", []),
			("0.1.14", 4, "en-US", "zero dot one dot fourteen", []),
			("v0.1.14", 4, "zh-CN", "v[0] 点 [1] 点 [14]", ["0", "1", "14"]),
			("v1.14", 4, "zh-CN", "v[1] 点 [14]", ["1", "14"]),
			("package-0.1.14.zip", 4, "zh-CN", "package-0.1.14.zip", []),
			("192.168.14.1", 2, "zh-CN", "[192] 点 [168] 点 [14] 点 一", ["192", "168", "14"]),
			("192.168.14.1", 3, "zh-CN", "[192] 点 [168] 点 十四 点 一", ["192", "168"]),
			("192.168.14.1", 4, "zh-CN", "一百九十二 点 一百六十八 点 十四 点 一", []),
			("014.0.01.1", 4, "zh-CN", "[014] 点 零 点 [01] 点 一", ["014", "01"]),
			(
				"http://192.168.14.1:8080/v1",
				2,
				"zh-CN",
				"http://[192] 点 [168] 点 [14] 点 一:8080/v1",
				["192", "168", "14"],
			),
			("2014-03-04", 4, "zh-CN", "[2014]年三月四日", ["2014"]),
			("2014/03/04", 4, "zh-CN", "[2014]年三月四日", ["2014"]),
			("2014年3月4日", 4, "zh-CN", "[2014]年三月四日", ["2014"]),
			("2014-03-04", 4, "en-US", "March fourth two thousand fourteen", []),
			(
				"2014-03-04T08:05:06.14Z",
				4,
				"zh-CN",
				"[2014]年三月四日 八点零五分六 点 [14]秒协调世界时",
				["2014", "14"],
			),
			(
				"2014-03-04T08:05:06.14Z",
				4,
				"en-US",
				"March fourth two thousand fourteen eight oh five and six point [14] seconds UTC",
				["14"],
			),
			("12.14%", 4, "zh-CN", "百分之十二 点 [14]", ["14"]),
			("0.14‰", 4, "zh-CN", "千分之零 点 [14]", ["14"]),
			("3.14–14.15%", 4, "zh-CN", "三 点 [14]–十四 点 [15]%", ["14", "15"]),
			("3.14%–14.15%", 4, "zh-CN", "百分之三 点 [14]–百分之十四 点 [15]", ["14", "15"]),
			("-3.14℃", 4, "zh-CN", "零下三 点 [14]摄氏度", ["14"]),
			("1.14℉", 4, "zh-CN", "一 点 [14]华氏度", ["14"]),
			("-1.14°", 4, "zh-CN", "负一 点 [14]度", ["14"]),
			("¥12.145", 4, "zh-CN", "十二 点 [145]元", ["145"]),
			("JPY 12.14", 4, "zh-CN", "十二 点 [14]日元", ["14"]),
			("USD 12.145", 4, "en-US", "twelve point [145] US dollars", ["145"]),
			("¥12.145～¥15.50", 4, "zh-CN", "十二 点 [145]元～十五元五角", ["145"]),
			("12点30分1.14秒", 4, "zh-CN", "十二点三十分一 点 [14]秒", ["14"]),
			("elapsed 01:02:03.14", 4, "zh-CN", "elapsed 01:02:03.14", []),
			("elapsed 01:02:03", 2, "zh-CN", "elapsed [01]:[02]:[03]", ["01", "02", "03"]),
			("08:05:06.14 AM", 4, "en-US", "eight oh five and six point [14] seconds a m", ["14"]),
			("3.14-5.16", 4, "zh-CN", "三 点 [14]-五 点 [16]", ["14", "16"]),
			("12345678901234567%", 17, "zh-CN", "百分之[12345678901234567]", ["12345678901234567"]),
			("¥12345678901234567", 17, "zh-CN", "[12345678901234567]元", ["12345678901234567"]),
			("12345678901234567℃", 17, "en-US", "[12345678901234567] degrees Celsius", ["12345678901234567"]),
		)
		for source, threshold, locale, expected, expected_calls in cases:
			with self.subTest(source=source, threshold=threshold, locale=locale):
				calls, callback = _recorder()
				actual = normalize(
					source,
					locale,
					currencies=CURRENCIES,
					spell_from=threshold,
					preserve_integers=True,
					preserve_unicode_numbers=True,
					spell_digits=callback,
				)
				self.assertEqual(actual, expected)
				self.assertEqual(calls, expected_calls)

	def test_cardinals_preserved_integers_and_user_text_do_not_call_callback(self):
		unchanged_or_cardinal = (
			("42", 4, "zh-CN", "42"),
			("0012", 5, "zh-CN", "0012"),
			("140606", 17, "zh-CN", "140606"),
			("100%", 2, "zh-CN", "百分之一百"),
			("1%", 2, "zh-CN", "百分之一"),
			("¥100", 2, "zh-CN", "一百元"),
			("¥12.50", 2, "zh-CN", "十二元五角"),
			("USD 12.05", 2, "en-US", "twelve US dollars five cents"),
			("12点30分", 2, "zh-CN", "十二点三十分"),
			("08:05 AM", 2, "en-US", "eight oh five a m"),
			("3月4日", 2, "zh-CN", "三月四日"),
			("3-14", 4, "zh-CN", "3-14"),
			("3%–14%", 2, "zh-CN", "百分之三–百分之十四"),
			("1000–2000", 9, "zh-CN", "1000–2000"),
			("比例3:2", 2, "zh-CN", "比例3:2"),
			("score 2:1", 2, "en-US", "score 2:1"),
			("-18°", 2, "zh-CN", "负十八度"),
			("25℃", 2, "zh-CN", "二十五摄氏度"),
			("elapsed 01:30", 4, "zh-CN", "elapsed 01:30"),
			("一百四十", 2, "zh-CN", "一百四十"),
			("08:05", 4, "zh-CN", "08:05"),
			("https://example.org/v1.2.3", 2, "zh-CN", "https://example.org/v1.2.3"),
			("id140606", 2, "zh-CN", "id140606"),
			("1000万人", 2, "zh-CN", "1000万人"),
			("Hello 一百四十", 2, "zh-CN", "Hello 一百四十"),
			("", 2, "zh-CN", ""),
		)
		for source, threshold, locale, expected in unchanged_or_cardinal:
			with self.subTest(source=source, threshold=threshold, locale=locale):
				calls, callback = _recorder()
				actual = normalize(
					source,
					locale,
					currencies=CURRENCIES,
					spell_from=threshold,
					preserve_integers=True,
					preserve_unicode_numbers=True,
					spell_digits=callback,
				)
				self.assertEqual(actual, expected)
				self.assertEqual(calls, [])

	def test_unicode_digits_and_non_preserved_integers_pass_ascii_digits(self):
		calls, callback = _recorder()
		self.assertEqual(normalize("１４０６０６", "zh-CN", spell_from=4, spell_digits=callback), "[140606]")
		self.assertEqual(calls, ["140606"])

		calls, callback = _recorder()
		self.assertEqual(
			read(Number("0012"), "zh-CN", spell_from=17, preserve_integers=False, spell_digits=callback),
			"[0012]",
		)
		self.assertEqual(calls, ["0012"])

		calls, callback = _recorder()
		self.assertEqual(
			read(Number("0012"), "zh-CN", spell_from=5, preserve_integers=True, spell_digits=callback),
			"0012",
		)
		self.assertEqual(calls, [])

	def test_cantonese_and_explicit_values_forward_spell_digits(self):
		calls, callback = _recorder()
		self.assertEqual(read(Date(2014, 3, 4), "yue-Hant-HK", spell_digits=callback), "[2014]年三月四日")
		self.assertEqual(
			read(Version(("0", "1", "14")), "yue-Hant-HK", spell_digits=callback), "[0] 點 [1] 點 [14]"
		)
		self.assertEqual(
			read(Number("164.50"), "yue-Hant-HK", spell_from=2, spell_digits=callback), "[164] 點 [50]"
		)
		self.assertEqual(
			read(Temperature("-3.14", "℃"), "yue-Hant-HK", spell_digits=callback),
			"零下三 點 [14]攝氏度",
		)
		self.assertEqual(calls, ["2014", "0", "1", "14", "164", "50", "14"])

		big = "12345678901234567"
		for locale, expected_pair, expected_dur, expected_ratio in (
			("zh-CN", f"[{big}]至[22345678901234567]", f"[{big}]小时一分零 点 [14]秒", f"[{big}]比二"),
			(
				"en-US",
				f"[{big}] to [22345678901234567]",
				f"[{big}] hours one minute zero point [14] seconds",
				f"[{big}] to two",
			),
		):
			with self.subTest(locale=locale):
				calls, callback = _recorder()
				self.assertEqual(
					read(Pair(Number(big), Number("22345678901234567"), "to"), locale, spell_digits=callback),
					expected_pair,
				)
				self.assertEqual(
					read(Duration(1, "0.14", hours=int(big)), locale, spell_digits=callback),
					expected_dur,
				)
				self.assertEqual(read(Ratio(int(big), 2), locale, spell_digits=callback), expected_ratio)
				self.assertEqual(calls, [big, "22345678901234567", big, "14", big])

		calls, callback = _recorder()
		self.assertEqual(
			read(Pair(Time(8, 5, "1.14"), Time(9, 30, "2.15"), "to"), "zh-CN", spell_digits=callback),
			"八点零五分一 点 [14]秒至九点三十分二 点 [15]秒",
		)
		self.assertEqual(calls, ["14", "15"])

	def test_callback_output_is_not_mutated_and_scan_matches_normalize(self):
		def ssml(digits: str) -> str:
			return f'<say-as interpret-as="digits">{digits}</say-as>'

		self.assertEqual(
			normalize("2014-03-04 12345678901234567% 3.14", "zh-CN", spell_digits=ssml),
			'<say-as interpret-as="digits">2014</say-as>年三月四日 '
			'百分之<say-as interpret-as="digits">12345678901234567</say-as> '
			'三 点 <say-as interpret-as="digits">14</say-as>',
		)

		def hyphenated(digits: str) -> str:
			return "-".join(digits)

		self.assertEqual(
			normalize("2014-03-04; 3.14; 192.168.14.1", "zh-CN", spell_from=2, spell_digits=hyphenated),
			"2-0-1-4年三月四日; 三 点 1-4; 1-9-2 点 1-6-8 点 1-4 点 一",
		)
		# Empty return and Latin word separation remain safe.
		self.assertEqual(normalize("v1.2", "zh-CN", spell_digits=lambda _: ""), "v 点 ")
		self.assertEqual(normalize("v1.2", "zh-CN", spell_digits=lambda d: f"d{d}"), "v d1 点 d2")
		self.assertEqual(normalize("v1.2", "zh-CN", spell_digits=lambda d: " ".join(d)), "v1 点 2")

		source = "💬 140606; 3.14; v1.14; 192.168.14.1; 2014-03-04; 100%; ¥12.145"

		def callback(digits: str) -> str:
			return f"[{digits}]"

		pieces: list[str] = []
		cursor = 0
		for span in scan(source, currencies=CURRENCIES, preserve_unicode_numbers=True):
			pieces.append(source[cursor : span.start])
			if span.value is None:
				pieces.append(source[span.start : span.end])
			else:
				left = source[span.start - 1 : span.start] if span.start else ""
				right = source[span.end : span.end + 1]
				pieces.append(
					separate_words(
						read(
							span.value,
							"zh-CN",
							spell_from=4,
							preserve_integers=True,
							spell_digits=callback,
						),
						left,
						right,
					)
				)
			cursor = span.end
		pieces.append(source[cursor:])
		self.assertEqual(
			"".join(pieces),
			normalize(
				source,
				"zh-CN",
				currencies=CURRENCIES,
				spell_from=4,
				preserve_integers=True,
				preserve_unicode_numbers=True,
				spell_digits=callback,
			),
		)


if __name__ == "__main__":
	unittest.main()
