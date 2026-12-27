package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Independent contract tests for the 2026-12-27 conservative recognition policy (D1-D7). */
class ConservativePolicyTest {
	private val currencies = mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP")

	@Test fun connectorsDoNotInferRanges() {
		for (first in listOf("0", "01", "3", "99", "100", "1000"))
		for (last in listOf("0", "01", "3", "1000"))
		for (sep in listOf("-", "–", "—", "~", "～"))
		for (space in listOf("", " ", "\u00a0", "\u3000")) {
			val text = first + space + sep + space + last
			val matches = TextFormats.find(text)
			assertEquals("find() should emit two Number pieces for $text", 2, matches.size)
			assertTrue("both pieces should be plainNumber for $text", matches.all { it.plainNumber })
			assertEquals("first start for $text", 0, matches[0].start)
			assertEquals("first end for $text", first.length, matches[0].end)
			assertEquals("last start for $text", text.length - last.length, matches[1].start)
			assertEquals("last end for $text", text.length, matches[1].end)
			assertEquals("threshold=17 should preserve $text", text, TextFormats.normalize(text, true, 17))
			val zhExpected = TextFormats.normalize(first, true, 2) + space + sep + space + TextFormats.normalize(last, true, 2)
			val enExpected = TextFormats.normalize(first, false, 2) + space + sep + space + TextFormats.normalize(last, false, 2)
			assertEquals("zh $text", zhExpected, TextFormats.normalize(text, true, 2))
			assertEquals("en $text", enExpected, TextFormats.normalize(text, false, 2))
		}
		assertTrue("standalone ordinary integers remain omitted by find()", TextFormats.find("1000").isEmpty())
		assertEquals("表2-8", TextFormats.normalize("表2-8", true, 4))
		assertEquals("GB/T 一 五 八 三 四—二 零 一 一", TextFormats.normalize("GB/T 15834—2011", true, 4))
		assertEquals("九 九-一 零 零 零", TextFormats.normalize("99-1000", true, 2))
		assertEquals("一 零 零-一 零 零 零", TextFormats.normalize("100-1000", true, 2))
	}

	@Test fun unitsAreIndependentOrDowngradedToPlainNumbers() {
		for (sep in listOf("-", "–", "—", "~", "～"))
		for (space in listOf("", " ", "\u00a0", "\u3000")) {
			val connector = space + sep + space
			for ((suffix, zh10, zh20, en10, en20) in listOf(
				listOf("%", "百分之十", "百分之二十", "ten percent", "twenty percent"),
				listOf("‰", "千分之十", "千分之二十", "ten per mille", "twenty per mille"),
				listOf("℃", "十摄氏度", "二十摄氏度", "ten degrees Celsius", "twenty degrees Celsius"),
				listOf("℉", "十华氏度", "二十华氏度", "ten degrees Fahrenheit", "twenty degrees Fahrenheit"),
				listOf("°", "十度", "二十度", "ten degrees", "twenty degrees"),
				listOf("元", "十元", "二十元", "ten yuan", "twenty yuan"),
			)) {
				val both = "10$suffix${connector}20$suffix"
				assertEquals("zh $both", zh10 + connector + zh20, TextFormats.normalize(both, true, 2, currencies))
				assertEquals("en $both", en10 + connector + en20, TextFormats.normalize(both, false, 2, currencies))
				val rightOnly = "10${connector}20$suffix"
				assertEquals("zh $rightOnly", "一 零${connector}二 零$suffix", TextFormats.normalize(rightOnly, true, 2, currencies))
				assertEquals("en $rightOnly", "one zero${connector}two zero$suffix", TextFormats.normalize(rightOnly, false, 2, currencies))
				assertEquals("zh t=4 $rightOnly", rightOnly, TextFormats.normalize(rightOnly, true, 4, currencies))
			}
		}
		assertEquals("十元到二十元", TextFormats.normalize("10元到20元", true, 2, currencies))
		assertEquals("ten yuan至twenty yuan", TextFormats.normalize("10元至20元", false, 2, currencies))
		assertEquals("五十元～八十元/人", TextFormats.normalize("50元～80元/人", true, 2, currencies))
		assertEquals("五 零-八 零元/人", TextFormats.normalize("50-80元/人", true, 2, currencies))
		assertEquals("百分之一百", TextFormats.normalize("100%", true, 2))
		assertEquals("5-一 五%", TextFormats.normalize("5-15%", true, 2))
		assertEquals("一 零-二 零KB/s", TextFormats.normalize("10-20KB/s", true, 2))
		assertEquals("一 零 零 - 二 零 零MB", TextFormats.normalize("100 - 200MB", true, 2))
		assertEquals("Pages one zero-two zero: three zero items", TextFormats.normalize("Pages 10-20: 30 items", false, 2))
		assertEquals("Phase 1 - 二 零 二 六年三月四日", TextFormats.normalize("Phase 1 - 2026-03-04", true, 9))
		assertEquals("一百元～两百元", TextFormats.normalize("１００元～２００元", true, 2, currencies))
		assertEquals("温度零下十摄氏度-二十摄氏度", TextFormats.normalize("温度-10℃-20℃", true, 2, currencies))
		assertEquals("3–一 四%—见下文", TextFormats.normalize("3–14%—见下文", true, 2, currencies))
		assertEquals("3–一 四%——见下文", TextFormats.normalize("3–14%——见下文", true, 2, currencies))
		assertEquals("3–一 四%—\n百分之五十", TextFormats.normalize("3–14%—\n50%", true, 2, currencies))
		assertEquals("一元—二元—\n二 点 五", TextFormats.normalize("¥1—¥2—\n2.5", true, 2, currencies))
		assertEquals("一万元-两万元", TextFormats.normalize("¥1万-¥2萬", true, 2, currencies))
	}

