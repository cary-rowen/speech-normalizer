import unittest

from speech_normalizer import ALL_RULES, Number, normalize, read, scan


class DataUnitTests(unittest.TestCase):
	def test_attached_data_units_respect_number_threshold(self):
		for unit in (
			"b/s",
			"B/s",
			"kb",
			"KB",
			"kB/s",
			"kb/s",
			"MB/s",
			"Mbps",
			"Kbps",
			"KiB",
			"MiB/s",
			"Mbit/s",
			"bytes",
			"kbits",
			"Gbps",
		):
			for digits in ("22", "222", "0222", "222.60", "2,222"):
				text = digits + unit
				for locale in ("zh-CN", "yue-Hant-HK", "en-US"):
					for threshold in (2, 4):
						with self.subTest(text=text, locale=locale, threshold=threshold):
							self.assertEqual(
								normalize(text, locale, spell_from=threshold),
								read(Number(digits), locale, spell_from=threshold)
								+ (" " if locale == "en-US" else "")
								+ unit,
							)
		self.assertEqual(normalize("222kb/s", "zh-CN", spell_from=2), "二 二 二kb/s")
		self.assertEqual(normalize("222kb/s", "zh-CN", spell_from=4), "二百二十二kb/s")

	def test_unit_suffix_does_not_unprotect_identifiers(self):
		for text in (
			"Room 12b",
			"70B",
			"file222kb",
			"_222kb",
			"v222kb",
			"file.222kb",
			"222kbpsExtra",
			"222kb_",
			"222kb.txt",
			"222kb/s.txt",
			"222kb/sec",
			"222kb/speed",
			"222kbytesize",
			"222kb/s/path",
			r"C:\222kb",
			"/tmp/222kb",
			"https://example.org/222kb/s",
			"222kb@example.org",
			"222kg",
			"222km/h",
			"222MHz",
			"1.2.3kb",
		):
			with self.subTest(text=text):
				self.assertEqual(normalize(text, "en-US", spell_from=2), text)

	def test_units_preserve_offsets_punctuation_and_rule_selection(self):
		for text in ("速率222kb/s。", "222kb/s.", "(222kb/s)", "222kb 斜杠 s", "222kb slash s"):
			with self.subTest(text=text):
				spans = list(scan(text))
				numbers = [span for span in spans if span.value is not None]
				self.assertEqual([span.value for span in numbers], [Number("222")])
				self.assertEqual(text[numbers[0].start : numbers[0].end], "222")
				self.assertEqual(normalize(text, "zh-CN", spell_from=2), text.replace("222", "二 二 二"))
				self.assertEqual(normalize(text, "zh-CN", enabled_rules=ALL_RULES - {"number"}), text)
				self.assertEqual(
					[(s.start, s.end) for s in spans],
					[(s.start, s.end) for s in scan(text, enabled_rules=ALL_RULES - {"number"})],
				)


if __name__ == "__main__":
	unittest.main()
