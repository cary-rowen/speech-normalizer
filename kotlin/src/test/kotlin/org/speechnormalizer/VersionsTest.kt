package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class VersionsTest {
	@Test fun operatorRunsAndDetachedUnitsStayInTheQuantityChain() {
		for (operand in listOf("2+-", "2/-", "2//3", "2 %", "2 ％", "2 % +3")) {
			val text = "1%/" + operand + " +3.5"
			assertEquals(text, render(text, false, 2))
		}
		assertEquals("1%/2/file.txt plus three point five", render("1%/2/file.txt +3.5", false))
		assertEquals("1%/2 %\nplus zero point five", render("1%/2 %\n+.5", false))
	}

	@Test fun clocksMustValidateEveryFieldAndTail() {
		for (head in listOf("12点30分", "duration:12:30")) for (tail in listOf(":5", ":５", "+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000")) {
			val text = head + tail
			assertEquals(text, render(text, false, 2))
		}
		for (text in listOf("１２点30分", "12点３０分", "12点30分45.５秒", "12點30分", "时长1時30分")) {
			assertEquals(text, render(text, false, 2))
		}
		assertEquals("twelve thirty, plus zero point five", render("12点30分, +.5", false))
		assertEquals("twelve thirty\nplus zero point five", render("12点30分\n+.5", false))
		for (head in listOf("2026-03-04T12:30+08:00", "12点30分", "duration:12:30")) for (newline in listOf("\n", "\r\n", "\u2028")) for (tail in listOf("+0.5", "50%", "Next sentence")) {
			assertEquals(render(head, false) + newline + render(tail, false), render(head + newline + tail, false))
		}
	}

	@Test fun shortRightOperandsInExplicitVersionRanges() {
		for (head in listOf("version 1.2", "v1.2", "版本1.2", "1.2.3", "version 1.２")) for (separator in listOf("-", " - ", "~", " ～ ")) {
			val text = head + separator + "1.3-1.4"
			assertEquals(text, render(text, false, 2))
		}
		assertEquals("one point two-one point three", render("1.2-1.3", false))
		assertEquals("v one dot two, one point three", render("v1.2, 1.3", false))
	}

	@Test fun slashOperandsAndRepeatedTimezoneSignsStayWhole() {
		for (operand in listOf("-2", "+2", "−２", "2+", "2%+3", "2.5%-3.5")) {
			val text = "1%/" + operand + " +3.5"
			assertEquals(text, render(text, false, 2))
		}
		for (signs in listOf("++", "+ -", "－　−", "- + -")) {
			for (offset in listOf("08:00 +.5", ".5")) {
				val text = "2026-03-04T12:30" + signs + offset
				assertEquals(text, render(text, false, 2))
			}
		}
		assertEquals("1%/2/file.txt plus three point five", render("1%/2/file.txt +3.5", false))
	}

	@Test fun explicitMixedVersionsAndClocksRetainEveryField() {
		for (label in listOf("version ", "release ", "build ", "版本")) {
			for (operand in listOf("1.２", "1．2", "1.𝟚")) {
				val text = label + operand + "-v1.3"
				assertEquals(text, render(text, false, 2))
			}
		}
		for (text in listOf("duration:12:30.５", "12点30分,５", "12:１２点30分", "１２:12点30分",
			"12:12点３０分45秒", "12:𝟙𝟚点30分")) assertEquals(text, render(text, false, 2))
		assertEquals("one point two-v one dot three", render("1.2-v1.3", false))
	}

	@Test fun malformedMoneyTailConsumesCompleteEndpoints() {
		for (prefix in listOf("¥", "USD ", "-¥", "+USD ")) for (operand in listOf("-2", "2万", "2万元", "2 million USD", "2百万", "2m")) for (separator in listOf("—", "至", " 到 ")) {
			val text = "¥1—- " + prefix + operand + separator + " ¥3"
			assertEquals(text, render(text, false))
		}
		assertEquals("一元至二元", render("¥1—¥2", true))
		assertEquals("¥1—- ¥2万\n百分之五十", render("¥1—- ¥2万\n50%", true))
	}

	@Test fun addressLabelsDoNotSuppressClockLabels() {
		for (label in listOf("mac:", "ip:", "Address:", "host_id:", "地址:", "网卡:", "mac-1:", "eth0.1:")) {
			for (address in listOf("aa:11:bb:22:cc:33", "2001:db8:0:0:0:0:0:1", "2001:db8::1")) {
				val text = label + address
				assertEquals(text, render(text, false, 2))
			}
		}
		assertEquals("duration:twelve minutes thirty seconds", render("duration:12:30", false))
	}

	@Test fun invalidTimezonesDoNotExposeDecimalFragments() {
		for (sign in listOf("+", "-", "－", "＋", "−", "–", "—")) {
			for (space in listOf("", " ", "\t", "\u00a0", "\u3000")) {
				for (prefix in listOf("2026-03-04T12:30", "-2026.03.04T12:30")) {
					val text = prefix + space + sign + space + ".5"
					for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese, 2))
				}
			}
		}
	}

	@Test fun punctuationKeepsIndependentPercentagesAndDates() {
		for (separator in listOf(",", ", ", ":", "：", ". ", " ", "\t", "\u3000")) {
			assertEquals("百分之五十" + separator + "百分之二十", render("50%" + separator + "20%", true))
		}
		assertEquals("十摄氏度 二十摄氏度", render("10℃ 20℃", true))
		assertEquals("百分之五十 二十五摄氏度", render("50% 25℃", true))
		assertEquals("百分之五十 十二点三十分", render("50% 12点30分", true))
		assertEquals("百分之五十 零点五", render("50% .5", true))
		for (suffix in listOf(".", ". Next sentence.", "。")) {
			assertEquals("二 零 二 六年三月四日" + suffix, render("2026-03-04" + suffix, true))
		}
		assertEquals("2026-03-04.txt", render("2026-03-04.txt", true))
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
			render(text, true)
		}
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
					for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese, 2))
				}
			}
		}
		assertEquals("app2-zero dot one dot one two.zip", render("app2-0.1.12.zip", false))
		for (text in listOf("𝟙:.5", "𝟙,.5", "1,.5", "2026-03-04T12：30+08.5", "2026-03-04T12:30 +08:00 +09.5",
			"2026-03-04T12:3０ +.5", "2026-03-04T12:30 +0８:00 +.5",
			"10% -20.5", "10% - 20.5", "10% - 2000", "10% - 20% - 30%", "1%+2+3.5", "10% - 20.5 +30%", "1%+2+3000", "10℃ - 20.5 +30℃",
			"1.2.3-1.2.4-v1.2.5", "1.2.3-v1.2.4-1.2.5", "1.2.3~1．2．4", "1.2.3 ~ 1.2.𝟜", "1．2．3-v1.2.4", "1.2.3.4-v1.2.5",
			"¥100 + -20.5", "¥100 / -20.5", "\$100 + -50%", "¥1—- 2.5", "¥1–- 2.5", "¥1~- 2.5", "¥1～- 2.5",
			"1.5GBpſ", "1.5KıB", "1.5GB/ſ", "1.5KİB")) {
			for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese, 2))
		}
		assertEquals("10% - 20.5, 百分之三十", render("10% - 20.5, 30%", true))
		assertEquals("10% - 20.5\n正百分之三十", render("10% - 20.5\n+30%", true))
		assertEquals("Release - v one dot two dot three", render("Release - v1.2.3", false))
		assertEquals("foo-v one dot two dot three", render("foo-v1.2.3", false))
		assertEquals("one point two-v one dot three", render("1.2-v1.3", false))
		assertEquals("app1.2-v one dot three.zip", render("app1.2-v1.3.zip", false))
		assertEquals("one yuan—\nfifty percent", render("¥1—\n50%", false))
		assertEquals("one yuan to two yuan—\ntwo point five", render("¥1—¥2—\n2.5", false))
		assertEquals("duration:twelve minutes thirty seconds, fifty percent", render("duration:12:30, 50%", false))
		assertEquals("one point five KiB/s", render("1.5KiB/s", false))
	}

	@Test(timeout = 5000) fun monetaryWhitespaceDoesNotBacktrackBetweenFields() {
		val space = " ".repeat(16000)
		for (tail in listOf("+ 1", "abc", "50%", "200", "- 200")) {
			val text = "¥100" + space + tail
			assertEquals(text, render(text, true))
		}
		val text = "USD" + space + "100+1"
		assertEquals(text, render(text, false))
		assertEquals("一百美元", render("USD" + space + "100", true))
	}

	@Test fun monetaryPunctuationSeparatesFollowingExpressions() {
		for (chinese in listOf(true, false)) for (threshold in listOf(2, 4, 9)) {
			for (first in listOf("\$100", "100元", "¥100+20", "¥100/20", "¥100-20")) {
				for (separator in listOf(". ", ", ", ".\t", ",\u3000")) {
					for (last in listOf("50%", "2026", "1,000,000", "2026-03-04", "200 USD", ".5", "25℃")) {
						val text = first + separator + last
						assertEquals(text, render(first, chinese, threshold) + separator + render(last, chinese, threshold),
							render(text, chinese, threshold))
					}
				}
			}
		}
	}

	@Test fun dateValidationRejectsUnsupportedCharactersBeforeExtractingFields() {
		for (zero in listOf(0x1D7CE, 0x1D7D8, 0x104A0, 0xFF10, 0x660)) for (digit in 0..9) {
			val value = String(Character.toChars(zero + digit))
			for (text in listOf("2026-03-1$value", "2026-1$value-04", "2026年3月4${value}日",
				"2026-03-04-$value", "2026-03-04.$value", "2026-03-04+$value", "2026/03/04/$value")) {
				for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese, 2))
			}
		}
	}

	@Test(timeout = 5000) fun repeatedPunctuationDoesNotScanEverySuffix() {
		for (fragment in listOf("1,,", "123,,", "1.,", "1..")) {
			val text = fragment.repeat(6666) + "1"
			assertEquals(text, render(text, true))
		}
	}

	@Test fun unicodeMoneyRetainsExplicitSemantics() {
		javaClass.getResourceAsStream("/kotlin-money-widths.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val (text, ascii) = row.split('\t')
				for (chinese in listOf(true, false)) for (threshold in listOf(2, 4, 9)) {
					val spoken = render(ascii, chinese, threshold)
					assertTrue(spoken != ascii)
					assertEquals(text, spoken, render(text, chinese, threshold))
				}
			}
		}
	}

	@Test fun punctuationSeparatesValidReadingsFromUnicodeFallback() {
		javaClass.getResourceAsStream("/kotlin-readings.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				// Plain integer spelling belongs to the consumer.
				if (fields[1] == "1234..５") continue
				for (chinese in listOf(true, false)) assertEquals(fields[1], fields[if (chinese) 2 else 3],
					render(fields[1], chinese, fields[0].toInt()))
			}
		}
	}
	@Test(timeout = 5000) fun pathLikeAndSpacedClockChainsRemainWhole() {
		for (fragment in listOf("a-", "a.", ".-", "1-", "1: 1:")) {
			val text = fragment.repeat(10000) + if (':' in fragment) "a" else "0"
			assertEquals(text, render(text, true, 2))
		}
	}

	@Test fun moneyDoesNotConsumeTheNextLine() {
		for (newline in listOf("\n", "\r\n", "\r", "\u000b", "\u000c", "\u0085", "\u2028", "\u2029")) {
			for ((text, spoken) in listOf(
				"日期：2026-03-04" to "日期：二 零 二 六年三月四日",
				"第二项：¥200" to "第二项：二百元",
				"折扣：50%" to "折扣：百分之五十",
				"万" to "万",
			)) assertEquals("¥100" + newline + spoken, render("¥100" + newline + text, true, 2))
		}
	}

	@Test fun fullwidthPercentUsesTheSameSemantics() {
		for (text in listOf("10.5%", "-10.5%", "+10.5%", "10%-20.5%", "10.5%-20.5%")) {
			for (chinese in listOf(true, false)) assertEquals(render(text, chinese),
				render(text.replace('%', '％'), chinese).replace('％', '%'))
		}
		for (text in listOf("10℃-20.5", "温度10℃-20.5", "10℉-20.5")) assertEquals(text, render(text, true))
	}

	private fun render(text: String, chinese: Boolean, threshold: Int = 17): String = buildString {
		var offset = 0
		for (match in TextFormats.find(text, mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP"))) {
			assertTrue(match.start >= offset && match.end <= text.length)
			append(text, offset, match.start)
			append(match.render(chinese, threshold) ?: text.substring(match.start, match.end))
			offset = match.end
		}
		append(text, offset, text.length)
	}

	@Test fun sharedVersionCorpus() {
		javaClass.getResourceAsStream("/versions.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					val expected = fields[if (chinese) 1 else 2]
					val actual = render(fields[0], chinese)
					// Kotlin uses a hyphen in English compound cardinals; Python uses a space.
					val equivalent = if (chinese) expected else expected.replace("twenty four", "twenty-four")
					assertEquals(fields[0], equivalent.replace(" ", ""), actual.replace(" ", ""))
				}
			}
		}
	}

	@Test fun sharedDecimalThresholds() {
		javaClass.getResourceAsStream("/decimals.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					val expected = fields[if (chinese) 2 else 3].replace(" ", "")
					val actual = render(fields[0], chinese, fields[1].toInt()).replace("-", "").replace(" ", "")
					assertEquals(fields[0] + " threshold=" + fields[1], expected, actual)
				}
			}
		}
		for (text in listOf("file164.50KB/s", "164.50KB/s/path", "164.50KB/s.txt", "164.50kbpsExtra",
			"/tmp/164.50KB/s", "https://example.org/164.50KB/s", "164.50KB@example.org")) {
			assertEquals(text, render(text, false, 2))
		}
	}

	@Test fun datesDecimalsAndLongCandidates() {
		for (text in listOf("2026/12/16", "2026-12-16", "2026年12月16日")) {
			assertEquals("二 零 二 六年十二月十六日", render(text, true))
		}
		for (text in listOf("2026/02/30", "2026-12/16", "3.12.5%", "1,23.45", "1.234,56")) {
			assertEquals(text, render(text, true))
		}
		assertEquals("负零点零五", render("-.05", true))
		assertEquals("零 零点一二", render("00.12", true))
		assertEquals("😀零 点 一 点 一 二", render("😀0.1.12", true))
		val long = "1." + "2".repeat(4096) + ".3"
		assertEquals(4096, render(long, false).split(' ').count { it == "two" })
		assertTrue(TextFormats.find("9".repeat(4096)).isEmpty())
		assertTrue(render("9".repeat(4096) + ".1", false).endsWith("point one"))
	}

	@Test fun ordinaryWordsAndIdentifiersKeepTheirMeaning() {
		for (text in listOf("补0时间", "补0     时间", "2点心", "3时区", "3圆形", "222元件",
			"v8:00", "id12:30", "id12:30:45", "12:30suffix", "08:05Zoom",
			"2026-12-15T08:05Zone", "id2026年12月16日", "2026/12/16suffix")) {
			for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese))
		}
		assertEquals("三点十五分", render("3时15分", true))
	}

	@Test fun invalidClocksStayWhole() {
		javaClass.getResourceAsStream("/invalid-clocks.txt")!!.bufferedReader().useLines { cases ->
			for (case in cases) for ((prefix, suffix) in listOf("" to "", "（" to "）", "时间 " to "。", "clock " to ";")) {
				val text = prefix + case + suffix
				for (chinese in listOf(true, false)) for (threshold in listOf(2, 9)) {
					assertEquals(text, render(text, chinese, threshold))
				}
			}
		}
	}

	@Test fun timeLabelsDoNotConsumeWordPrefixes() {
		for (text in listOf("12时30分配", "12点30分外", "12点30分开始", "12时30分20秒杀",
			"3分钟热度", "60秒杀", "3小时候")) {
			for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese))
		}
	}

	@Test fun ambiguousFormatsFallBack() {
		javaClass.getResourceAsStream("/fallback.tsv")!!.bufferedReader().useLines { cases ->
			for (row in cases) {
				val (threshold, source) = row.split('\t')
				for ((prefix, suffix) in listOf("" to "", "引用（" to "）", "Text: " to ";")) {
					val text = prefix + source + suffix
					for (chinese in listOf(true, false)) assertEquals(text, render(text, chinese, threshold.toInt()))
				}
			}
		}
	}

	@Test fun englishWordsStaySeparate() {
		assertEquals("v two dot zero", render("v2.0", false, 2))
		assertEquals("one point five GB", render("1.5GB", false, 2))
	}

	@Test fun clocksAndCalendarsRequireValidFields() {
		for (hour in 0..26) for (minute in 0..61) for (second in listOf(0, 1, 59, 60, 99)) {
			val text = "%02d点%02d分%02d秒".format(java.util.Locale.ROOT, hour, minute, second)
			val valid = minute < 60 && second < 60 && (hour < 24 || hour == 24 && minute == 0 && second == 0)
			assertEquals(text, valid, TextFormats.find(text).any { it.value != null })
		}
		for (year in listOf(0, 1900, 2000, 2024, 2026, 2100, 9999)) for (month in 0..13) for (day in 0..32) {
			val text = "%04d-%02d-%02d".format(java.util.Locale.ROOT, year, month, day)
			val valid = year != 0 && runCatching { java.time.LocalDate.of(year, month, day) }.isSuccess
			assertEquals(text, valid, TextFormats.find(text).any { it.value != null })
		}
		assertEquals("耗时一小时三十分钟", render("耗时1时30分", true))
	}

	@Test fun extremeQuantitiesDoNotInventMagnitudesOrRecurse() {
		for (unit in listOf("%", "℃")) for (chinese in listOf(true, false)) {
			val digits = "1" + "0".repeat(20000)
			val words = NumberWords(chinese)
			val spoken = render(digits + unit, chinese)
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
			assertEquals(text, render(text, true))
		}
	}

	@Test fun unicodeMoneyBoundariesAndInvalidGroups() {
		val spaces = listOf("", " ", "\t", "\u00a0", "\u202f", "\u3000", "\u2009", "\n", "\r", "\u2028")
		for (label in listOf("¥", "人民币", "$", "USD", "£", "EUR")) for (space in spaces) {
			for (suffix in listOf("万左右", "mil", "lakh", "仟", "角", "美分", "cents", "个亿", "items")) {
				val text = label + "2.5" + space + suffix
				assertEquals(text, render(text, true, 2))
			}
		}
		for (space in spaces.dropLast(3)) assertEquals("二万五千元", render("¥2.5" + space + "万", true))
		for (prefix in listOf("", "¥", "USD ")) for (number in listOf("0,100", "00,100", "000,100", "0,100.50")) {
			val text = prefix + number
			assertEquals(text, render(text, true, 2))
		}
		assertEquals("负百分之十二点五", render("-12.5%", true))
		assertEquals("正千分之五", render("+5‰", true))
	}
}
