"""Cardinal 两 never changes digit spelling, tens, literal text or Cantonese."""

from pathlib import Path
import unittest

from speech_normalizer import Date, DottedNumber, Money, Number, Percent, Version, normalize, read


class CardinalTwoTests(unittest.TestCase):
	def test_cardinal_places(self):
		for row in (
			(Path(__file__).parent / "shared/cardinal-two.tsv").read_text(encoding="utf-8").splitlines()
		):
			raw, expected = row.split("\t")
			with self.subTest(raw=raw):
				self.assertEqual(expected, read(Number(raw), "zh-CN"))
				self.assertEqual("负" + expected, read(Number("-" + raw), "zh-CN"))
				self.assertEqual(
					expected.replace("两", "二").replace("万", "萬").replace("亿", "億"),
					read(Number(raw), "yue"),
				)

	def test_semantic_and_spelling_boundaries(self):
		for threshold in range(2, 18):
			self.assertEqual("百分之两千零二十六", read(Percent("2026"), "zh-CN", spell_from=threshold))
			self.assertEqual("两千零二十六元", read(Money("2026", "CNY"), "zh-CN", spell_from=threshold))
			self.assertEqual(
				"二 零 二 六年十二月二日", read(Date(2026, 12, 2), "zh-CN", spell_from=threshold)
			)
			self.assertEqual(
				"二 零 二 六 点 二 点 二", read(Version(("2026", "2", "2")), "zh-CN", spell_from=threshold)
			)
			self.assertEqual(
				("二 零 二 六" if threshold <= 4 else "两千零二十六") + " 点 二 点 二",
				read(DottedNumber(("2026", "2", "2")), "zh-CN", spell_from=threshold),
			)
		self.assertEqual("两千 点 二 二", read(Number("2000.22"), "zh-CN"))
		self.assertEqual(
			"一 零 零 零 零 零 零 零 零 零 零 零 零 零 零 零 二", read(Number("10000000000000002"), "zh-CN")
		)
		self.assertEqual("二千 第两千 两二", normalize("二千 第两千 两二", "zh-CN"))
		self.assertEqual("2026", normalize("2026", "zh-CN", spell_from=5, preserve_integers=True))
