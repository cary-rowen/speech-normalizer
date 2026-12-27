package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Test

class PerformanceTest {
	@Test(timeout = 5000) fun longAddressCandidatesKeepBoundedWork() {
		for (text in listOf(
			"1..".repeat(16000) + "x",
			"https://example.org/a1234?q=1234 ".repeat(1000),
			"https://" + "a".repeat(32000) + "/192.168.10.1",
			"192.168.10.1:" + "9".repeat(32000),
			"a".repeat(32000) + ":192.168.10.1:8080",
			"1.2.3.9999..5 ".repeat(1000),
		)) {
			assertEquals(text, TextFormats.normalize(text, true, 2))
		}
		val longParens = "http://192.168.10.1/" + "(".repeat(16000) + ")".repeat(16001)
		assertEquals(
			"http://一 九 二 点 一 六 八 点 一 零 点 一/" + "(".repeat(16000) + ")".repeat(16001),
			TextFormats.normalize(longParens, true, 2),
		)
	}

	@Test(timeout = 5000) fun plainChunksPreserveFollowingCandidates() {
		val singleSpanCases = listOf(
			"$12.50" to "十二美元五十美分",
			"1.2.3" to "一 点 二 点 三",
			"12:30.5" to "12:30.5",
			"2026-03-04" to "二 零 二 六年三月四日",
			"https://example.com/v1" to "https://example.com/v1",
		)
		for (size in listOf(254, 255, 256, 257, 511, 512, 4000)) {
			val prefix = "文".repeat(size) + " "
			for ((source, spoken) in singleSpanCases) {
				val text = prefix + source
				assertEquals("size=$size source=$source", prefix + spoken, renderMatches(text, true))
				val match = TextFormats.find(text).last()
				assertEquals(prefix.length, match.start)
				assertEquals(text.length, match.end)
			}
			val colonText = prefix + "12:99"
			assertEquals("size=$size source=12:99", colonText, renderMatches(colonText, true))
			assertEquals("size=$size source=12:99 t=2", prefix + "一 二:九 九", TextFormats.normalize(colonText, true, 2))
		}
	}

	@Test(timeout = 10000) fun repeatedUnicodePrefixesUseBoundedContext() {
		for (size in listOf(4000, 8000, 16000, 32000)) {
			val source = "😀1.2, ".repeat(size / 7)
			assertEquals("😀一 点 二, ".repeat(size / 7), TextFormats.normalize(source, true))
		}
	}

	@Test(timeout = 5000) fun quantityAndMoneyOperatorWhitespaceDoesNotBacktrack() {
		val space = " ".repeat(16000)
		for ((text, expected) in listOf(
			"10%-" + space + "abc" to "百分之十-" + space + "abc",
			"10% -" + space + "abc" to "百分之十 -" + space + "abc",
			"25℃+" + space + "x" to "二十五摄氏度+" + space + "x",
			"50%/" + space + "items" to "百分之五十/" + space + "items",
			"¥100 +" + space + "abc" to "一百元 +" + space + "abc",
			"¥100 + -" + space + "abc" to "一百元 + -" + space + "abc",
		)) {
			assertEquals(expected, renderMatches(text, true))
		}
	}

	@Test(timeout = 5000) fun monetaryWhitespaceDoesNotBacktrackBetweenFields() {
		val space = " ".repeat(16000)
		for (tail in listOf("+ 1", "abc", "50%", "200", "- 200")) {
			val text = "¥100" + space + tail
			assertEquals(text, renderMatches(text, true))
		}
		val text = "USD" + space + "100+1"
		assertEquals(text, renderMatches(text, false))
		assertEquals("一百美元", renderMatches("USD" + space + "100", true))
	}

	@Test(timeout = 5000) fun repeatedPunctuationDoesNotScanEverySuffix() {
		for (fragment in listOf("1,,", "123,,", "1.,", "1..")) {
			val text = fragment.repeat(6666) + "1"
			assertEquals(text, renderMatches(text, true))
		}
	}

	@Test(timeout = 5000) fun pathLikeAndSpacedClockChainsRemainWhole() {
		for (fragment in listOf("a-", "a.", ".-", "1-", "1: 1:")) {
			val text = fragment.repeat(10000) + if (':' in fragment) "a" else "0"
			assertEquals(text, renderMatches(text, true, 2))
		}
	}

	@Test(timeout = 5000) fun repeatedVersionSuffixesStayLinear() {
		for (text in listOf(
			"version 1.2-3 ".repeat(4000),
			"1.2.3" + "+1.2.3".repeat(4000) + "x",
			"1.2.3" + "-v1.2.3".repeat(4000) + "x",
		)) {
			assertEquals(text, TextFormats.normalize(text, true))
		}
	}

	@Test(timeout = 5000) fun longFailedRangeChainsStayLinear() {
		val cases = listOf(
			"1-".repeat(16000) + "a",
			"1 - ".repeat(10000) + "1a",
			"1–".repeat(10000) + "1%",
			"1 – ".repeat(10000) + "1%",
			"1 – ".repeat(10000) + "1a",
			"1%-".repeat(10000) + "1%",
			"1%" + "-2".repeat(10000),
			"18°".repeat(10000),
			"18°" + " ".repeat(32000) + "C",
			"1–" + " ".repeat(32000) + "abc",
			"1" + "0".repeat(10000) + "–" + "2" + "0".repeat(10000) + "–3%",
		)
		for (text in cases) {
			assertEquals(text, TextFormats.normalize(text, true, 2))
		}
		val longPair = "1" + "0".repeat(10000) + "–" + "2" + "0".repeat(10000) + "%"
		val expectedPair = "一" + " 零".repeat(10000) + "–二" + " 零".repeat(10000) + "%"
		assertEquals(expectedPair, TextFormats.normalize(longPair, true, 2))
	}

	@Test(timeout = 5000) fun longSlashChainsAndSpacedSlashStayLinear() {
		val space = " ".repeat(16000)
		for (text in listOf(
			"1/".repeat(16000) + "1",
			"16/1e5 ".repeat(4000),
			"16/100" + space + "AM",
			"16/100" + space + "- 200",
			"16/100 - " + space + "200",
			"16/100" + space + "- " + space + "200",
			"16/100-" + "1".repeat(16000),
			"16/100" + space + "USD",
		)) {
			assertEquals(text, TextFormats.normalize(text, true, 2))
		}
		assertEquals("一 零 零 零 - 二 零 零 零 ".repeat(4000), TextFormats.normalize("1000 - 2000 ".repeat(4000), true, 2))
		assertEquals("一 六/一 零 零" + space + "abc", TextFormats.normalize("16/100" + space + "abc", true, 2))
		assertEquals("6/一 零 零 ".repeat(4000), TextFormats.normalize("6/100 ".repeat(4000), true, 2))
		assertEquals("1 ".repeat(16000) + "/", TextFormats.normalize("1 ".repeat(16000) + "/", true, 2))
	}
}
