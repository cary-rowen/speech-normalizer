package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class PerformanceTest {
	@Test(timeout = 10000) fun repeatedUnicodePrefixesUseBoundedContext() {
		for (size in listOf(4000, 8000, 16000, 32000)) {
			val source = "😀1.2, ".repeat(size / 7)
			assertTrue(TextFormats.normalize(source, true).startsWith("😀一 点 二, "))
		}
	}

	@Test(timeout = 5000) fun quantityAndMoneyOperatorWhitespaceDoesNotBacktrack() {
		val space = " ".repeat(16000)
		for (text in listOf(
			"10%-" + space + "abc",
			"10% -" + space + "abc",
			"25℃+" + space + "x",
			"50%/" + space + "items",
			"¥100 +" + space + "abc",
			"¥100 + -" + space + "abc",
		)) {
			renderMatches(text, true)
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
}
