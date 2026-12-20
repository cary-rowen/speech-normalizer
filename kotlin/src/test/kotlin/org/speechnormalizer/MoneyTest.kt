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
	@Test fun longInputsRemainBounded() {
		for (text in listOf("1" + ",111".repeat(1023) + ",", "9".repeat(4096) + "元", "¥1" + ",111".repeat(1023), "1-".repeat(2000) + "元")) {
			TextFormats.find(text, currencies).forEach { it.render(true) }
		}
	}
}
