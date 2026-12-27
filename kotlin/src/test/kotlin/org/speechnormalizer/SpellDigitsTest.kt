package org.speechnormalizer

import java.lang.reflect.Modifier
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class SpellDigitsTest {
	private val currencies = mapOf("$" to "USD", "¥" to "CNY", "￥" to "CNY", "£" to "GBP")

	private fun recorder(formatter: (String) -> String = { "[$it]" }): Pair<MutableList<String>, (String) -> String> {
		val calls = mutableListOf<String>()
		val callback: (String) -> String = { digits ->
			assertTrue("Expected nonempty ASCII digits, got '$digits'", digits.isNotEmpty() && digits.all { it in '0'..'9' })
			calls.add(digits)
			formatter(digits)
		}
		return calls to callback
	}

	@Test fun defaultAndNullMatchOriginalBehavior() {
		val cases = listOf(
			Triple("140606", true, 4),
			Triple("140606", false, 4),
			Triple("3.14", true, 4),
			Triple("3.14", false, 4),
			Triple("0.1.14", true, 4),
			Triple("192.168.14.1", true, 2),
			Triple("2014-03-04", true, 4),
			Triple("2014-03-04T08:05:06.14Z", true, 4),
			Triple("12.14%", true, 4),
			Triple("-3.14℃", true, 4),
			Triple("¥12.145", true, 4),
			Triple("12点30分1.14秒", true, 4),
			Triple("elapsed 01:02:03.14", true, 4),
			Triple("3.14-5.16", true, 4),
			Triple("100%", true, 2),
			Triple("¥12.50", true, 2),
		)
		for ((source, chinese, threshold) in cases) {
			val omitted = TextFormats.normalize(source, chinese, threshold, currencies)
			val explicitNull = TextFormats.normalize(source, chinese, threshold, currencies, null)
			assertEquals("source=$source chinese=$chinese threshold=$threshold", omitted, explicitNull)
		}
		val zhDefault = NumberWords(true)
		val zhNull = NumberWords(true, null)
		assertEquals("三点一四", zhDefault.decimal("3.14"))
		assertEquals("三点一四", zhNull.decimal("3.14"))
		assertEquals("二 零 一 四年三月四日", zhDefault.date(2014, 2, 4))
		assertEquals("二 零 一 四年三月四日", zhNull.date(2014, 2, 4))
		assertEquals("百分之十二点一四", zhDefault.quantity("12.14", "%"))
		assertEquals("百分之十二点一四", zhNull.quantity("12.14", "%"))
	}

	@Test fun normalizeCoversAllSpelledSources() {
		data class Case(val source: String, val threshold: Int, val chinese: Boolean, val expected: String, val calls: List<String>)
		val cases = listOf(
			Case("140606", 4, true, "[140606]", listOf("140606")),
			Case("140606", 4, false, "[140606]", listOf("140606")),
			Case("-140606", 4, true, "负[140606]", listOf("140606")),
			Case("+140606", 4, true, "正[140606]", listOf("140606")),
			Case("1,234,567", 4, true, "[1234567]", listOf("1234567")),
			Case("16/100", 2, true, "[16]/[100]", listOf("16", "100")),
			Case("6/100", 2, true, "6/[100]", listOf("100")),
			Case("3.14", 4, true, "三 点 [14]", listOf("14")),
			Case("3.14", 4, false, "three point [14]", listOf("14")),
			Case(".14", 4, true, "零 点 [14]", listOf("14")),
			Case(".14", 1, true, "[0] 点 [14]", listOf("0", "14")),
			Case("0012.14", 6, true, "[0012] 点 [14]", listOf("0012", "14")),
			Case("140606.14", 4, true, "[140606] 点 [14]", listOf("140606", "14")),
			Case("164.50 KB/s", 2, true, "[164] 点 [50] KB/s", listOf("164", "50")),
			Case("164.50 KB/s", 4, true, "一百六十四 点 [50] KB/s", listOf("50")),
			Case("0.1.14", 2, true, "零 点 一 点 [14]", listOf("14")),
			Case("0.1.14", 4, true, "零 点 一 点 十四", emptyList()),
			Case("0.1.14", 4, false, "zero dot one dot fourteen", emptyList()),
			Case("v0.1.14", 4, true, "v[0] 点 [1] 点 [14]", listOf("0", "1", "14")),
			Case("v1.14", 4, true, "v[1] 点 [14]", listOf("1", "14")),
			Case("package-0.1.14.zip", 4, true, "package-0.1.14.zip", emptyList()),
			Case("192.168.14.1", 2, true, "[192] 点 [168] 点 [14] 点 一", listOf("192", "168", "14")),
			Case("192.168.14.1", 3, true, "[192] 点 [168] 点 十四 点 一", listOf("192", "168")),
			Case("192.168.14.1", 4, true, "一百九十二 点 一百六十八 点 十四 点 一", emptyList()),
			Case("014.0.01.1", 4, true, "[014] 点 零 点 [01] 点 一", listOf("014", "01")),
			Case("http://192.168.14.1:8080/v1", 2, true, "http://[192] 点 [168] 点 [14] 点 一:8080/v1", listOf("192", "168", "14")),
			Case("2014-03-04", 4, true, "[2014]年三月四日", listOf("2014")),
			Case("2014/03/04", 4, true, "[2014]年三月四日", listOf("2014")),
			Case("2014年3月4日", 4, true, "[2014]年三月四日", listOf("2014")),
			Case("2014-03-04", 4, false, "March fourth two thousand fourteen", emptyList()),
			Case("2014-03-04T08:05:06.14Z", 4, true, "[2014]年三月四日 八点零五分六 点 [14]秒协调世界时", listOf("2014", "14")),
			Case("2014-03-04T08:05:06.14Z", 4, false, "March fourth two thousand fourteen eight oh five and six point [14] seconds UTC", listOf("14")),
			Case("12.14%", 4, true, "百分之十二 点 [14]", listOf("14")),
			Case("0.14‰", 4, true, "千分之零 点 [14]", listOf("14")),
			Case("3.14–14.15%", 4, true, "三 点 [14]–十四 点 [15]%", listOf("14", "15")),
			Case("3.14%–14.15%", 4, true, "百分之三 点 [14]–百分之十四 点 [15]", listOf("14", "15")),
			Case("-3.14℃", 4, true, "零下三 点 [14]摄氏度", listOf("14")),
			Case("1.14℉", 4, true, "一 点 [14]华氏度", listOf("14")),
			Case("-1.14°", 4, true, "负一 点 [14]度", listOf("14")),
			Case("¥12.145", 4, true, "十二 点 [145]元", listOf("145")),
			Case("JPY 12.14", 4, true, "十二 点 [14]日元", listOf("14")),
			Case("USD 12.145", 4, false, "twelve point [145] US dollars", listOf("145")),
			Case("¥12.145～¥15.50", 4, true, "十二 点 [145]元～十五元五角", listOf("145")),
			Case("12点30分1.14秒", 4, true, "十二点三十分一 点 [14]秒", listOf("14")),
			Case("elapsed 01:02:03.14", 4, true, "elapsed 01:02:03.14", emptyList()),
			Case("elapsed 01:02:03", 2, true, "elapsed [01]:[02]:[03]", listOf("01", "02", "03")),
			Case("08:05:06.14 AM", 4, false, "eight oh five and six point [14] seconds a m", listOf("14")),
			Case("3.14-5.16", 4, true, "三 点 [14]-五 点 [16]", listOf("14", "16")),
			Case("12345678901234567%", 17, true, "百分之[12345678901234567]", listOf("12345678901234567")),
			Case("¥12345678901234567", 17, true, "[12345678901234567]元", listOf("12345678901234567")),
			Case("12345678901234567℃", 17, false, "[12345678901234567] degrees Celsius", listOf("12345678901234567")),
		)
		for (case in cases) {
			val (calls, callback) = recorder()
			val actual = TextFormats.normalize(case.source, case.chinese, case.threshold, currencies, callback)
			assertEquals("source=${case.source} chinese=${case.chinese} threshold=${case.threshold}", case.expected, actual)
			assertEquals("calls for ${case.source}", case.calls, calls)
		}
	}

	@Test fun cardinalsPreservedIntegersAndUserTextDoNotCallCallback() {
		data class Case(val source: String, val threshold: Int, val chinese: Boolean, val expected: String)
		val cases = listOf(
			Case("42", 4, true, "42"),
			Case("0012", 5, true, "0012"),
			Case("140606", 17, true, "140606"),
			Case("100%", 2, true, "百分之一百"),
			Case("1%", 2, true, "百分之一"),
			Case("¥100", 2, true, "一百元"),
			Case("¥12.50", 2, true, "十二元五角"),
			Case("USD 12.05", 2, false, "twelve US dollars five cents"),
			Case("12点30分", 2, true, "十二点三十分"),
			Case("08:05 AM", 2, false, "eight oh five a m"),
			Case("3月4日", 2, true, "三月四日"),
			Case("3-14", 4, true, "3-14"),
			Case("3%–14%", 2, true, "百分之三–百分之十四"),
			Case("1000–2000", 9, true, "1000–2000"),
			Case("比例3:2", 2, true, "比例3:2"),
			Case("score 2:1", 2, false, "score 2:1"),
			Case("-18°", 2, true, "负十八度"),
			Case("25℃", 2, true, "二十五摄氏度"),
			Case("elapsed 01:30", 4, true, "elapsed 01:30"),
			Case("一百四十", 2, true, "一百四十"),
			Case("08:05", 4, true, "08:05"),
			Case("https://example.org/v1.2.3", 2, true, "https://example.org/v1.2.3"),
			Case("id140606", 2, true, "id140606"),
			Case("1000万人", 2, true, "1000万人"),
			Case("Hello 一百四十", 2, true, "Hello 一百四十"),
			Case("", 2, true, ""),
		)
		for (case in cases) {
			val (calls, callback) = recorder()
			val actual = TextFormats.normalize(case.source, case.chinese, case.threshold, currencies, callback)
			assertEquals("source=${case.source}", case.expected, actual)
			assertEquals("calls for ${case.source}", emptyList<String>(), calls)
		}
	}

	@Test fun numberWordsDirectApiRespectsCallbackAndValidation() {
		val (zhCalls, zhCallback) = recorder()
		val zh = NumberWords(true, zhCallback)
		assertEquals("[140606]", zh.spellDigits("140606"))
		assertEquals("十四万零六百零六", zh.cardinal("140606"))
		assertEquals("[12345678901234567]", zh.cardinal("12345678901234567"))
		assertEquals("第二十一", zh.ordinal("21"))
		assertEquals("[0] 点 [1] 点 [14]", zh.version(listOf("0", "1", "14")))
		assertEquals("三点[14]", zh.decimal("3.14"))
		assertEquals("[140606]点[14]", zh.decimal("140606.14", spellWhole = true))
		assertEquals("负[140606]点[14]", zh.decimal("-140606.14", spellWhole = true))
		assertEquals("百分之十二点[14]", zh.quantity("12.14", "%"))
		assertEquals("零下三点[14]摄氏度", zh.quantity("-3.14", "℃"))
		assertEquals("百分之一百", zh.quantity("100", "%"))
		assertEquals("[2014]年三月四日", zh.date(2014, 2, 4))
		assertEquals("十二点三十分十四秒", zh.time(12, 30, 14))
		assertEquals("一小时二分钟三秒", zh.duration(1, 2, 3))
		assertEquals(
			listOf("140606", "12345678901234567", "0", "1", "14", "14", "140606", "14", "140606", "14", "14", "14", "2014"),
			zhCalls,
		)

		val (invalidCalls, invalidCallback) = recorder()
		val strict = NumberWords(true, invalidCallback)
		for (bad in listOf("", "12a", "-12", "１２")) {
			assertThrows(IllegalArgumentException::class.java) { strict.spellDigits(bad) }
		}
		assertEquals(emptyList<String>(), invalidCalls)

		val (enCalls, enCallback) = recorder()
		val en = NumberWords(false, enCallback)
		assertEquals("March fourth two thousand fourteen", en.date(2014, 2, 4))
		assertEquals("three point [14]", en.decimal("3.14"))
		assertEquals("minus [12345678901234567]", en.cardinal("-12345678901234567"))
		assertEquals(listOf("14", "12345678901234567"), enCalls)
	}

	@Test fun callbackOutputIsNotMutatedAndMatchRenderWorks() {
		val ssml: (String) -> String = { "<say-as interpret-as=\"digits\">$it</say-as>" }
		assertEquals(
			"<say-as interpret-as=\"digits\">2014</say-as>年三月四日 " +
				"百分之<say-as interpret-as=\"digits\">12345678901234567</say-as> " +
				"三 点 <say-as interpret-as=\"digits\">14</say-as>",
			TextFormats.normalize("2014-03-04 12345678901234567% 3.14", true, spellDigits = ssml),
		)
		val hyphenated: (String) -> String = { it.toList().joinToString("-") }
		assertEquals(
			"2-0-1-4年三月四日; 三 点 1-4; 1-9-2 点 1-6-8 点 1-4 点 一",
			TextFormats.normalize("2014-03-04; 3.14; 192.168.14.1", true, 2, spellDigits = hyphenated),
		)
		assertEquals("v 点 ", TextFormats.normalize("v1.2", true) { "" })
		assertEquals("v d1 点 d2", TextFormats.normalize("v1.2", true) { "d$it" })
		assertEquals("v1 点 2", TextFormats.normalize("v1.2", true) { it.toList().joinToString(" ") })

		val source = "https://example.org/v1.2.3 3.14 2014-03-04 192.168.14.1"
		val (calls, callback) = recorder()
		val rendered = buildString {
			var cursor = 0
			for (match in TextFormats.find(source, currencies)) {
				append(source, cursor, match.start)
				val part = match.render(true, 2, callback)
				if (match.value == null) assertNull(part)
				append(part ?: source.substring(match.start, match.end))
				cursor = match.end
			}
			append(source, cursor, source.length)
		}
		assertEquals("https://example.org/v1.2.3 三 点 [14] [2014]年三月四日 [192] 点 [168] 点 [14] 点 一", rendered)
		assertEquals(listOf("14", "2014", "192", "168", "14"), calls)
	}

	@Test fun sourceAndBinaryCompatibilityAndNoPerInstanceRegex() {
		// Source compatibility: positional, named, default, null, and trailing-lambda call forms.
		val speller: (String) -> String = { "[$it]" }
		assertEquals("三点一四", NumberWords(true).decimal("3.14"))
		assertEquals("三点一四", NumberWords(chinese = true).decimal("3.14"))
		assertEquals("三点一四", NumberWords(true, null).decimal("3.14"))
		assertEquals("三点[14]", NumberWords(true, speller).decimal("3.14"))
		assertEquals("三点[14]", NumberWords(chinese = true, spellDigits = speller).decimal("3.14"))
		assertEquals("三点[14]", NumberWords(true) { "[$it]" }.decimal("3.14"))

		val match = TextFormats.find("192.168.14.1").single()
		assertEquals("一百九十二 点 一百六十八 点 十四 点 一", match.render(true))
		assertEquals("一 九 二 点 一 六 八 点 一 四 点 一", match.render(true, 2))
		assertEquals("一百九十二 点 一百六十八 点 十四 点 一", match.render(chinese = true))
		assertEquals("一 九 二 点 一 六 八 点 一 四 点 一", match.render(chinese = true, spellFrom = 2))
		assertEquals("一 九 二 点 一 六 八 点 一 四 点 一", match.render(true, 2, null))
		assertEquals("[192] 点 [168] 点 [14] 点 一", match.render(true, 2, speller))
		assertEquals("一百九十二 点 一百六十八 点 十四 点 一", match.render(true, spellDigits = speller))
		assertEquals("[192] 点 [168] 点 [14] 点 一", match.render(true, 2) { "[$it]" })

		assertEquals("三 点 一 四", TextFormats.normalize("3.14", true))
		assertEquals("三 点 一 四", TextFormats.normalize("3.14", true, 4))
		assertEquals("十二 点 一 四 五元", TextFormats.normalize("¥12.145", true, 4, currencies))
		assertEquals("十二 点 一 四 五元", TextFormats.normalize("¥12.145", chinese = true, currencies = currencies))
		assertEquals("十二 点 一 四 五元", TextFormats.normalize("¥12.145", true, 4, currencies, null))
		assertEquals("十二 点 [145]元", TextFormats.normalize("¥12.145", true, 4, currencies, speller))
		assertEquals("三 点 [14]", TextFormats.normalize("3.14", true, spellDigits = speller))
		assertEquals("[140606]", TextFormats.normalize("140606", true, 4, spellDigits = speller))
		assertEquals("三 点 [14]", TextFormats.normalize("3.14", true) { "[$it]" })

		// JVM binary compatibility with 0.1.6 signatures (including Kotlin $default methods).
		assertNotNull(NumberWords::class.java.getConstructor(Boolean::class.javaPrimitiveType))
		assertNotNull(
			TextFormats.Match::class.java.getMethod(
				"render",
				Boolean::class.javaPrimitiveType,
				Int::class.javaPrimitiveType,
			),
		)
		assertNotNull(
			TextFormats.Match::class.java.getMethod(
				"render\$default",
				TextFormats.Match::class.java,
				Boolean::class.javaPrimitiveType,
				Int::class.javaPrimitiveType,
				Int::class.javaPrimitiveType,
				Any::class.java,
			),
		)
		assertNotNull(
			TextFormats::class.java.getMethod(
				"normalize",
				String::class.java,
				Boolean::class.javaPrimitiveType,
				Int::class.javaPrimitiveType,
				Map::class.java,
			),
		)
		assertNotNull(
			TextFormats::class.java.getMethod(
				"normalize\$default",
				TextFormats::class.java,
				String::class.java,
				Boolean::class.javaPrimitiveType,
				Int::class.javaPrimitiveType,
				Map::class.java,
				Int::class.javaPrimitiveType,
				Any::class.java,
			),
		)

		// NumberWords must not hold per-instance Regex fields.
		val instanceRegexFields = NumberWords::class.java.declaredFields.filter {
			it.type == Regex::class.java && !Modifier.isStatic(it.modifiers)
		}
		assertEquals("Expected no per-instance Regex fields on NumberWords", emptyList<Any>(), instanceRegexFields)
	}

	@Test(timeout = 5000) fun repeatedCallbackNormalizationStaysFast() {
		val speller: (String) -> String = { "[$it]" }
		val text = "3.14 192.168.14.1 2014-03-04 v1.14 ".repeat(1000)
		val expected = "三 点 [14] [192] 点 [168] 点 [14] 点 一 [2014]年三月四日 v[1] 点 [14] ".repeat(1000)
		assertEquals(expected, TextFormats.normalize(text, true, 2, spellDigits = speller))
	}
}
