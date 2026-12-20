package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class QuantityAndVersionBoundariesTest {
	@Test fun operatorRunsAndDetachedUnitsStayInTheQuantityChain() {
		for (operand in listOf("2+-", "2/-", "2//3", "2 %", "2 ％", "2 % +3")) {
			val text = "1%/" + operand + " +3.5"
			assertEquals(text, renderMatches(text, false, 2))
		}
		assertEquals("1%/2/file.txt plus three point five", renderMatches("1%/2/file.txt +3.5", false))
		assertEquals("1%/2 %\nplus zero point five", renderMatches("1%/2 %\n+.5", false))
	}

	@Test fun shortRightOperandsInExplicitVersionRanges() {
		for (head in listOf("version 1.2", "v1.2", "版本1.2", "1.2.3", "version 1.２")) for (separator in listOf("-", " - ", "~", " ～ ")) {
			val text = head + separator + "1.3-1.4"
			assertEquals(text, renderMatches(text, false, 2))
		}
		assertEquals("one point two-one point three", renderMatches("1.2-1.3", false))
		assertEquals("v one dot two, one point three", renderMatches("v1.2, 1.3", false))
	}

	@Test fun slashOperandsAndRepeatedTimezoneSignsStayWhole() {
		for (operand in listOf("-2", "+2", "−２", "2+", "2%+3", "2.5%-3.5")) {
			val text = "1%/" + operand + " +3.5"
			assertEquals(text, renderMatches(text, false, 2))
		}
		for (signs in listOf("++", "+ -", "－　−", "- + -")) {
			for (offset in listOf("08:00 +.5", ".5")) {
				val text = "2026-03-04T12:30" + signs + offset
				assertEquals(text, renderMatches(text, false, 2))
			}
		}
		assertEquals("1%/2/file.txt plus three point five", renderMatches("1%/2/file.txt +3.5", false))
	}

	@Test fun explicitMixedVersionsAndClocksRetainEveryField() {
		for (label in listOf("version ", "release ", "build ", "版本")) {
			for (operand in listOf("1.２", "1．2", "1.𝟚")) {
				val text = label + operand + "-v1.3"
				assertEquals(text, renderMatches(text, false, 2))
			}
		}
		for (text in listOf("duration:12:30.５", "12点30分,５", "12:１２点30分", "１２:12点30分",
			"12:12点３０分45秒", "12:𝟙𝟚点30分")) assertEquals(text, renderMatches(text, false, 2))
		assertEquals("one point two-v one dot three", renderMatches("1.2-v1.3", false))
	}

	@Test fun punctuationKeepsIndependentPercentagesAndDates() {
		for (separator in listOf(",", ", ", ":", "：", ". ", " ", "\t", "\u3000")) {
			assertEquals("百分之五十" + separator + "百分之二十", renderMatches("50%" + separator + "20%", true))
		}
		assertEquals("十摄氏度 二十摄氏度", renderMatches("10℃ 20℃", true))
		assertEquals("百分之五十 二十五摄氏度", renderMatches("50% 25℃", true))
		assertEquals("百分之五十 十二点三十分", renderMatches("50% 12点30分", true))
		assertEquals("百分之五十 零 点 五", renderMatches("50% .5", true))
		for (suffix in listOf(".", ". Next sentence.", "。")) {
			assertEquals("二 零 二 六年三月四日" + suffix, renderMatches("2026-03-04" + suffix, true))
		}
		assertEquals("2026-03-04.txt", renderMatches("2026-03-04.txt", true))
	}

	@Test fun versionRangesAndEmbeddedUnicodeStaySymmetric() {
		for (op in listOf("-", "+", "－", "＋", "−", "–", "—", "~", "～")) {
			for (space in listOf("", " ")) {
				for (text in listOf(
					"1.2.3$space$op${space}1.2.4",
					"v1.2.3$space$op${space}1.2.4",
					"app-1.2.3$space$op${space}1.2.4",
					"1.2.3$space$op${space}1.2.4$space$op${space}1.2.5",
				)) {
					for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese, 2))
				}
			}
		}
		assertEquals("app2-zero dot one dot one two.zip", renderMatches("app2-0.1.12.zip", false))
		for (text in listOf("𝟙:.5", "𝟙,.5", "1,.5", "2026-03-04T12：30+08.5", "2026-03-04T12:30 +08:00 +09.5",
			"2026-03-04T12:3０ +.5", "2026-03-04T12:30 +0８:00 +.5",
			"10% -20.5", "10% - 20.5", "10% - 2000", "10% - 20% - 30%", "1%+2+3.5", "10% - 20.5 +30%", "1%+2+3000", "10℃ - 20.5 +30℃",
			"1.2.3-1.2.4-v1.2.5", "1.2.3-v1.2.4-1.2.5", "1.2.3~1．2．4", "1.2.3 ~ 1.2.𝟜", "1．2．3-v1.2.4", "1.2.3.4-v1.2.5",
			"¥100 + -20.5", "¥100 / -20.5", "\$100 + -50%", "¥1—- 2.5", "¥1–- 2.5", "¥1~- 2.5", "¥1～- 2.5",
			"1.5GBpſ", "1.5KıB", "1.5GB/ſ", "1.5KİB")) {
			for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese, 2))
		}
		assertEquals("10% - 20.5, 百分之三十", renderMatches("10% - 20.5, 30%", true))
		assertEquals("10% - 20.5\n正百分之三十", renderMatches("10% - 20.5\n+30%", true))
		assertEquals("Release - v one dot two dot three", renderMatches("Release - v1.2.3", false))
		assertEquals("foo-v one dot two dot three", renderMatches("foo-v1.2.3", false))
		assertEquals("one point two-v one dot three", renderMatches("1.2-v1.3", false))
		assertEquals("app1.2-v one dot three.zip", renderMatches("app1.2-v1.3.zip", false))
		assertEquals("one yuan—\nfifty percent", renderMatches("¥1—\n50%", false))
		assertEquals("one yuan to two yuan—\ntwo point five", renderMatches("¥1—¥2—\n2.5", false))
		assertEquals("duration:twelve minutes thirty seconds, fifty percent", renderMatches("duration:12:30, 50%", false))
		assertEquals("one point five KiB/s", renderMatches("1.5KiB/s", false))
	}

	@Test fun fullwidthPercentUsesTheSameSemantics() {
		for (text in listOf("10.5%", "-10.5%", "+10.5%", "10%-20.5%", "10.5%-20.5%")) {
			for (chinese in listOf(true, false)) assertEquals(renderMatches(text, chinese),
				renderMatches(text.replace('%', '％'), chinese).replace('％', '%'))
		}
		for (text in listOf("10℃-20.5", "温度10℃-20.5", "10℉-20.5")) assertEquals(text, renderMatches(text, true))
	}

	@Test fun englishWordsStaySeparate() {
		assertEquals("v two dot zero", renderMatches("v2.0", false, 2))
		assertEquals("one point five GB", renderMatches("1.5GB", false, 2))
	}

	@Test fun extremeQuantitiesDoNotInventMagnitudesOrRecurse() {
		for (unit in listOf("%", "℃")) for (chinese in listOf(true, false)) {
			val digits = "1" + "0".repeat(20000)
			val words = NumberWords(chinese)
			val spoken = renderMatches(digits + unit, chinese)
			assertTrue(spoken.contains(words.spellDigits(digits)))
		}
		for (separator in listOf("-", "～")) {
			val text = ("¥1" + separator).repeat(1000) + "¥1%"
			val match = TextFormats.find(text, mapOf("¥" to "CNY")).single()
			assertEquals(text.length, match.end)
			assertEquals(null, match.value)
		}
		for (fragment in listOf("1:", "1:1.2:", "1:1/1:")) {
			val text = fragment.repeat(5000) + "1:"
			assertEquals(text, renderMatches(text, true))
		}
	}
}
