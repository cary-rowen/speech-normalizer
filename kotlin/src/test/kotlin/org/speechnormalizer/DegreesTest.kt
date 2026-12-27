package org.speechnormalizer

import org.junit.Assert.*
import org.junit.Test

class DegreesTest {
	@Test fun labelsAndSpacingDoNotChangeDegreeSigns() {
		for (label in listOf("", "最高", "最低", "角度", "读数", "偏转", "温度:", "temperature: "))
		for (space in listOf("", " ", "\t", "\u00a0", "\u3000"))
		for ((sign, spoken) in listOf("-" to "负", "+" to "正", "" to "")) {
			val text = label + sign + "18" + space + "°"
			assertEquals(text, label + spoken + "十八度", TextFormats.normalize(text, true))
		}
	}

	@Test fun arithmeticWithDegreeOperandsStaysUnchanged() {
		for (op in listOf("+", "-", "*", "/", "×", "÷", "^", "="))
		for (leftSpace in listOf("", " ")) for (rightSpace in listOf("", " ")) {
			val text = "10" + leftSpace + op + rightSpace + "18°"
			for (chinese in listOf(false, true)) assertEquals(text, text, TextFormats.normalize(text, chinese))
		}
		for (chinese in listOf(false, true)) {
			assertEquals(if (chinese) "负一度" else "minus one degree", NumberWords(chinese).quantity("-1", "°"))
		}
	}

	@Test fun compoundUnitsAndAmbiguousSyntaxStayUnchanged() {
		assertEquals("45° 三 零′ 二 零″", TextFormats.normalize("45° 30′ 20″", true, 2))
		for (text in listOf("x-18°", "v1.2°", "A18°", "_18°", "https://example.com/-18°", "a/-18°", "1e-18°",
			"10%-18°", "10℃-18°", "10度-18°",
			"18°C", "18°F", "18°N", "18°/s", "18°\\s", "18°%", "18°℃",
			"45°30′", "45°30′20″", "45° 30′ 20″", "18° C", "18° F", "18° /s",
			"1.2.3°", "1,23°", "18°2", "18°²", "18°°")) {
			for (chinese in listOf(false, true)) assertEquals(text, text, TextFormats.normalize(text, chinese))
		}
		for ((text, zh, en) in listOf(
			Triple("10°-18°", "十度-十八度", "ten degrees-eighteen degrees"),
			Triple("10° - 18°", "十度 - 十八度", "ten degrees - eighteen degrees"),
			Triple("-10° -18°", "负十度 -十八度", "minus ten degrees -eighteen degrees"),
		)) {
			assertEquals(text, zh, TextFormats.normalize(text, true))
			assertEquals(text, en, TextFormats.normalize(text, false))
		}
	}

	@Test fun followingWordsAreNotUnitSymbols() {
		for ((text, expected) in listOf(
			"Fog  High -10° Low -18°" to "Fog  High minus ten degrees Low minus eighteen degrees",
			"It is -18° today" to "It is minus eighteen degrees today",
			"Turn -45° left" to "Turn minus forty five degrees left",
			"18° and sunny" to "eighteen degrees and sunny",
			"室温 -10° CPU 45°" to "室温 minus ten degrees CPU forty five degrees",
			"温度 -10° vs -18°" to "温度 minus ten degrees vs minus eighteen degrees",
		)) for (threshold in listOf(2, 4, 9, 17)) assertEquals(text, expected, TextFormats.normalize(text, false, threshold))
		for (symbol in 'A'..'Z') {
			val text = "18° " + symbol
			assertEquals(text, TextFormats.normalize(text, false))
		}
	}

	@Test fun degreeUnitsShareSemanticBoundaries() {
		for (unit in listOf("°", "℃", "℉")) {
			for ((prefix, zh2, en2) in listOf(
				Triple("10-18", "一 零-一 八", "one zero-one eight"),
				Triple("30-40", "三 零-四 零", "three zero-four zero"),
				Triple("-10–-5", "负一 零–-5", "minus one zero–-5"),
			)) {
				val text = prefix + unit
				assertEquals(text, zh2 + unit, TextFormats.normalize(text, true, 2, mapOf("¥" to "CNY")))
				assertEquals(text, en2 + unit, TextFormats.normalize(text, false, 2, mapOf("¥" to "CNY")))
				for (chinese in listOf(false, true)) for (threshold in listOf(4, 9, 17))
					assertEquals(text, text, TextFormats.normalize(text, chinese, threshold, mapOf("¥" to "CNY")))
			}
			for (prefix in listOf("3-14%", "¥100", "¥100 ", "08:00 AM", "12点30分", "时长 01:02", "a²-18")) {
				val text = prefix + unit
				for (chinese in listOf(false, true)) for (threshold in listOf(2, 4, 9, 17))
					assertEquals(text, text, TextFormats.normalize(text, chinese, threshold, mapOf("¥" to "CNY")))
			}
		}
		for (text in listOf("10-20°C", "18°／s", "18° ／s")) assertEquals(text, TextFormats.normalize(text, true))
	}
}
