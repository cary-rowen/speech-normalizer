package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class RangesTest {
	private val currencies = mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP")

	@Test fun feedbackSentenceAndPercentRanges() {
		val sentence = "已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–14%。"
		assertEquals(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–一 四%。",
			TextFormats.normalize(sentence, true, 2),
		)
		assertEquals(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 3–one four%。",
			TextFormats.normalize(sentence, false, 2),
		)
		for (chinese in listOf(true, false)) for (threshold in listOf(4, 9, 17)) {
			assertEquals(sentence, TextFormats.normalize(sentence, chinese, threshold))
		}
		val bothUnitCases = listOf(
			Triple("3%–14%", "百分之三–百分之十四", "three percent–fourteen percent"),
			Triple("3%-14%", "百分之三-百分之十四", "three percent-fourteen percent"),
			Triple("3‰–14‰", "千分之三–千分之十四", "three per mille–fourteen per mille"),
			Triple("10％～20.5％", "百分之十～百分之二十 点 五", "ten percent～twenty point five percent"),
			Triple("10.5 %-20.5%", "百分之十 点 五-百分之二十 点 五", "ten point five percent-twenty point five percent"),
			Triple("50%–10%", "百分之五十–百分之十", "fifty percent–ten percent"),
		)
		for ((source, zh, en) in bothUnitCases) {
			for (threshold in listOf(2, 4, 9, 17)) {
				assertEquals("input=$source zh threshold=$threshold", zh, TextFormats.normalize(source, true, threshold))
				assertEquals("input=$source en threshold=$threshold", en, TextFormats.normalize(source, false, threshold))
				assertEquals("renderMatches input=$source zh threshold=$threshold", zh, renderMatches(source, true, threshold))
				assertEquals("renderMatches input=$source en threshold=$threshold", en, renderMatches(source, false, threshold))
			}
		}
		val omittedLeftCases = listOf(
			listOf("3–14%", "3–一 四%", "3–one four%", "3–14%", "3–14%"),
			listOf("3-14%", "3-一 四%", "3-one four%", "3-14%", "3-14%"),
			listOf("3 – 14%", "3 – 一 四%", "3 – one four%", "3 – 14%", "3 – 14%"),
			listOf("3– 14%", "3– 一 四%", "3– one four%", "3– 14%", "3– 14%"),
			listOf("3 –14%", "3 –一 四%", "3 –one four%", "3 –14%", "3 –14%"),
			listOf("3\u00a0–\u00a014%", "3\u00a0–\u00a0一 四%", "3\u00a0–\u00a0one four%", "3\u00a0–\u00a014%", "3\u00a0–\u00a014%"),
			listOf("3\u3000–\u300014%", "3\u3000–\u3000一 四%", "3\u3000–\u3000one four%", "3\u3000–\u300014%", "3\u3000–\u300014%"),
			listOf("3~14%", "3~一 四%", "3~one four%", "3~14%", "3~14%"),
			listOf("3～14%", "3～一 四%", "3～one four%", "3～14%", "3～14%"),
			listOf("3—14%", "3—一 四%", "3—one four%", "3—14%", "3—14%"),
			listOf("3.5–14.2%", "三 点 五–一 四 点 二%", "three point five–one four point two%", "三 点 五–十四 点 二%", "three point five–fourteen point two%"),
			listOf("3.5-14.2%", "三 点 五-一 四 点 二%", "three point five-one four point two%", "三 点 五-十四 点 二%", "three point five-fourteen point two%"),
			listOf(".5–1.5%", "零 点 五–一 点 五%", "zero point five–one point five%", "零 点 五–一 点 五%", "zero point five–one point five%"),
			listOf("-3–14%", "-3–一 四%", "-3–one four%", "-3–14%", "-3–14%"),
			listOf("-10–-2%", "负一 零–-2%", "minus one zero–-2%", "-10–-2%", "-10–-2%"),
			listOf("-10–+5%", "负一 零–+5%", "minus one zero–+5%", "-10–+5%", "-10–+5%"),
			listOf("3–14‰", "3–一 四‰", "3–one four‰", "3–14‰", "3–14‰"),
			listOf("14–3%", "一 四–3%", "one four–3%", "14–3%", "14–3%"),
			listOf("10–-2%", "一 零–-2%", "one zero–-2%", "10–-2%", "10–-2%"),
		)
		for ((source, zh2, en2, zh4, en4) in omittedLeftCases) {
			assertEquals("input=$source zh threshold=2", zh2, TextFormats.normalize(source, true, 2))
			assertEquals("input=$source en threshold=2", en2, TextFormats.normalize(source, false, 2))
			for (threshold in listOf(4, 9, 17)) {
				assertEquals("input=$source zh threshold=$threshold", zh4, TextFormats.normalize(source, true, threshold))
				assertEquals("input=$source en threshold=$threshold", en4, TextFormats.normalize(source, false, threshold))
			}
		}
	}

	@Test fun plainNumberRangesReadQuantitatively() {
		val cases = listOf(
			listOf("3-14", "3-一 四", "3-one four", "3-14", "3-14"),
			listOf("50-80", "五 零-八 零", "five zero-eight zero", "50-80", "50-80"),
			listOf("3–14", "3–一 四", "3–one four", "3–14", "3–14"),
			listOf("3– 14", "3– 一 四", "3– one four", "3– 14", "3– 14"),
			listOf("3 –14", "3 –一 四", "3 –one four", "3 –14", "3 –14"),
			listOf("0-100", "0-一 零 零", "0-one zero zero", "0-100", "0-100"),
			listOf("100-200", "一 零 零-二 零 零", "one zero zero-two zero zero", "100-200", "100-200"),
			listOf("1-1000", "1-一 零 零 零", "1-one zero zero zero", "1-1000", "1-1000"),
			listOf("10-2000", "一 零-二 零 零 零", "one zero-two zero zero zero", "10-2000", "10-2000"),
			listOf("1,000-2,000", "一 零 零 零-二 零 零 零", "one zero zero zero-two zero zero zero", "1,000-2,000", "1,000-2,000"),
			listOf("1000–2000", "一 零 零 零–二 零 零 零", "one zero zero zero–two zero zero zero", "1000–2000", "1000–2000"),
			listOf("3.5-14.2", "三 点 五-一 四 点 二", "three point five-one four point two", "三 点 五-十四 点 二", "three point five-fourteen point two"),
			listOf("3.5–14.2", "三 点 五–一 四 点 二", "three point five–one four point two", "三 点 五–十四 点 二", "three point five–fourteen point two"),
			listOf("-5–10", "-5–一 零", "-5–one zero", "-5–10", "-5–10"),
			listOf("-10–-2", "负一 零–-2", "minus one zero–-2", "-10–-2", "-10–-2"),
			listOf("10–3", "一 零–3", "one zero–3", "10–3", "10–3"),
			listOf("10-20KB/s", "一 零-二 零KB/s", "one zero-two zero KB/s", "10-20KB/s", "10-20KB/s"),
			listOf("3–14年", "3–一 四年", "3–one four年", "3–14年", "3–14年"),
			listOf("3–14%—见下文", "3–一 四%—见下文", "3–one four%—见下文", "3–14%—见下文", "3–14%—见下文"),
			listOf("3–14%——见下文", "3–一 四%——见下文", "3–one four%——见下文", "3–14%——见下文", "3–14%——见下文"),
			listOf("3–14%—\n50%", "3–一 四%—\n百分之五十", "3–one four%—\nfifty percent", "3–14%—\n百分之五十", "3–14%—\nfifty percent"),
		)
		for ((source, zh2, en2, zh9, en9) in cases) {
			assertEquals("input=$source zh threshold=2", zh2, TextFormats.normalize(source, true, 2))
			assertEquals("input=$source en threshold=2", en2, TextFormats.normalize(source, false, 2))
			for (threshold in listOf(9, 17)) {
				assertEquals("input=$source zh threshold=$threshold", zh9, TextFormats.normalize(source, true, threshold))
				assertEquals("input=$source en threshold=$threshold", en9, TextFormats.normalize(source, false, threshold))
			}
		}
		assertEquals("Pages 10-20: 30 items", TextFormats.normalize("Pages 10-20: 30 items", false, 9))
		assertEquals("Pages one zero-two zero: three zero items", TextFormats.normalize("Pages 10-20: 30 items", false, 2))
		assertEquals("Phase 1 - 二 零 二 六年三月四日", TextFormats.normalize("Phase 1 - 2026-03-04", true, 9))
	}

	@Test fun telephoneNumbersAreNotSwallowedByRanges() {
		val twoPartHyphens = listOf(
			"1234-5678",
			"9876-5432",
			"555-1234",
			"876-5432",
			"400-1234567",
			"852-12345678",
			"010-12345678",
			"1950-1960年",
			"1000-2000",
		)
		for (source in twoPartHyphens) {
			// Split compound integer pieces are emitted with exact source spans so hosts keep connectors intact.
			val matches = TextFormats.find(source)
			assertEquals("Expected two plainNumber pieces for $source", 2, matches.size)
			assertTrue("Expected plainNumber pieces for $source", matches.all { it.plainNumber })
		}
		assertEquals("一 二 三 四-五 六 七 八", TextFormats.normalize("1234-5678", true, 4))
		assertEquals("555-一 二 三 四", TextFormats.normalize("555-1234", true, 4))
		assertEquals("五 五 五-一 二 三 四", TextFormats.normalize("555-1234", true, 2))
		assertEquals("一 九 五 零-一 九 六 零年", TextFormats.normalize("1950-1960年", true, 4))
		assertEquals("一 零 零 零-二 零 零 零", TextFormats.normalize("1000-2000", true, 4))
		// All unlabeled 3+ hyphen chains stay protected whole rather than guessing phone vs. expression syntax.
		for (source in listOf("010-123-456", "400-123-4567", "138-0013-8000", "1-800-555-0199")) {
			val match = TextFormats.find(source).single()
			assertEquals(source, 0, match.start)
			assertEquals(source, source.length, match.end)
			assertNull(source, match.value)
			for (threshold in listOf(2, 4)) for (chinese in listOf(true, false)) {
				assertEquals("input=$source chinese=$chinese threshold=$threshold", source, TextFormats.normalize(source, chinese, threshold))
			}
		}
	}

	@Test fun ambiguitiesWholeChainFallbackAndIncompleteExpressionsStayUnchanged() {
		val unchanged = listOf(
			"3 - 14 - 20", "3--14%", "3−14%", "10％－20.5％",
			"涨幅-3–14%", "评分-10 - 20", "10 --20",
			"3%–14‰", "3%–14％", "10%-20.5", "10．5～20.5", "１０～20.5", "10．5%–20.5%",
			"3–14–20%", "3.5–14.2–20%", "10–20–30%", "10%–20%–30%", "10–20–30% + 40%",
			"10–20–30", "10 – 20 – 30", "1.2–1.3–1.4",
			"3-", "3–", "3—", "3-14-", "3–14–", "3–14—", "3–14 –", "3–14 – ", "3–14%— ", "3-14 -", "3–14%–", "3–14%—", "3-14%-", "–14%", "—14%",
			"v1.2-1.3", "version 1.2-1.3", "version 1.2 - 3", "1.2.3-1.4", "1.2.3 - 1.2.4",
			"1～2万元",
			"10-20 million", "10-20万人", "3-5 PM",
			"3–14:30", "10–12点30分", "3–12月31日", "3–14.txt",
			"100 - 200/", "100 - 200/300", "100 - 200/foo",
			"10%–20% + 30%",
		)
		for (source in unchanged) {
			for (chinese in listOf(true, false)) {
				assertEquals("input=$source chinese=$chinese", source, TextFormats.normalize(source, chinese, 2, currencies))
			}
		}
		for ((source, zh, en) in listOf(
			Triple("50%-10%", "百分之五十-百分之十", "fifty percent-ten percent"),
			Triple("50%-50%", "百分之五十-百分之五十", "fifty percent-fifty percent"),
			Triple("50%–50%", "百分之五十–百分之五十", "fifty percent–fifty percent"),
			Triple("¥531-¥699", "五百三十一元-六百九十九元", "five hundred thirty one yuan-six hundred ninety nine yuan"),
			Triple("50元～80元/人", "五十元～八十元/人", "fifty yuan～eighty yuan/人"),
		)) {
			assertEquals("input=$source zh", zh, TextFormats.normalize(source, true, 2, currencies))
			assertEquals("input=$source en", en, TextFormats.normalize(source, false, 2, currencies))
		}
		for ((source, zh2, en2) in listOf(
			Triple("3 - 14%", "3 - 一 四%", "3 - one four%"),
			Triple("3 -14%", "3 -一 四%", "3 -one four%"),
			Triple("3- 14%", "3- 一 四%", "3- one four%"),
			Triple("-3-14%", "-3-一 四%", "-3-one four%"),
			Triple("03–14%", "零 三–一 四%", "zero three–one four%"),
			Triple("03–14", "零 三–一 四", "zero three–one four"),
			Triple("03 - 14", "零 三 - 一 四", "zero three - one four"),
			Triple("50-80元/人", "五 零-八 零元/人", "five zero-eight zero元/人"),
			Triple("200-100元", "二 零 零-一 零 零元", "two zero zero-one zero zero元"),
			Triple("100 - 20 USD", "一 零 零 - 二 零 USD", "one zero zero - two zero USD"),
			Triple("200 - 100 USD", "二 零 零 - 一 零 零 USD", "two zero zero - one zero zero USD"),
			Triple("3–14℃", "3–一 四℃", "3–one four℃"),
			Triple("3-14℃", "3-一 四℃", "3-one four℃"),
			Triple("x = 3-14", "x = 3-一 四", "x = 3-one four"),
		)) {
			assertEquals("input=$source zh t=2", zh2, TextFormats.normalize(source, true, 2, currencies))
			assertEquals("input=$source en t=2", en2, TextFormats.normalize(source, false, 2, currencies))
			assertEquals("input=$source zh t=4", source, TextFormats.normalize(source, true, 4, currencies))
			assertEquals("input=$source en t=4", source, TextFormats.normalize(source, false, 4, currencies))
		}
		for (source in listOf("3-14=-11", "1950-1960年", "1000-2000")) {
			for (chinese in listOf(true, false)) {
				assertEquals("input=$source chinese=$chinese", source, TextFormats.normalize(source, chinese, 9, currencies))
			}
		}
		val rejected = TextFormats.find("10–20–30").single()
		assertEquals(0, rejected.start)
		assertEquals("10–20–30".length, rejected.end)
		assertNull(rejected.value)
		val exprMatches = TextFormats.find("3-14=-11")
		assertEquals(listOf(0 to 1, 2 to 4), exprMatches.map { it.start to it.end })
		assertTrue(exprMatches.all { it.plainNumber })
		assertEquals("3-一 四=负一 一", TextFormats.normalize("3-14=-11", true, 2))
		val clockRange = TextFormats.find("10–12点30分").single()
		assertEquals(0, clockRange.start)
		assertEquals("10–12点30分".length, clockRange.end)
		assertNull(clockRange.value)
	}

	@Test fun abstainedNumberRangesFollowPlainNumberPolicy() {
		for ((source, zh2, zh17, en2, en17) in listOf(
			listOf("1000 - 2000", "一 零 零 零 - 二 零 零 零", "1000 - 2000", "one zero zero zero - two zero zero zero", "1000 - 2000"),
			listOf("1000 -2000", "一 零 零 零 -二 零 零 零", "1000 -2000", "one zero zero zero -two zero zero zero", "1000 -2000"),
			listOf("1000- 2000", "一 零 零 零- 二 零 零 零", "1000- 2000", "one zero zero zero- two zero zero zero", "1000- 2000"),
			listOf("200-100", "二 零 零-一 零 零", "200-100", "two zero zero-one zero zero", "200-100"),
			listOf("100-100", "一 零 零-一 零 零", "100-100", "one zero zero-one zero zero", "100-100"),
			listOf("10-3", "一 零-3", "10-3", "one zero-3", "10-3"),
			listOf("10-10", "一 零-一 零", "10-10", "one zero-one zero", "10-10"),
			listOf("10–10", "一 零–一 零", "10–10", "one zero–one zero", "10–10"),
			listOf("3 - 14", "3 - 一 四", "3 - 14", "3 - one four", "3 - 14"),
			listOf("0.00–0", "零 点 零 零–0", "零 点 零 零–0", "zero point zero zero–0", "zero point zero zero–0"),
			listOf("10.5 - 20.5", "一 零 点 五 - 二 零 点 五", "十 点 五 - 二十 点 五", "one zero point five - two zero point five", "ten point five - twenty point five"),
			listOf("-10 - 20", "负一 零 - 二 零", "-10 - 20", "minus one zero - two zero", "-10 - 20"),
			listOf("10 - -20", "一 零 - 负二 零", "10 - -20", "one zero - minus two zero", "10 - -20"),
			listOf("100 - 200MB", "一 零 零 - 二 零 零MB", "100 - 200MB", "one zero zero - two zero zero MB", "100 - 200MB"),
		)) {
			assertEquals(source, zh2, TextFormats.normalize(source, true, 2, currencies))
			assertEquals(source, zh17, TextFormats.normalize(source, true, 17, currencies))
			assertEquals(source, en2, TextFormats.normalize(source, false, 2, currencies))
			assertEquals(source, en17, TextFormats.normalize(source, false, 17, currencies))
		}
		for ((source, expected) in listOf(
			"1000 - 2000" to listOf(0 to 4, 7 to 11),
			"200-100" to listOf(0 to 3, 4 to 7),
			"3 - 14" to listOf(0 to 1, 4 to 6),
		)) {
			val matches = TextFormats.find(source)
			assertEquals(source, expected, matches.map { it.start to it.end })
			assertTrue(source, matches.all { it.plainNumber })
		}
		val decimalMatches = TextFormats.find("10.5 - 20.5")
		assertEquals(2, decimalMatches.size)
		assertTrue(decimalMatches.all { it.plainNumber })
	}

	@Test fun horizontalSpacesPreserveSubtraction() {
		for (space in listOf("\t", "\u001f", "\u00a0", "\u1680", "\u2009", "\u202f", "\u205f", "\u3000")) {
			val intSource = "3${space}-${space}14"
			val intMatches = TextFormats.find(intSource)
			assertEquals(intSource, listOf(0 to 1, intSource.length - 2 to intSource.length), intMatches.map { it.start to it.end })
			assertTrue(intSource, intMatches.all { it.plainNumber })
			assertEquals("3${space}-${space}一 四", TextFormats.normalize(intSource, true, 2))
			for (source in listOf("10.5${space}-${space}20.5", "10.5${space}-20.5")) {
				val matches = TextFormats.find(source)
				assertEquals(source, 2, matches.size)
				assertTrue(source, matches.all { it.plainNumber })
				assertEquals(0, matches[0].start)
				assertEquals(4, matches[0].end)
				assertEquals(source.length - 4, matches[1].start)
				assertEquals(source.length, matches[1].end)
			}
		}
	}

	@Test fun labeledVersionsKeepNumericSuffixPolicy() {
		val match = TextFormats.find("build 2.0-100").single()
		assertEquals(6, match.start)
		assertEquals(13, match.end)
		assertNull(match.render(true, 2))
		assertEquals("build 2.0-100", TextFormats.normalize("build 2.0-100", true, 2))
		assertEquals("build 2.0-100", TextFormats.normalize("build 2.0-100", false, 2))
		assertEquals("version 1.2-100, 3-一 四", TextFormats.normalize("version 1.2-100, 3-14", true, 2))
	}

	@Test fun utf16SourceOffsetsWithNonBmpPrefix() {
		val source = "💬耗时增加约 3–14%，50-80。"
		val plainMatches = TextFormats.find(source)
		assertEquals(listOf(8 to 9, 10 to 12, 14 to 16, 17 to 19), plainMatches.map { it.start to it.end })
		assertEquals(listOf("3", "14", "50", "80"), plainMatches.map { source.substring(it.start, it.end) })
		assertTrue(plainMatches.all { it.plainNumber })
		assertEquals("💬耗时增加约 3–一 四%，五 零-八 零。", TextFormats.normalize(source, true, 2))
		assertEquals("💬耗时增加约 3–one four%，five zero-eight zero。", TextFormats.normalize(source, false, 2))
		val unitsSource = "💬耗时增加约 3%–14%，50元～80元。"
		val matches = TextFormats.find(unitsSource, currencies)
		assertEquals(4, matches.size)
		assertEquals(8, matches[0].start)
		assertEquals(10, matches[0].end)
		assertEquals("3%", unitsSource.substring(matches[0].start, matches[0].end))
		assertEquals("百分之三", matches[0].render(true, 2))
		assertEquals("three percent", matches[0].render(false, 2))
		assertEquals(11, matches[1].start)
		assertEquals(14, matches[1].end)
		assertEquals("14%", unitsSource.substring(matches[1].start, matches[1].end))
		assertEquals("百分之十四", matches[1].render(true, 2))
		assertEquals("fourteen percent", matches[1].render(false, 2))
		assertEquals(15, matches[2].start)
		assertEquals(18, matches[2].end)
		assertEquals("50元", unitsSource.substring(matches[2].start, matches[2].end))
		assertEquals("五十元", matches[2].render(true, 2))
		assertEquals("fifty yuan", matches[2].render(false, 2))
		assertEquals(19, matches[3].start)
		assertEquals(22, matches[3].end)
		assertEquals("80元", unitsSource.substring(matches[3].start, matches[3].end))
		assertEquals("八十元", matches[3].render(true, 2))
		assertEquals("eighty yuan", matches[3].render(false, 2))
		assertEquals("💬耗时增加约 百分之三–百分之十四，五十元～八十元。", TextFormats.normalize(unitsSource, true, 2, currencies))
		assertEquals("💬耗时增加约 three percent–fourteen percent，fifty yuan～eighty yuan。", TextFormats.normalize(unitsSource, false, 2, currencies))
	}
}
