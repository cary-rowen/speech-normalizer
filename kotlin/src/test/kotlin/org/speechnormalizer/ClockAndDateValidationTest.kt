package org.speechnormalizer

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ClockAndDateValidationTest {
	@Test fun clocksMustValidateEveryFieldAndTail() {
		for (tail in listOf(":5", ":５", "+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000")) {
			val text = "12点30分" + tail
			assertEquals(text, renderMatches(text, false, 2))
		}
		for (tail in listOf("+ .5", "+ -.5", "++08:00 +.5", "+ .5 +3000")) {
			val text = "duration:12:30" + tail
			assertEquals(text, renderMatches(text, false, 2))
		}
		assertEquals("duration:12:30:５", TextFormats.normalize("duration:12:30:５", false, 2))
		assertEquals("duration:one two:three zero:5", TextFormats.normalize("duration:12:30:5", false, 2))
		assertEquals("duration:12:30:5", TextFormats.normalize("duration:12:30:5", false, 4))
		for (text in listOf("１２点30分", "12点３０分", "12点30分45.５秒")) {
			assertEquals(text, renderMatches(text, false, 2))
		}
		assertEquals("twelve thirty, plus zero point five", renderMatches("12点30分, +.5", false))
		assertEquals("twelve thirty\nplus zero point five", renderMatches("12点30分\n+.5", false))
		for (head in listOf("2026-03-04T12:30+08:00", "12点30分", "duration:12:30")) for (newline in listOf("\n", "\r\n", "\u2028")) for (tail in listOf("+0.5", "50%", "Next sentence")) {
			assertEquals(renderMatches(head, false) + newline + renderMatches(tail, false), renderMatches(head + newline + tail, false))
		}
	}

	@Test fun addressLabelsDoNotSuppressClockLabels() {
		for (label in listOf("mac:", "ip:", "Address:", "host_id:", "地址:", "网卡:", "mac-1:", "eth0.1:")) {
			for (address in listOf("aa:11:bb:22:cc:33", "2001:db8:0:0:0:0:0:1", "2001:db8::1")) {
				val text = label + address
				assertEquals(text, renderMatches(text, false, 2))
			}
		}
		assertEquals("duration:12:30", TextFormats.normalize("duration:12:30", false))
		assertEquals("duration:one two:three zero", TextFormats.normalize("duration:12:30", false, 2))
		assertEquals("time:twelve thirty", renderMatches("time:12点30分", false))
		assertEquals("time:eight oh five a m", renderMatches("time:08:05 AM", false))
	}

	@Test fun invalidTimezonesDoNotExposeDecimalFragments() {
		for (sign in listOf("+", "-", "－", "＋", "−", "–", "—")) {
			for (space in listOf("", " ", "\t", "\u00a0", "\u3000")) {
				for (prefix in listOf("2026-03-04T12:30", "-2026.03.04T12:30")) {
					val text = prefix + space + sign + space + ".5"
					for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese, 2))
				}
			}
		}
	}

	@Test fun dateValidationRejectsUnsupportedCharactersBeforeExtractingFields() {
		for (zero in listOf(0x1D7CE, 0x1D7D8, 0x104A0, 0xFF10, 0x660)) for (digit in 0..9) {
			val value = String(Character.toChars(zero + digit))
			for (text in listOf("2026-03-1$value", "2026-1$value-04", "2026年3月4${value}日",
				"2026-03-04-$value", "2026-03-04.$value", "2026-03-04+$value", "2026/03/04/$value")) {
				for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese, 2))
			}
		}
	}

	@Test fun datesDecimalsAndLongCandidates() {
		for (text in listOf("2026/12/16", "2026-12-16", "2026年12月16日")) {
			assertEquals("二 零 二 六年十二月十六日", renderMatches(text, true))
		}
		for (text in listOf("2026/02/30", "2026-12/16", "3.12.5%", "1,23.45", "1.234,56")) {
			assertEquals(text, renderMatches(text, true))
		}
		assertEquals("负零 点 零 五", renderMatches("-.05", true))
		assertEquals("零 零 点 一 二", renderMatches("00.12", true))
		assertEquals("😀零 点 一 点 十二", renderMatches("😀0.1.12", true))
		assertEquals("😀零 点 一 点 一 二", renderMatches("😀0.1.12", true, 2))
		val long = "1." + "2".repeat(4096) + ".3"
		assertEquals(4096, renderMatches(long, false).split(' ').count { it == "two" })
		assertTrue(TextFormats.find("9".repeat(4096)).isEmpty())
		assertTrue(renderMatches("9".repeat(4096) + ".1", false).endsWith("point one"))
	}

	@Test fun ordinaryWordsAndIdentifiersKeepTheirMeaning() {
		for (text in listOf("补0时间", "补0     时间", "2点心", "3时区", "3圆形", "222元件",
			"v8:00", "id12:30", "id12:30:45", "12:30suffix", "08:05Zoom",
			"2026-12-15T08:05Zone", "id2026年12月16日", "2026/12/16suffix")) {
			for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese))
		}
		assertEquals("3时15分", renderMatches("3时15分", true))
		assertEquals("3时一 五分", TextFormats.normalize("3时15分", true, 2))
		assertEquals("三点十五分", renderMatches("3点15分", true))
	}

	@Test fun timeLabelsDoNotConsumeWordPrefixes() {
		for (text in listOf("12时30分配", "12点30分外", "12点30分开始", "12时30分20秒杀",
			"3分钟热度", "60秒杀", "3小时候")) {
			for (chinese in listOf(true, false)) assertEquals(text, renderMatches(text, chinese))
		}
	}

	@Test fun clocksAndCalendarsRequireValidFields() {
		for (hour in 0..26) for (minute in 0..61) for (second in listOf(0, 1, 59, 60, 99)) {
			val text = "%02d点%02d分%02d秒".format(java.util.Locale.ROOT, hour, minute, second)
			val valid = minute < 60 && second < 60 && (hour < 24 || hour == 24 && minute == 0 && second == 0)
			assertEquals(text, valid, TextFormats.find(text).any { it.value != null })
		}
		for (year in listOf(0, 1900, 2000, 2024, 2026, 2100, 9999)) for (month in 0..13) for (day in 0..32) {
			val text = "%04d-%02d-%02d".format(java.util.Locale.ROOT, year, month, day)
			val valid = year != 0 && runCatching { java.time.LocalDate.of(year, month, day) }.isSuccess
			assertEquals(text, valid, TextFormats.find(text).any { it.value != null })
		}
		assertEquals("耗时1时30分", renderMatches("耗时1时30分", true))
		assertEquals("耗时1时三 零分", TextFormats.normalize("耗时1时30分", true, 2))
	}
}
