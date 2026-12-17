package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Test

class NumberWordsTest {
	@Test fun cardinalGroupsAndZeros() {
		val chinese = NumberWords(true)
		for ((number, spoken) in mapOf(
			"0" to "零", "10" to "十", "101" to "一百零一", "1001" to "一千零一",
			"10010" to "一万零一十", "100010000" to "一亿零一万",
			"100010001" to "一亿零一万零一", "1000000000001" to "一兆零一",
			"-0010" to "负十", "+0010" to "十",
		)) assertEquals(number, spoken, chinese.cardinal(number))
		val english = NumberWords(false)
		assertEquals("one quadrillion one", english.cardinal("1000000000000001"))
		assertEquals("twenty-first", english.ordinal("21"))
		assertEquals("零 零 一 零", chinese.spellDigits("0010"))
		assertEquals("one zero one", english.spellDigits("101"))
	}
}
