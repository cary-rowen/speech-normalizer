package org.speechnormalizer

import java.util.Base64
import org.junit.Assert.assertTrue
import org.junit.Test

class RuleParityTest {
	@Test(timeout = 10000) fun repeatedUnicodePrefixesUseBoundedContext() {
		for (size in listOf(4000, 8000, 16000, 32000)) {
			val source = "😀1.2, ".repeat(size / 7)
			assertTrue(TextFormats.normalize(source, true).startsWith("😀一 点 二, "))
		}
	}

	@Test fun sharedRulesHaveExactPythonReadings() {
		val failures = mutableListOf<String>()
		javaClass.getResourceAsStream("/rules-parity.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				fun decode(index: Int) = String(Base64.getDecoder().decode(fields[index]), Charsets.UTF_8)
				val source = decode(1)
				for (chinese in listOf(true, false)) {
					val expected = decode(if (chinese) 2 else 3)
					val actual = TextFormats.normalize(source, chinese, fields[0].toInt(), mapOf("$" to "USD", "¥" to "CNY", "￥" to "CNY", "£" to "GBP"))
					if (expected != actual) failures.add("$source [zh=$chinese threshold=" + fields[0] + "]: expected <$expected>, actual <$actual>")
				}
			}
		}
		assertTrue("" + failures.size + " parity differences\n" + failures.take(100).joinToString("\n"), failures.isEmpty())
	}
}
