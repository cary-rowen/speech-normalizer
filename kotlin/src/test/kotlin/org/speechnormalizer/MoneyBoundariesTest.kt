package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Test

class MoneyBoundariesTest {
	@Test fun malformedMoneyTailConsumesCompleteEndpoints() {
		for (prefix in listOf("¥", "USD ", "-¥", "+USD ")) for (operand in listOf("-2", "2万", "2万元", "2 million USD", "2百万", "2m")) {
			val dashText = "¥1—- " + prefix + operand + "— ¥3"
			assertEquals(dashText, renderMatches(dashText, false))
			for (separator in listOf("至", " 到 ")) {
				val text = "¥1—- " + prefix + operand + separator + " ¥3"
				assertEquals("¥1—- " + prefix + operand + separator + " three yuan", renderMatches(text, false))
			}
		}
		assertEquals("一元—二元", renderMatches("¥1—¥2", true))
		assertEquals("¥1—- ¥2万\n百分之五十", renderMatches("¥1—- ¥2万\n50%", true))
	}

	@Test fun monetaryPunctuationSeparatesFollowingExpressions() {
		for (chinese in listOf(true, false)) for (threshold in listOf(2, 4, 9)) {
			for (first in listOf("\$100", "100元", "¥100+20", "¥100/20", "¥100-20")) {
				for (separator in listOf(". ", ", ", ".\t", ",\u3000")) {
					for (last in listOf("50%", "2026", "1,000,000", "2026-03-04", "200 USD", ".5", "25℃")) {
						val text = first + separator + last
						assertEquals(
							text,
							renderMatches(first, chinese, threshold) + separator + renderMatches(last, chinese, threshold),
							renderMatches(text, chinese, threshold),
						)
					}
				}
			}
		}
	}

	@Test fun moneyDoesNotConsumeTheNextLine() {
		for (newline in listOf("\n", "\r\n", "\r", "\u000b", "\u000c", "\u0085", "\u2028", "\u2029")) {
			for ((text, spoken) in listOf(
				"日期：2026-03-04" to "日期：二 零 二 六年三月四日",
				"第二项：¥200" to "第二项：两百元",
				"折扣：50%" to "折扣：百分之五十",
				"万" to "万",
			)) assertEquals("一百元" + newline + spoken, renderMatches("¥100" + newline + text, true, 2))
		}
	}

	@Test fun unicodeMoneyBoundariesAndInvalidGroups() {
		val spaces = listOf("", " ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009", "\n", "\r", "\u2028")
		val newlines = setOf("\n", "\r", "\u2028")
		for ((label, reading) in listOf(
			"¥" to "二元五角",
			"人民币" to "二元五角",
			"$" to "二美元五十美分",
			"USD" to "二美元五十美分",
			"£" to "二英镑五十便士",
			"EUR" to "二欧元五十欧分",
		)) for (space in spaces) {
			for (suffix in listOf("万左右", "mil", "lakh", "仟", "角", "美分", "cents", "个亿", "items")) {
				val text = label + "2.5" + space + suffix
				val expected = if (space in newlines) reading + space + suffix else text
				assertEquals(expected, renderMatches(text, true, 2))
			}
		}
		for (space in spaces.dropLast(3)) assertEquals("两万五千元", renderMatches("¥2.5" + space + "万", true))
		for (prefix in listOf("", "¥", "USD ")) for (number in listOf("0,100", "00,100", "000,100", "0,100.50")) {
			val text = prefix + number
			assertEquals(text, renderMatches(text, true, 2))
		}
		assertEquals("负百分之十二 点 五", renderMatches("-12.5%", true))
		assertEquals("正千分之五", renderMatches("+5‰", true))
	}
}