	@Test fun moneyBoundariesDoNotCrossLines() {
		for (newline in listOf("\n", "\r\n", "\u000b", "\u000c", "\u0085", "\u2028", "\u2029")) {
			for ((text, reading) in listOf("¥100" to "一百元", "¥1—¥2" to "一元—二元")) {
				assertEquals(
					"text=$text newline=${newline.map { it.code }}",
					reading + newline + "百分之五十",
					TextFormats.normalize(text + newline + "50%", true, currencies = currencies),
				)
			}
		}
	}

	@Test fun scaleConflictAndMalformedCompoundsStayProtected() {
		for (text in listOf(
			"1～2万元",
			"¥1～2万元",
			"¥5000～1万元",
			"¥10-¥20万",
			"3%–14‰",
			"10%℃",
			"10元-20美元",
			"3-14-20%",
			"10℃-20℉",
			"12-34 + 56",
			"12-34 +56",
			"10%–20% + 30%",
			"10元-20元 + 30元",
			"¥10-¥20 + ¥30",
			"3--14%",
			"10--20",
			"10 --20",
			"10%--20%",
			"10℃--20℃",
			"¥10--¥20",
			"评分-10 - 20",
			"涨幅-3–14%",
			"a²-10-20",
			"10°-18° C",
			"10-18° C",
			"10°-18° /s",
			"10℃－20.5℃",
			"10％－20.5％",
			"3−14%",
			"3%–14％",
			"3-14-",
			"3–14%–",
			"(3-14 -)",
			"3–14% –。",
			"10–12点30分",
			"3–12月31日",
		)) {
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2, currencies))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2, currencies))
		}
		assertEquals("一 零度-18°-20°", TextFormats.normalize("10度-18°-20°", true, 2, currencies))
		assertEquals("10度-18°-20°", TextFormats.normalize("10度-18°-20°", true, 4, currencies))
		assertEquals("十万元-二十万元", TextFormats.normalize("¥10万-¥20万", true, 2, currencies))
		assertEquals("一元～两万元", TextFormats.normalize("1元～2万元", true, 2, currencies))
		assertEquals("五千元～一万元", TextFormats.normalize("5000元～1万元", true, 2, currencies))
	}

	@Test fun labelsDoNotGuessColonOrHourCharacterSemantics() {
		for (label in listOf("", "时长", "比例", "countdown ", "duration: ", "duration:", "ratio ", "score ")) {
			for ((text, zh2) in listOf(
				"08:05" to "零 八:零 五",
				"01:30" to "零 一:三 零",
				"16:9" to "一 六:9",
			)) {
				val input = label + text
				assertEquals("zh2 $input", label + zh2, TextFormats.normalize(input, true, 2))
				assertEquals("zh4 $input", input, TextFormats.normalize(input, true, 4))
			}
		}
		for ((source, expectedRanges) in listOf(
			"08:05" to listOf(0 to 2, 3 to 5),
			"duration:01:30" to listOf(9 to 11, 12 to 14),
			"😀08:05" to listOf(2 to 4, 5 to 7),
		)) {
			val matches = TextFormats.find(source)
			assertEquals(source, expectedRanges.size, matches.size)
			assertTrue(source, matches.all { it.plainNumber })
			assertEquals(source, expectedRanges, matches.map { it.start to it.end })
		}
		assertEquals("时长1時30分", TextFormats.normalize("时长1時30分", true, 4))
		assertEquals("耗时1时30分", TextFormats.normalize("耗时1时30分", true, 4))
		assertEquals("九点零二分三十二秒", TextFormats.normalize("9点2分32秒", true, 2))
		assertEquals("晚上八点零五分", TextFormats.normalize("8.05 PM", true, 2))
	}

	@Test fun datesDoNotGuessDayMonthOrder() {
		for (first in listOf("02", "03", "04", "13", "29"))
		for (last in listOf("02", "03", "04", "13", "29")) {
			val text = "$first/$last/2026"
			val matches = TextFormats.find(text)
			assertEquals("find() should emit three Number pieces for $text", 3, matches.size)
			assertTrue("all year-last pieces should be plainNumber for $text", matches.all { it.plainNumber })
			assertEquals(text, listOf(0 to 2, 3 to 5, 6 to 10), matches.map { it.start to it.end })
			assertEquals(
				TextFormats.normalize(first, true, 2) + "/" + TextFormats.normalize(last, true, 2) + "/二 零 二 六",
				TextFormats.normalize(text, true, 2),
			)
		}
		val emojiDate = "😀03/04/2026"
		val emojiDateMatches = TextFormats.find(emojiDate)
		assertEquals(listOf(2 to 4, 5 to 7, 8 to 12), emojiDateMatches.map { it.start to it.end })
		assertTrue(emojiDateMatches.all { it.plainNumber })
		assertEquals("二 九-零 二-二 零 二 四", TextFormats.normalize("29-02-2024", true, 2))
		for (text in listOf("29–02–2024", "29—02—2024", "29−02−2024")) {
			assertEquals(text, TextFormats.normalize(text, true, 2))
		}
		assertEquals("二 零 二 六年三月四日", TextFormats.normalize("2026-03-04", true, 2))
	}

	@Test fun dottedNumbersHaveNoOctetCliffAndStrictIpv4Endpoints() {
		for (last in listOf("0", "00", "1", "255", "256", "19045", "123456789")) {
			val text = "1.2.3.$last"
			val match = TextFormats.find(text).single()
			assertEquals(0, match.start)
			assertEquals(text.length, match.end)
			assertFalse(match.plainNumber)
			assertEquals(
				"一 点 二 点 三 点 " + TextFormats.normalize(last, true, 17).let {
					if (last == "00") "零 零" else NumberWords(true).cardinal(last)
				},
				TextFormats.normalize(text, true, 17),
			)
		}
		assertEquals("一 点 二 点 三百四十五", TextFormats.normalize("1.2.345", true, 4))
		assertEquals("v一 点 二 点 三 四 五", TextFormats.normalize("v1.2.345", true, 4))
		assertEquals("十 点 零 点 一万九千零四十五 点 四千零四十六", TextFormats.normalize("10.0.19045.4046", true, 17))
		assertEquals("https://一 九 二 点 一 六 八 点 一 点 一/a", TextFormats.normalize("https://192.168.1.1/a", true, 2))
		for (leadingZeroIp in listOf("https://192.168.01.1/a", "192.168.01.1:80", "192.168.01.1/24")) {
			assertEquals(leadingZeroIp, TextFormats.normalize(leadingZeroIp, true, 2))
		}
		assertEquals("1／192.168.1.1", TextFormats.normalize("1／192.168.1.1", true, 2))
	}

	@Test fun protectedBoundariesPhoneNumbersAndUtf16Offsets() {
		for (text in listOf(
			"package-0.1.12.zip",
			"file-192.168.10.1",
			"0.1.12-1",
			"1.2.3-20260101",
			"version 1.2-3",
			"192.168..1.1",
			"1.2.3.4.5/24",
			"user@10.0.0.1",
			"1.2.3/24",
			"file-12-34",
			"AB-12-34",
			"1.2.3-1.2.4-v1.2.5",
			"1.2.3 - 1.2.4 - v1.2.5",
			"v1.2 - 1.3 - v1.4",
			"010-123-456",
			"400-123-4567",
			"138-0013-8000",
			"1-800-555-0199",
			"16/100-200",
			"16/03/04/2026",
			"16/12:30",
		)) {
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2))
		}
		for (chain in listOf("010-123-456", "400-123-4567", "138-0013-8000", "1-800-555-0199", "10–12点30分", "3–12月31日")) {
			val match = TextFormats.find(chain).single()
			assertEquals(chain, 0, match.start)
			assertEquals(chain, chain.length, match.end)
			assertNull(chain, match.value)
		}

		val emojiUnits = "💬耗时增加约 3%–14%，50元～80元。"
		val matches = TextFormats.find(emojiUnits, currencies)
		assertEquals(4, matches.size)
		assertEquals(listOf("3%", "14%", "50元", "80元"), matches.map { emojiUnits.substring(it.start, it.end) })
		assertEquals("💬耗时增加约 百分之三–百分之十四，五十元～八十元。", TextFormats.normalize(emojiUnits, true, 2, currencies))

		val calls = mutableListOf<String>()
		val out = TextFormats.normalize("v1.14 1.2.14 5-15%", true, 4, currencies) { d -> calls.add(d); "[$d]" }
		assertEquals("v[1] 点 [14] 一 点 二 点 十四 5-15%", out)
		assertEquals(listOf("1", "14"), calls)
	}

	@Test fun currencyPrefixesDoNotBypassCompoundProtection() {
		for (number in listOf("100", "100.5"))
		for (prefix in listOf("USD ", "人民币", "-¥", "US\$", "+CNY "))
		for (space in listOf("", " ", "\u00a0", "\u3000"))
		for (connector in listOf("-", "–", "~")) {
			val text = number + space + connector + space + prefix + "200"
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2, currencies))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2, currencies))
		}
		assertEquals("100 - USD 200 million", TextFormats.normalize("100 - USD 200 million", true, 2, currencies))
		assertEquals("100 - USD 200 million", TextFormats.normalize("100 - USD 200 million", false, 2, currencies))
	}

	@Test fun explicitMoneyConnectorsPreserveSpacing() {
		for (left in listOf("10元", "¥10"))
		for (right in listOf("20元", "¥20"))
		for (connector in listOf("至", "到"))
		for (before in listOf("", " ", "\u00a0", "\u3000"))
		for (after in listOf("", " ", "\u00a0", "\u3000")) {
			val text = left + before + connector + after + right
			assertEquals(
				"zh $text",
				"十元" + before + connector + after + "二十元",
				TextFormats.normalize(text, true, 2, currencies),
			)
		}
		for (connector in listOf(" to ", " TO ", "\u00a0to\u00a0")) {
			assertEquals(
				"en $connector",
				"ten US dollars" + connector + "twenty US dollars",
				TextFormats.normalize("\$10" + connector + "\$20", false, 2, currencies),
			)
		}
		for (protectedText in listOf("¥100 到了", "10元 到了", "Pay \$12.50 today")) {
			assertEquals(protectedText, protectedText, TextFormats.normalize(protectedText, true, 2, currencies))
		}
		assertEquals("一 零元到了", TextFormats.normalize("10元到了", true, 2, currencies))
		assertEquals("10元到了", TextFormats.normalize("10元到了", true, 4, currencies))
	}

	@Test fun compoundDatesAndLongChainsStayWhole() {
		for (text in listOf(
			"100-1234-5678-90",
			"010-1234-5678-9012",
			"1-8000-555-0199",
			"10–2026-03-04",
			"10-2026/03/04",
			"10-2026-03-04T08:05",
			"2025-2026年3月4日",
			"1.2.3– 2026-03-04",
		)) {
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2))
		}
		assertEquals("Phase 1 - 二 零 二 六年三月四日", TextFormats.normalize("Phase 1 - 2026-03-04", true, 9))
		assertEquals("10 ~ 二 零 二 六年三月四日", TextFormats.normalize("10 ~ 2026-03-04", true, 9))
		assertEquals("一 零 ~ 二 零 二 六年三月四日", TextFormats.normalize("10 ~ 2026-03-04", true, 2))
	}

	@Test fun compoundColonsDistinguishProseFromNumericTails() {
		for ((text, expected) in listOf(
			"5%-15%：限时" to "百分之五-百分之十五：限时",
			"10元-20元：优惠" to "十元-二十元：优惠",
			"10℃-20℃：适宜" to "十摄氏度-二十摄氏度：适宜",
			"10-20：完成" to "一 零-二 零：完成",
			"Pages 10-20:" to "Pages 一 零-二 零:",
			"08：05" to "零 八：零 五",
		)) {
			assertEquals(text, expected, TextFormats.normalize(text, true, 2, currencies))
		}
		for (prefix in listOf("10-20", "5%-15%", "03/04/2026"))
		for (colon in listOf(":", "："))
		for (tail in listOf("30%", "30元", "30℃", "12点30分", "v1.2.3", "USD200")) {
			val text = prefix + colon + tail
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2, currencies))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2, currencies))
		}
	}

	@Test fun rejectedTailsAndQuantityBoundariesAreSymmetric() {
		for (text in listOf(
			"–10%-20%",
			"—10℃-20℃",
			"℃10℃-20℃",
			"3-14-.",
			"3–14% –.",
			"3-14--",
			"3-14%--",
			"1.2.3／100元",
			"1.2.3＋100",
			"03/04/2026+ .5",
		)) {
			assertEquals("zh $text", text, TextFormats.normalize(text, true, 2, currencies))
			assertEquals("en $text", text, TextFormats.normalize(text, false, 2, currencies))
		}
		for (operator in listOf("+", "/"))
		for (endpoints in listOf("20%-30%", "10°-18°", "10℃-20℃")) {
			val text = "10 $operator $endpoints"
			assertEquals("zh2 $text", "一 零 $operator $endpoints", TextFormats.normalize(text, true, 2, currencies))
			assertEquals("zh4 $text", text, TextFormats.normalize(text, true, 4, currencies))
			assertEquals("en2 $text", "one zero $operator $endpoints", TextFormats.normalize(text, false, 2, currencies))
		}
	}
	@Test fun datesKeepIndependentNeighbors() {
		for (connector in listOf(" - ", " ~ ", "～", " / ")) {
			assertEquals(
				"二 零 二 六年三月四日" + connector + "二 零 二 六年三月五日",
				TextFormats.normalize("2026-03-04" + connector + "2026-03-05", true, 9),
			)
		}
		assertEquals("三月四日~三月五日", TextFormats.normalize("3月4日~3月5日", true, 9))
		for (text in listOf("2026-03-04+ .5", "03/04/2026+ .5")) assertEquals(text, TextFormats.normalize(text, true, 2))
		for (connector in listOf("-", "–", "~", "～")) {
			for (tail in listOf("1234-5678-90", "2026-99-99", "2026-03-04", "123-456-789")) {
				val text = "10" + connector + tail
				assertEquals(text, TextFormats.normalize(text, true, 2))
			}
		}
	}
}
