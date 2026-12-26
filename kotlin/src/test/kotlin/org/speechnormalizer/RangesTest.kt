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
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 百分之三至百分之十四。",
			TextFormats.normalize(sentence, true),
		)
		assertEquals(
			"已知取舍：前阶段参数平滑使部分未开启增强的高语速合成耗时增加约 three percent to fourteen percent。",
			TextFormats.normalize(sentence, false),
		)
		val cases = listOf(
			Triple("3–14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3-14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3%–14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3%-14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3 – 14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3– 14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3 –14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3\u00a0–\u00a014%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3\u3000–\u300014%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3~14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3～14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3—14%", "百分之三至百分之十四", "three percent to fourteen percent"),
			Triple("3.5–14.2%", "百分之三 点 五至百分之十四 点 二", "three point five percent to fourteen point two percent"),
			Triple("3.5-14.2%", "百分之三 点 五至百分之十四 点 二", "three point five percent to fourteen point two percent"),
			Triple(".5–1.5%", "百分之零 点 五至百分之一 点 五", "zero point five percent to one point five percent"),
			Triple("-3–14%", "负百分之三至百分之十四", "minus three percent to fourteen percent"),
			Triple("-10–-2%", "负百分之十至负百分之二", "minus ten percent to minus two percent"),
			Triple("-10–+5%", "负百分之十至正百分之五", "minus ten percent to plus five percent"),
			Triple("3–14‰", "千分之三至千分之十四", "three per mille to fourteen per mille"),
			Triple("3‰–14‰", "千分之三至千分之十四", "three per mille to fourteen per mille"),
			Triple("10％～20.5％", "百分之十至百分之二十 点 五", "ten percent to twenty point five percent"),
			Triple("10.5 %-20.5%", "百分之十 点 五至百分之二十 点 五", "ten point five percent to twenty point five percent"),
			Triple("14–3%", "百分之十四至百分之三", "fourteen percent to three percent"),
			Triple("50%–10%", "百分之五十至百分之十", "fifty percent to ten percent"),
			Triple("10–-2%", "百分之十至负百分之二", "ten percent to minus two percent"),
		)
		for ((source, zh, en) in cases) {
			for (threshold in listOf(2, 4, 9, 17)) {
				assertEquals("input=$source zh threshold=$threshold", zh, TextFormats.normalize(source, true, threshold))
				assertEquals("input=$source en threshold=$threshold", en, TextFormats.normalize(source, false, threshold))
				assertEquals("renderMatches input=$source zh threshold=$threshold", zh, renderMatches(source, true, threshold))
				assertEquals("renderMatches input=$source en threshold=$threshold", en, renderMatches(source, false, threshold))
			}
		}
	}

	@Test fun plainNumberRangesReadQuantitatively() {
		val cases = listOf(
			Triple("3-14", "三至十四", "three to fourteen"),
			Triple("50-80", "五十至八十", "fifty to eighty"),
			Triple("3–14", "三至十四", "three to fourteen"),
			Triple("3– 14", "三至十四", "three to fourteen"),
			Triple("3 –14", "三至十四", "three to fourteen"),
			Triple("0-100", "零至一百", "zero to one hundred"),
			Triple("100-200", "一百至二百", "one hundred to two hundred"),
			Triple("1-1000", "一至一千", "one to one thousand"),
			Triple("10-2000", "十至二千", "ten to two thousand"),
			Triple("1,000-2,000", "一千至二千", "one thousand to two thousand"),
			Triple("1000–2000", "一千至二千", "one thousand to two thousand"),
			Triple("3.5-14.2", "三 点 五至十四 点 二", "three point five to fourteen point two"),
			Triple("3.5–14.2", "三 点 五至十四 点 二", "three point five to fourteen point two"),
			Triple("-5–10", "负五至十", "minus five to ten"),
			Triple("-10–-2", "负十至负二", "minus ten to minus two"),
			Triple("10–3", "十至三", "ten to three"),
			Triple("10-20KB/s", "十至二十KB/s", "ten to twenty KB/s"),
			Triple("3–14年", "三至十四年", "three to fourteen年"),
			Triple("3–14%—见下文", "百分之三至百分之十四—见下文", "three percent to fourteen percent—见下文"),
			Triple("3–14%——见下文", "百分之三至百分之十四——见下文", "three percent to fourteen percent——见下文"),
			Triple("3–14%—\n50%", "百分之三至百分之十四—\n百分之五十", "three percent to fourteen percent—\nfifty percent"),
		)
		for ((source, zh, en) in cases) {
			for (threshold in listOf(2, 4, 9, 17)) {
				assertEquals("input=$source zh threshold=$threshold", zh, TextFormats.normalize(source, true, threshold))
				assertEquals("input=$source en threshold=$threshold", en, TextFormats.normalize(source, false, threshold))
				assertEquals("renderMatches input=$source zh threshold=$threshold", zh, renderMatches(source, true, threshold))
				assertEquals("renderMatches input=$source en threshold=$threshold", en, renderMatches(source, false, threshold))
			}
		}
		assertEquals("Pages ten to twenty: 30 items", TextFormats.normalize("Pages 10-20: 30 items", false, 9))
		assertEquals("Phase 1 - 二 零 二 六年三月四日", TextFormats.normalize("Phase 1 - 2026-03-04", true, 9))
	}

	@Test fun telephoneNumbersAreNotSwallowedByRanges() {
		val phones = listOf(
			"1234-5678",
			"9876-5432",
			"555-1234",
			"876-5432",
			"400-1234567",
			"852-12345678",
			"010-12345678",
			"010-123-456",
			"400-123-4567",
			"138-0013-8000",
			"1-800-555-0199",
			"1950-1960年",
			"1000-2000",
		)
		for (source in phones) {
			// Ordinary integer segments stay omitted in find() so host planners apply digit thresholds in the gaps.
			assertTrue("Expected no blocking range span for $source", TextFormats.find(source).isEmpty())
		}
		assertEquals("一 二 三 四-五 六 七 八", TextFormats.normalize("1234-5678", true, 4))
		assertEquals("555-一 二 三 四", TextFormats.normalize("555-1234", true, 4))
		assertEquals("五 五 五-一 二 三 四", TextFormats.normalize("555-1234", true, 2))
		assertEquals("零 一 零-一 二 三-四 五 六", TextFormats.normalize("010-123-456", true, 2))
		assertEquals("一 九 五 零-一 九 六 零年", TextFormats.normalize("1950-1960年", true, 4))
		assertEquals("一 零 零 零-二 零 零 零", TextFormats.normalize("1000-2000", true, 4))
	}

	@Test fun ambiguitiesWholeChainFallbackAndIncompleteExpressionsStayUnchanged() {
		val unchanged = listOf(
			"50%-10%", "50%-50%", "50%–50%",
			"3 - 14 - 20", "3 - 14%", "3 -14%", "3- 14%", "-3-14%", "3--14%", "3−14%", "10％－20.5％",
			"涨幅-3–14%", "评分-10 - 20", "10 --20",
			"3%–14‰", "3%–14％", "10%-20.5", "10．5～20.5", "１０～20.5", "10．5%–20.5%",
			"3–14–20%", "3.5–14.2–20%", "10–20–30%", "10%–20%–30%", "10–20–30% + 40%",
			"10–20–30", "10 – 20 – 30", "1.2–1.3–1.4",
			"03–14%", "03–14", "03 - 14",
			"3-", "3–", "3—", "3-14-", "3–14–", "3–14—", "3–14 –", "3–14 – ", "3–14%— ", "3-14 -", "3–14%–", "3–14%—", "3-14%-", "–14%", "—14%",
			"v1.2-1.3", "version 1.2-1.3", "version 1.2 - 3", "1.2.3-1.4", "1.2.3 - 1.2.4",
			"50-80元/人", "200-100元", "100 - 20 USD", "200 - 100 USD", "¥531-¥699", "1～2万元",
			"3–14℃", "3-14℃", "10-20 million", "10-20万人", "3-5 PM",
			"3–14:30", "10–12点30分", "3–12月31日", "3–14.txt",
			"100 - 200/", "100 - 200/300", "100 - 200/foo",
			"x = 3-14", "10%–20% + 30%",
		)
		for (source in unchanged) {
			for (chinese in listOf(true, false)) {
				assertEquals("input=$source chinese=$chinese", source, TextFormats.normalize(source, chinese, 2, currencies))
			}
		}
		for (source in listOf("3-14=-11", "1950-1960年", "1000-2000")) {
			for (chinese in listOf(true, false)) {
				assertEquals("input=$source chinese=$chinese", source, TextFormats.normalize(source, chinese, 9, currencies))
			}
		}
		assertEquals("五十元至八十元/人", TextFormats.normalize("50元～80元/人", true, 9, currencies))
		val rejected = TextFormats.find("10–20–30").single()
		assertEquals(0, rejected.start)
		assertEquals("10–20–30".length, rejected.end)
		assertNull(rejected.value)
		val eqRange = TextFormats.find("3-14=-11").first()
		assertEquals(0, eqRange.start)
		assertEquals(4, eqRange.end)
		assertNull(eqRange.value)
		val clockRange = TextFormats.find("10–12点30分")
		assertEquals(2, clockRange.size)
		assertTrue(clockRange.all { it.value == null })
		assertEquals("10–12", "10–12点30分".substring(clockRange[0].start, clockRange[0].end))
		assertEquals("30", "10–12点30分".substring(clockRange[1].start, clockRange[1].end))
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
		assertTrue(TextFormats.find("1000 - 2000").isEmpty())
		assertTrue(TextFormats.find("200-100").isEmpty())
		assertTrue(TextFormats.find("3 - 14").isEmpty())
		val decimalMatches = TextFormats.find("10.5 - 20.5")
		assertEquals(2, decimalMatches.size)
		assertTrue(decimalMatches.all { it.plainNumber })
	}

	@Test fun horizontalSpacesPreserveSubtraction() {
		for (space in listOf("\t", "\u001f", "\u00a0", "\u1680", "\u2009", "\u202f", "\u205f", "\u3000")) {
			assertTrue(TextFormats.find("3${space}-${space}14").isEmpty())
			assertEquals("3${space}-${space}一 四", TextFormats.normalize("3${space}-${space}14", true, 2))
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
		assertEquals(9, match.end)
		assertEquals("二 点 零", match.render(true, 2))
		assertEquals("build 二 点 零-一 零 零", TextFormats.normalize("build 2.0-100", true, 2))
		assertEquals("build two dot zero-one zero zero", TextFormats.normalize("build 2.0-100", false, 2))
		assertEquals("version 一 点 二-一 零 零, 三至十四", TextFormats.normalize("version 1.2-100, 3-14", true, 2))
	}

	@Test fun utf16SourceOffsetsWithNonBmpPrefix() {
		val source = "💬耗时增加约 3–14%，50-80。"
		val matches = TextFormats.find(source)
		assertEquals(2, matches.size)
		assertEquals(8, matches[0].start)
		assertEquals(13, matches[0].end)
		assertEquals("3–14%", source.substring(matches[0].start, matches[0].end))
		assertEquals("百分之三至百分之十四", matches[0].render(true, 2))
		assertEquals("three percent to fourteen percent", matches[0].render(false, 2))
		assertEquals(14, matches[1].start)
		assertEquals(19, matches[1].end)
		assertEquals("50-80", source.substring(matches[1].start, matches[1].end))
		assertEquals("五十至八十", matches[1].render(true, 2))
		assertEquals("fifty to eighty", matches[1].render(false, 2))
		assertEquals("💬耗时增加约 百分之三至百分之十四，五十至八十。", TextFormats.normalize(source, true, 2))
		assertEquals("💬耗时增加约 three percent to fourteen percent，fifty to eighty。", TextFormats.normalize(source, false, 2))
	}
}
