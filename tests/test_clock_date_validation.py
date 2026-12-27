from datetime import date
import unittest

from speech_normalizer import Date, Time, normalize, scan


class ClockAndDateValidationTests(unittest.TestCase):
	def test_clock_tails_cannot_expose_partial_values(self):
		for tail in (":5", ":５", "+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000"):
			text = "12点30分" + tail
			self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		for tail in ("+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000"):
			text = "duration:12:30" + tail
			self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual(
			"duration:12:30:５",
			normalize(
				"duration:12:30:５",
				"en-US",
				spell_from=2,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			),
		)
		self.assertEqual(
			"duration:one two:three zero:5",
			normalize("duration:12:30:5", "en-US", spell_from=2, preserve_integers=True),
		)
		self.assertEqual(
			"duration:12:30:5",
			normalize("duration:12:30:5", "en-US", spell_from=4, preserve_integers=True),
		)
		self.assertEqual("twelve thirty, plus zero point five", normalize("12点30分, +.5", "en-US"))
		self.assertEqual("twelve thirty\nplus zero point five", normalize("12点30分\n+.5", "en-US"))
		for head in ("2026-03-04T12:30+08:00", "12点30分", "duration:12:30"):
			for newline in ("\n", "\r\n", "\u2028"):
				for tail in ("+0.5", "50%", "Next sentence"):
					self.assertEqual(
						normalize(head, "en-US") + newline + normalize(tail, "en-US"),
						normalize(head + newline + tail, "en-US"),
					)

	def test_field_labels_preserve_addresses_without_protecting_clock_labels(self):
		for label in ("mac:", "ip:", "Address:", "host_id:", "地址:", "网卡:", "mac-1:", "eth0.1:"):
			for address in ("aa:11:bb:22:cc:33", "2001:db8:0:0:0:0:0:1", "2001:db8::1"):
				text = label + address
				self.assertEqual(text, normalize(text, "en-US", spell_from=2, preserve_integers=True))
		self.assertEqual("duration:twelve:thirty", normalize("duration:12:30", "en-US"))
		self.assertEqual("time:twelve thirty", normalize("time:12点30分", "en-US"))
		self.assertEqual("time:eight oh five a m", normalize("time:08:05 AM", "en-US"))

	def test_invalid_timezones_do_not_expose_decimal_fragments(self):
		for sign in ("+", "-", "－", "＋", "−", "–", "—"):
			for space in ("", " ", "\t", "\u00a0", "\u3000"):
				for prefix in ("2026-03-04T12:30", "-2026.03.04T12:30"):
					text = prefix + space + sign + space + ".5"
					for locale in ("zh-CN", "en-US"):
						self.assertEqual(text, normalize(text, locale, spell_from=2, preserve_integers=True))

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
		for separator in ("-", "/"):
			source = f"29{separator}02{separator}2024"
			self.assertEqual(
				normalize(source, "zh-CN", preserve_integers=True),
				source,
			)
			self.assertEqual(
				normalize(source, "zh-CN", spell_from=2, preserve_integers=True),
				f"二 九{separator}零 二{separator}二 零 二 四",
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


if __name__ == "__main__":
	unittest.main()
