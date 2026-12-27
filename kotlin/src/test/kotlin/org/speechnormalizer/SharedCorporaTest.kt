package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class SharedCorporaTest {
	private val currencies = mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP")

	@Test fun unicodeMoneyRetainsExplicitSemantics() {
		javaClass.getResourceAsStream("/kotlin-money-widths.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val (text, ascii) = row.split('\t')
				for (chinese in listOf(true, false)) for (threshold in listOf(2, 4, 9)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					val spoken = renderMatches(ascii, chinese, threshold)
					assertTrue("input=$text locale=$locale threshold=$threshold", spoken != ascii)
					assertEquals(
						"input=$text locale=$locale threshold=$threshold",
						spoken,
						renderMatches(text, chinese, threshold),
					)
				}
			}
		}
	}

	@Test fun punctuationSeparatesValidReadingsFromUnicodeFallback() {
		javaClass.getResourceAsStream("/kotlin-readings.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					assertEquals(
						"input=${fields[1]} locale=$locale threshold=${fields[0]}",
						fields[if (chinese) 2 else 3],
						TextFormats.normalize(fields[1], chinese, fields[0].toInt(), currencies),
					)
				}
			}
		}
	}

	@Test fun integerGapsUseTheSelectedRenderingPolicy() {
		val malformed = "1234..５"
		assertEquals(malformed, renderMatches(malformed, true, 4))
		assertEquals(malformed, TextFormats.normalize(malformed, true, 4))
		assertEquals(malformed, TextFormats.normalize(malformed, false, 4))
		val source = "1234, ５"
		assertEquals(source, renderMatches(source, true, 4))
		assertEquals("一 二 三 四, ５", TextFormats.normalize(source, true, 4))
		assertEquals("one two three four, ５", TextFormats.normalize(source, false, 4))
	}

	@Test fun unicodeFallbackStaysWhole() {
		javaClass.getResourceAsStream("/kotlin-fallback.txt")!!.bufferedReader().useLines { cases ->
			for (source in cases) {
				for (chinese in listOf(true, false)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					for (threshold in listOf(2, 4, 9, 17)) {
						assertEquals(
							"input=$source locale=$locale threshold=$threshold",
							source,
							TextFormats.normalize(source, chinese, threshold, currencies),
						)
					}
				}
			}
		}
	}

	@Test fun sharedIPv4Corpus() {
		javaClass.getResourceAsStream("/ipv4.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					assertEquals("input=${fields[0]} threshold=${fields[1]} chinese=$chinese", fields[if (chinese) 2 else 3],
						TextFormats.normalize(fields[0], chinese, fields[1].toInt()))
				}
			}
		}
		val text = "😀 https://user:pass@192.168.10.1:80/a1234?q=1.2.3.4"
		val matches = TextFormats.find(text).filter { it.value != null }
		assertEquals(1, matches.size)
		assertEquals("192.168.10.1", text.substring(matches.single().start, matches.single().end))
		assertEquals('@', matches.single().left)
		assertEquals(':', matches.single().right)
		// Trailing URI punctuation stays outside protected matches so hosts keep their punctuation rules.
		for (suffix in listOf(")", ".", ",", ";", "?", "↑", "）")) {
			val wrapped = "http://192.168.10.1$suffix"
			val all = TextFormats.find(wrapped)
			assertEquals(wrapped, listOf("http://", "192.168.10.1"), all.map { wrapped.substring(it.start, it.end) })
			assertEquals('/', all[1].left)
			assertEquals(suffix.first(), all[1].right)
		}
		val balanced = "(http://192.168.10.1/path/(1))"
		assertEquals(
			listOf("http://", "192.168.10.1", "/path/(1)"),
			TextFormats.find(balanced).map { balanced.substring(it.start, it.end) },
		)
	}

	@Test fun uriBoundariesKeepUnicodePaths() {
		val uri = "https://example.org/路径1?a=1&b=1234"
		for (delimiter in "\"“”，。；！？（）【】 \t\n\u0085\u3000<>") {
			val text = uri + delimiter + "1234"
			assertEquals("delimiter=${delimiter.code}", uri.length, TextFormats.find(text).first().end)
		}
		for (suffix in listOf("甲", "é", "😀", "«", "»", "\u0301", "&", "[", "]")) {
			val text = uri + suffix + "1234"
			assertEquals(text, text.length, TextFormats.find(text).single().end)
		}
	}

	@Test fun sharedVersionCorpus() {
		javaClass.getResourceAsStream("/versions.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					val expected = fields[if (chinese) 1 else 2]
					val actual = renderMatches(fields[0], chinese)
					assertEquals("input=${fields[0]} locale=$locale", expected, actual)
				}
			}
		}
	}

	@Test fun sharedDecimalThresholds() {
		javaClass.getResourceAsStream("/decimals.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				for (chinese in listOf(true, false)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					val expected = fields[if (chinese) 2 else 3]
					val actual = renderMatches(fields[0], chinese, fields[1].toInt())
					assertEquals("input=${fields[0]} locale=$locale threshold=${fields[1]}", expected, actual)
				}
			}
		}
		for (text in listOf("file164.50KB/s", "164.50KB/s/path", "164.50KB/s.txt", "164.50kbpsExtra",
			"/tmp/164.50KB/s", "https://example.org/164.50KB/s", "164.50KB@example.org")) {
			assertEquals(text, renderMatches(text, false, 2))
		}
	}

	@Test fun invalidClocksStayWhole() {
		javaClass.getResourceAsStream("/invalid-clocks.txt")!!.bufferedReader().useLines { cases ->
			for (case in cases) for ((prefix, suffix) in listOf("" to "", "（" to "）", "时间 " to "。", "clock " to ";")) {
				val text = prefix + case + suffix
				for (chinese in listOf(true, false)) for (threshold in listOf(2, 9)) {
					val locale = if (chinese) "zh-CN" else "en-US"
					assertEquals(
						"input=$text locale=$locale threshold=$threshold",
						text,
						renderMatches(text, chinese, threshold),
					)
				}
			}
		}
	}

	@Test fun ambiguousFormatsFallBack() {
		javaClass.getResourceAsStream("/fallback.tsv")!!.bufferedReader().useLines { cases ->
			for (row in cases) {
				val (threshold, source) = row.split('\t')
				for ((prefix, suffix) in listOf("" to "", "引用（" to "）", "Text: " to ";")) {
					val text = prefix + source + suffix
					for (chinese in listOf(true, false)) {
						val locale = if (chinese) "zh-CN" else "en-US"
						assertEquals(
							"input=$text locale=$locale threshold=$threshold",
							text,
							renderMatches(text, chinese, threshold.toInt()),
						)
					}
				}
			}
		}
	}
}
