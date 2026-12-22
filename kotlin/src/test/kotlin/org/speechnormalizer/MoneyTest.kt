package org.speechnormalizer

import org.junit.Assert.*
import org.junit.Test

class MoneyTest {
	private val currencies = mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP")
	@Test fun sharedPythonAndAndroidCorpus() {
		javaClass.getResourceAsStream("/money.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				val text = fields[0]
				for (chinese in listOf(true, false)) {
					val result = StringBuilder()
					var cursor = 0
					for (match in TextFormats.find(text, currencies)) {
						result.append(text, cursor, match.start)
						val raw = text.substring(match.start, match.end)
						// This corpus selects only the money rule in Python as well.
						result.append(if (Money.parse(raw, currencies) != null) match.render(chinese) else raw)
						cursor = match.end
					}
					assertEquals(
						"input=$text locale=${if (chinese) "zh-CN" else "en-US"}",
						fields[if (chinese) 1 else 2],
						result.append(text, cursor, text.length).toString(),
					)
				}
			}
		}
	}
	@Test(timeout = 5000) fun longInputsRemainBounded() {
		val grouped = "1" + ",111".repeat(1023) + ","
		assertTrue(TextFormats.find(grouped, currencies).isEmpty())
		assertEquals("一 ".repeat(3069) + "一,", TextFormats.normalize(grouped, true, currencies = currencies))
		assertEquals("九 ".repeat(4095) + "九元", renderMatches("9".repeat(4096) + "元", true))
		assertEquals("一 ".repeat(3069) + "一元", renderMatches("¥1" + ",111".repeat(1023), true))
		val rejected = "1-".repeat(2000) + "元"
		assertEquals(rejected, renderMatches(rejected, true))
	}
}
