package org.speechnormalizer

import java.util.Base64
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class RuleParityTest {
	@Test fun sharedRuleContractExpectations() {
		javaClass.getResourceAsStream("/rules-contract.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				val source = fields[0]
				for (chinese in listOf(true, false)) {
					val expected = fields[if (chinese) 1 else 2]
					val locale = if (chinese) "zh-CN" else "en-US"
					for (threshold in listOf(2, 4, 9, 17)) {
						assertEquals(
							"input=$source locale=$locale threshold=$threshold",
							expected,
							TextFormats.normalize(source, chinese, threshold),
						)
					}
				}
			}
		}
	}

	@Test fun sharedRulesHaveExactPythonReadings() {
		val failures = mutableListOf<String>()
		javaClass.getResourceAsStream("/rules-parity.tsv")!!.bufferedReader().useLines { rows ->
			for (row in rows) {
				val fields = row.split('\t')
				fun decode(index: Int) = String(Base64.getDecoder().decode(fields[index]), Charsets.UTF_8)
				val source = decode(1)
				val threshold = fields[0].toInt()
				for (chinese in listOf(true, false)) {
					val expected = decode(if (chinese) 2 else 3)
					val locale = if (chinese) "zh-CN" else "en-US"
					val actual = TextFormats.normalize(
						source,
						chinese,
						threshold,
						mapOf("$" to "USD", "¥" to "CNY", "￥" to "CNY", "£" to "GBP"),
					)
					if (expected != actual) {
						failures.add("input=$source locale=$locale threshold=$threshold: expected <$expected>, actual <$actual>")
					}
				}
			}
		}
		assertTrue("" + failures.size + " parity differences\n" + failures.take(100).joinToString("\n"), failures.isEmpty())
	}
}
