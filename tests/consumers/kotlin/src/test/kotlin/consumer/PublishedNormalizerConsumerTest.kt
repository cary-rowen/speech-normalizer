package consumer

import java.util.Base64
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.speechnormalizer.TextFormats

class PublishedNormalizerConsumerTest {
	private val currencies = mapOf("$" to "USD", "¥" to "CNY", "￥" to "CNY", "£" to "GBP")

	@Test fun resolvesPublishedNormalizerJar() {
		val location = requireNotNull(TextFormats::class.java.protectionDomain.codeSource?.location)
		val jarPath = location.path
		assertTrue("Expected published JAR, got $location", jarPath.endsWith(".jar"))
		val expectedVersion = System.getProperty("normalizer.version")?.trim().orEmpty()
		assertTrue("Expected normalizer.version system property", expectedVersion.isNotEmpty())
		if (!expectedVersion.endsWith("-SNAPSHOT")) {
			assertTrue(
				"Expected speech-normalizer-$expectedVersion.jar, got $jarPath",
				jarPath.endsWith("/speech-normalizer-$expectedVersion.jar"),
			)
		}
	}

	@Test fun sharedRuleContractExpectations() {
		var rowsChecked = 0
		javaClass.getResourceAsStream("/rules-contract.tsv")!!.bufferedReader(Charsets.UTF_8).useLines { rows ->
			for (row in rows) {
				if (row.isEmpty()) continue
				rowsChecked++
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
		assertTrue("Expected non-empty rules-contract.tsv", rowsChecked > 0)
	}

	@Test fun sharedRulesHaveExactPythonReadings() {
		var rowsChecked = 0
		val failures = mutableListOf<String>()
		javaClass.getResourceAsStream("/rules-parity.tsv")!!.bufferedReader(Charsets.UTF_8).useLines { rows ->
			for (row in rows) {
				if (row.isEmpty()) continue
				rowsChecked++
				val fields = row.split('\t')
				fun decode(index: Int) = String(Base64.getDecoder().decode(fields[index]), Charsets.UTF_8)
				val source = decode(1)
				val threshold = fields[0].toInt()
				for (chinese in listOf(true, false)) {
					val expected = decode(if (chinese) 2 else 3)
					val locale = if (chinese) "zh-CN" else "en-US"
					val actual = TextFormats.normalize(source, chinese, threshold, currencies)
					if (expected != actual) {
						failures.add(
							"input=$source locale=$locale threshold=$threshold: expected <$expected>, actual <$actual>",
						)
					}
				}
			}
		}
		assertTrue("Expected non-empty rules-parity.tsv", rowsChecked > 0)
		assertTrue("${failures.size} parity differences\n" + failures.take(100).joinToString("\n"), failures.isEmpty())
	}

	@Test fun publicFindPreservesProtectedMatchesAndUtf16Ranges() {
		val text = "https://example.com/2026-03-04 \uD83D\uDE00 -3.5℃"
		val matches = TextFormats.find(text, currencies)
		assertEquals(2, matches.size)

		val protectedUri = matches[0]
		assertEquals(0, protectedUri.start)
		assertEquals(30, protectedUri.end)
		assertEquals("https://example.com/2026-03-04", text.substring(protectedUri.start, protectedUri.end))
		assertNull(protectedUri.value)
		assertFalse(protectedUri.numeric)
		assertNull(protectedUri.render(true))
		assertNull(protectedUri.render(false))

		val temperature = matches[1]
		assertEquals(34, temperature.start)
		assertEquals(39, temperature.end)
		assertEquals("-3.5℃", text.substring(temperature.start, temperature.end))
		assertNotNull(temperature.value)
		assertTrue(temperature.numeric)
		assertEquals("零下三 点 五摄氏度", temperature.render(true))
		assertEquals("minus three point five degrees Celsius", temperature.render(false))

		val rejectedClock = "\uD83D\uDE00 008:05 AM"
		val rejectedMatches = TextFormats.find(rejectedClock)
		assertEquals(1, rejectedMatches.size)
		val clock = rejectedMatches[0]
		assertEquals(3, clock.start)
		assertEquals(12, clock.end)
		assertEquals("008:05 AM", rejectedClock.substring(clock.start, clock.end))
		assertNull(clock.value)
		assertTrue(clock.numeric)
		assertNull(clock.render(true))
		assertNull(clock.render(false))

		val fields = TextFormats.find("\uD83D\uDE00 08:05")
		assertEquals(listOf(3 to 5, 6 to 8), fields.map { it.start to it.end })
		assertTrue(fields.all { it.plainNumber })
		assertEquals(listOf("零 八", "零 五"), fields.map { it.render(true, 2) })
		assertEquals(listOf("08", "05"), fields.map { it.render(true, 4) })
		assertTrue(TextFormats.find("42").isEmpty())
		assertEquals("four two", TextFormats.normalize("42", false, 2))
		assertEquals("42", TextFormats.normalize("42", false, 4))
	}
}
