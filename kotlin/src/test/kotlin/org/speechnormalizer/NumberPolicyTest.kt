package org.speechnormalizer

import java.util.regex.Pattern
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class NumberPolicyTest {
	@Test fun slashNumbersPreservePunctuationAndFindBoundaries() {
		for ((source, expected) in listOf(
			"容量  5 列  6/100" to "容量  5 列  6/一 零 零",
			"6/100." to "6/一 零 零.",
			"6/100。" to "6/一 零 零。",
			"Progress is 6/100." to "Progress is 6/一 零 零.",
			"Score 16/100. Next" to "Score 一 六/一 零 零. Next",
			"进度 16/100：完成" to "进度 一 六/一 零 零：完成",
			"Progress 16/100: done" to "Progress 一 六/一 零 零: done",
			"😀（16/100）" to "😀（一 六/一 零 零）",
			"16/100项" to "一 六/一 零 零项",
			"16/100.50" to "一 六/一 零 零 点 五 零",
			"16/100, 200" to "一 六/一 零 零, 二 零 零",
			"1,000/2,000" to "一 零 零 零/二 零 零 零",
			"6/100MB" to "6/一 零 零MB",
			"100/200KB/s" to "一 零 零/二 零 零KB/s",
			"16/100-完成" to "一 六/一 零 零-完成",
			"16/100 / 200" to "一 六/一 零 零 / 二 零 零",
			"16/100          200" to "一 六/一 零 零          二 零 零",
			"-16/100" to "负一 六/一 零 零",
			"16 / 100 / 200" to "一 六 / 一 零 零 / 二 零 零",
		)) {
			assertEquals(source, expected, TextFormats.normalize(source, true, 2))
		}
		assertEquals("6/one zero zero MB", TextFormats.normalize("6/100MB", false, 2))
		// Host find() leaves valid ordinary integers in gaps so Android applies spellFrom cleanly.
		assertTrue(TextFormats.find("容量  5 列  6/100").isEmpty())
		assertTrue(TextFormats.find("16 /100").isEmpty())
		val decimalMatches = TextFormats.find("😀16 /100.50")
		assertEquals(1, decimalMatches.size)
		assertEquals(6, decimalMatches[0].start)
		assertEquals(12, decimalMatches[0].end)
		assertTrue(decimalMatches[0].plainNumber)
		assertEquals("一 零 零 点 五 零", decimalMatches[0].render(true, 2))
		val pairDecimals = TextFormats.find("12.50/100.50")
		assertEquals(2, pairDecimals.size)
		assertTrue(pairDecimals.all { it.plainNumber })
		val compoundInt = TextFormats.find("3-14")
		assertEquals(listOf(0 to 1, 2 to 4), compoundInt.map { it.start to it.end })
		assertTrue(compoundInt.all { it.plainNumber })
		assertEquals("3-一 四", TextFormats.normalize("3-14", true, 2))
		for (nonPlain in listOf(
			"100%", "18°", "2026/03/04", "1.2.3", "192.168.10.1",
			"16/100.txt", "16/100/200", "16/100+20%", "10%℃",
		)) {
			val matches = TextFormats.find(nonPlain)
			assertTrue(nonPlain, matches.isNotEmpty() && matches.none { it.plainNumber })
		}
		for (protectedText in listOf("16/100.txt", "16/100/200", "16/100+20%", "10%℃")) {
			val matches = TextFormats.find(protectedText)
			assertTrue(protectedText, matches.isNotEmpty() && matches.all { it.value == null && !it.plainNumber })
		}
		val versionSlash = TextFormats.find("1.2.3/100")
		assertEquals(2, versionSlash.size)
		assertFalse(versionSlash[0].plainNumber)
		assertFalse(versionSlash[1].plainNumber)
		assertEquals(null, versionSlash[0].render(true, 2))
		assertEquals(null, versionSlash[1].render(true, 2))
	}

	@Test fun slashCandidatesKeepProtectedOperandsWhole() {
		// Tight slash suffixes on dotted numbers or versions (e.g. 1.2.3/100) stay protected whole.
		for (source in listOf(
			"/16/100", "path/16/100", "https://example.org/16/100", "16/100.txt", "1e3/100",
			"1,23/100", "1234a/100", "16/100foo", "16/100/", "16/100%", "16/100+20%",
			"16/100+200", "16/100-200", "16/200-100", "16/100-100", "16/1000-2000",
			"16/100-1000", "16/100-200-300", "16/100 - 200",
			"16/100 - " + " ".repeat(35) + "200",
			"16/100" + " ".repeat(35) + "- " + " ".repeat(35) + "200",
			"16/100-" + "1".repeat(40),
			"16/100–200–300–400–500–600–700–800–900%",
			"16/2026-03-04T08:05:00.12345678901234567890+08:00",
			"16/100" + " ".repeat(40) + "USD",
			"16/100          - 200", "16/100          - 200 + 300", "16/100          USD",
			"16/100          AM", "16/100          %", "16/100:200", "16/100..5", "10/20/30",
			"100/200/300", "16/100/200/300", "16/100/foo/200", "03/04/26", "2026/02/29",
			"2026/13/10", "100/50%", "100/200元", "100/25℃", "100/25°",
			"100/2026-03-04", "100/1.2.3", "100/192.168.10.1", "100/200KB/s/foo", "6/100B",
			"100MB/200MB", "16/2000万", "192.168.10.1/100", "１２/１００", "16/１００", "16/100．5",
		)) {
			assertEquals(source, source, TextFormats.normalize(source, true, 2))
			assertEquals(source, source, TextFormats.normalize(source, false, 2))
		}
		assertEquals("零 三/零 四/二 零 二 六", TextFormats.normalize("03/04/2026", true, 2))
		assertEquals("zero three/zero four/two zero two six", TextFormats.normalize("03/04/2026", false, 2))
		assertEquals("03/04/2026", TextFormats.normalize("03/04/2026", true, 9))
	}

	@Test fun slashPreservesVersionsAndDoesNotHijackRhsSemantics() {
		for ((source, zh, en) in listOf(
			Triple("1.2.3/100", "1.2.3/100", "1.2.3/100"),
			Triple("version 1.2/100", "version 1.2/100", "version 1.2/100"),
			Triple("v1.2/100", "v1.2/100", "v1.2/100"),
			Triple("192.168.10.1/24", "一 九 二 点 一 六 八 点 一 零 点 一/24", "one nine two dot one six eight dot one zero dot one/24"),
			Triple("16/100 / 2026-03-04", "一 六/一 零 零 / 二 零 二 六年三月四日", "one six/one zero zero / March fourth two thousand twenty six"),
			Triple("编号 100 / 2026-03-04", "编号 一 零 零 / 二 零 二 六年三月四日", "编号 one zero zero / March fourth two thousand twenty six"),
			Triple("编号 100 / 2026年3月4日", "编号 一 零 零 / 二 零 二 六年三月四日", "编号 one zero zero / March fourth two thousand twenty six"),
			Triple("编号 100 / 3月4日", "编号 一 零 零 / 三月四日", "编号 one zero zero / March fourth"),
			Triple("编号 100 / 12点30分", "编号 一 零 零 / 十二点三十分", "编号 one zero zero / twelve thirty"),
			Triple("编号 100 / 12:30 AM", "编号 一 零 零 / 凌晨零点三十分", "编号 one zero zero / twelve thirty a m"),
			Triple("编号 100 / 8 AM", "编号 一 零 零 / 上午八点整", "编号 one zero zero / eight a m"),
			Triple("编号 100 / 192.168.10.1", "编号 一 零 零 / 一 九 二 点 一 六 八 点 一 零 点 一", "编号 one zero zero / one nine two dot one six eight dot one zero dot one"),
			Triple("编号 100 / 1.2.3", "编号 一 零 零 / 一 点 二 点 三", "编号 one zero zero / one dot two dot three"),
			Triple("编号 100 / 200元", "编号 一 零 零 / 二百元", "编号 one zero zero / two hundred yuan"),
			Triple("编号 100 / 25℃", "编号 一 零 零 / 25℃", "编号 one zero zero / 25℃"),
			Triple("编号 100 / -18°", "编号 一 零 零 / -18°", "编号 one zero zero / -18°"),
			Triple("编号 100 / 50%", "编号 一 零 零 / 50%", "编号 one zero zero / 50%"),
			Triple("编号 100 / 1e5", "编号 一 零 零 / 1e5", "编号 one zero zero / 1e5"),
			Triple("编号 100 / 200a", "编号 一 零 零 / 200a", "编号 one zero zero / 200a"),
			Triple("编号 100 / 200万", "编号 一 零 零 / 200万", "编号 one zero zero / 200万"),
			Triple("错误 16 /100/foo", "错误 一 六 /100/foo", "错误 one six /100/foo"),
			Triple("错误 16 /100.txt", "错误 一 六 /100.txt", "错误 one six /100.txt"),
			Triple("错误 16 /100%", "错误 一 六 /100%", "错误 one six /100%"),
			Triple("错误 16 /2026-03-04", "错误 一 六 /2026-03-04", "错误 one six /2026-03-04"),
			Triple("16 /１００", "一 六 /１００", "one six /１００"),
			Triple("100MB / 200MB", "一 零 零MB / 二 零 零MB", "one zero zero MB / two zero zero MB"),
		)) {
			assertEquals(source, zh, TextFormats.normalize(source, true, 2))
			assertEquals(source, en, TextFormats.normalize(source, false, 2))
		}
		assertEquals("编号 100 / 二 零 二 六年三月四日", TextFormats.normalize("编号 100 / 2026年3月4日", true, 4))
	}

	@Test fun conservativePlainNumberContractsStayProtected() {
		for (source in listOf("评分-100", "章节-100", "100MB/200MB", "涨幅-12.5%")) {
			for (threshold in listOf(2, 4)) {
				assertEquals(source, source, TextFormats.normalize(source, true, threshold))
				assertEquals(source, source, TextFormats.normalize(source, false, threshold))
			}
		}
	}

	@Test fun thresholdBoundariesFromTwoToSeventeen() {
		for (chinese in listOf(true, false)) {
			val words = if (chinese) "零一二三四五六七八九".map { it.toString() }
				else "zero one two three four five six seven eight nine".split(' ')
			val frac = if (chinese) " 点 五 零" else " point five zero"
			for (threshold in 2..17) {
				for (length in listOf(threshold - 1, threshold, threshold + 1)) {
					val digits = "1" + (0 until length - 1).joinToString("") { ((it % 8) + 2).toString() }
					val spelled = digits.map { words[it - '0'] }.joinToString(" ")
					val expectedInt = if (length >= threshold) spelled else digits
					for ((prefix, sep) in listOf("" to "", "6" to "/", "6" to " / ", "6" to " - ")) {
						val source = prefix + sep + digits
						assertEquals("input=$source chinese=$chinese threshold=$threshold",
							prefix + sep + expectedInt, TextFormats.normalize(source, chinese, threshold))
						val found = TextFormats.find(source)
						if (sep == " - ") {
							assertEquals(source, listOf(0 to prefix.length, prefix.length + sep.length to source.length), found.map { it.start to it.end })
							assertTrue(source, found.all { it.plainNumber })
						} else {
							assertTrue(source, found.isEmpty())
						}
					}
					if (length >= 2) {
						val leadingZero = "0" + "1".repeat(length - 1)
						val expectedLz = if (length >= threshold) leadingZero.map { words[it - '0'] }.joinToString(" ") else leadingZero
						for ((prefix, sep) in listOf("" to "", "6" to "/", "6" to " / ")) {
							val source = prefix + sep + leadingZero
							assertEquals("input=$source chinese=$chinese threshold=$threshold",
								prefix + sep + expectedLz, TextFormats.normalize(source, chinese, threshold))
						}
					}
					if (length >= threshold) {
						val dec = "$digits.50"
						for ((prefix, sep) in listOf("" to "", "6" to "/", "6" to " - ")) {
							val source = prefix + sep + dec
							assertEquals("input=$source chinese=$chinese threshold=$threshold",
								prefix + sep + spelled + frac, TextFormats.normalize(source, chinese, threshold))
							val found = TextFormats.find(source)
							if (sep == " - ") {
								assertEquals(source, listOf(0 to prefix.length, prefix.length + sep.length to source.length), found.map { it.start to it.end })
								assertTrue(source, found.all { it.plainNumber })
							} else {
								val match = found.single()
								assertTrue(source, match.plainNumber)
								assertEquals(prefix.length + sep.length, match.start)
								assertEquals(source.length, match.end)
							}
						}
					}
				}
			}
		}
		for ((threshold, digits, zhCard, enCard) in listOf(
			listOf("2", "6", "六", "six"),
			listOf("3", "16", "十六", "sixteen"),
			listOf("4", "105", "一百零五", "one hundred five"),
			listOf("5", "1205", "一千二百零五", "one thousand two hundred five"),
		)) {
			val t = threshold.toInt()
			for ((prefix, sep) in listOf("" to "", "5" to "/", "5" to " - ")) {
				val source = "$prefix$sep$digits.50"
				assertEquals("$prefix$sep$zhCard 点 五 零", TextFormats.normalize(source, true, t))
				assertEquals("$prefix$sep$enCard point five zero", TextFormats.normalize(source, false, t))
			}
		}
	}

	@Test fun percentConflictingUnitsAndWidthBoundaries() {
		for (source in listOf(
			"10%℃", "10%°", "10%℉", "10％℃", "10％°", "10‰℃", "10‰°", "10.5%℃", "-10%°", "10%°C",
			"10%℃20", "10℃%", "10°%", "%10℃", "℃10%", "°10%", "℉10%", "3-14%℃", "3-14%℃20", "3–14%°",
			"１０%", "１０％", "1０%", "10.５%", "10．5%", "－10%", "＋10%", "−10%",
			"3%–14％", "3％–14%", "３–１４%", "３–１４％",
		)) {
			for (threshold in listOf(2, 4)) {
				assertEquals(source, source, TextFormats.normalize(source, true, threshold))
				assertEquals(source, source, TextFormats.normalize(source, false, threshold))
			}
		}
		assertEquals("10%℃ 二 零 零", TextFormats.normalize("10%℃ 200", true, 2))
		assertEquals("10%℃ two zero zero", TextFormats.normalize("10%℃ 200", false, 2))
		assertEquals("3-一 四% 二十五摄氏度", TextFormats.normalize("3-14% 25℃", true, 2))
		assertEquals("百分之三-百分之十四 二十五摄氏度", TextFormats.normalize("3%-14% 25℃", true, 2))
	}

	@Test fun quantityTailHelperMatchesGeneratedGrammar() {
		val oracle = Pattern.compile(TextGrammar.quantityTail)
		val surrogateDigit = "\uD835\uDFCF" // Mathematical Bold Digit One (U+1D7CF)
		val spaces = listOf("", " ", "\t", "\u001f", "\u00a0", "\u3000", " \t\u00a0")
		val units = listOf("", "%", "％", "‰", "°", "℃", "℉")
		val samples = ArrayList<String>()
		for (s1 in spaces) for (u in units) for (s2 in listOf("", " ", "\u00a0")) {
			for (tail in listOf(
				"\\x", "@a", "#1", ".5", "..5", "...5", ".a",
				"/2", "／2", "+2", "-2", "–2", "—2", "~2", "～2",
				"+ - 2", "- + .5", "- . 5", "/ $surrogateDigit", ".$surrogateDigit", "..$surrogateDigit",
				"/a", "+a", "-a", "\n/2", "abc", "",
			)) {
				samples.add("10$s1$u$s2$tail")
			}
		}
		samples.add("10" + " ".repeat(4000) + "- " + " ".repeat(4000) + "200")
		samples.add("1/".repeat(500) + "1")
		for (sample in samples) {
			val matcher = oracle.matcher(sample).useTransparentBounds(true).useAnchoringBounds(false)
			val offsets = if (sample.length > 64) listOf(0, 1, 2, sample.length / 2, sample.length - 1, sample.length)
				else (0..sample.length).filter { it == sample.length || !sample[it].isLowSurrogate() }
			for (offset in offsets) {
				matcher.region(offset, sample.length)
				val expected = if (matcher.lookingAt()) matcher.end() else null
				val actual = TextFormats.quantityTailEnd(sample, offset)
				assertEquals("sample=${sample.take(40)} offset=$offset", expected, actual)
			}
		}
	}

	@Test fun slashOperandsFollowTheSameThreshold() {
		for (chinese in listOf(true, false)) {
			val words = if (chinese) "零一二三四五六七八九".map { it.toString() }
				else "zero one two three four five six seven eight nine".split(' ')
			for (left in listOf("6", "16", "100", "001")) for (right in listOf("6", "16", "100", "001")) {
				for (before in listOf("", " ", "\u00a0", "\u3000")) for (after in listOf("", " ", "\u00a0", "\u3000")) {
					for (threshold in listOf(2, 3, 4, 9)) {
						fun spelled(digits: String) = if (digits.length < threshold) digits
							else digits.map { words[it - '0'] }.joinToString(" ")
						val source = left + before + "/" + after + right
						assertEquals("input=$source chinese=$chinese threshold=$threshold",
							spelled(left) + before + "/" + after + spelled(right),
							TextFormats.normalize(source, chinese, threshold))
					}
				}
			}
		}
	}

	@Test fun percentAmountsKeepTheirExplicitSemantics() {
		val terms = listOf(
			Triple("0", "零", "zero"), Triple("1", "一", "one"), Triple("2", "二", "two"),
			Triple("9", "九", "nine"), Triple("10", "十", "ten"), Triple("11", "十一", "eleven"),
			Triple("20", "二十", "twenty"), Triple("99", "九十九", "ninety nine"),
			Triple("100", "一百", "one hundred"), Triple("101", "一百零一", "one hundred one"),
			Triple("1000", "一千", "one thousand"),
		)
		val decimals = listOf(Triple("", "", ""), Triple(".0", " 点 零", " point zero"),
			Triple(".05", " 点 零 五", " point zero five"), Triple(".50", " 点 五 零", " point five zero"))
		for (term in terms) for (decimal in decimals) for (sign in listOf(
			Triple("", "", ""), Triple("-", "负", "minus "), Triple("+", "正", "plus "),
		)) for (space in listOf("", " ", "\u00a0", "\u3000")) for (unit in listOf("%", "％", "‰")) {
			val source = sign.first + term.first + decimal.first + space + unit
			for (threshold in listOf(2, 3, 4, 9)) {
				assertEquals(source, sign.second + (if (unit == "‰") "千分之" else "百分之") + term.second + decimal.second,
					TextFormats.normalize(source, true, threshold))
				assertEquals(source, sign.third + term.third + decimal.third + (if (unit == "‰") " per mille" else " percent"),
					TextFormats.normalize(source, false, threshold))
			}
		}
	}
}
