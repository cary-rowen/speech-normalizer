package org.speechnormalizer

import java.math.BigDecimal
import java.text.DateFormatSymbols
import java.util.Locale

class NumberWords @JvmOverloads constructor(
	private val chinese: Boolean,
	spellDigits: ((String) -> String)? = null,
) {
	private val digitSpeller: ((String) -> String)? = spellDigits
	private fun word(zh: String, en: String) = if (chinese) zh else en
	val digitWords: List<String> = if (chinese) zhDigitWords else enDigitWords
	private val scales: List<String> get() = if (chinese) zhScales else enScales

	fun cardinal(raw: String): String = cardinal(raw, alternateTwo = true)

	private fun cardinal(raw: String, alternateTwo: Boolean): String {
		require(integer.matches(raw))
		val unsigned = raw.removePrefix("-").removePrefix("+").trimStart('0').ifEmpty { "0" }
		val sign = if (raw.startsWith('-')) word("负", "minus ") else ""
		if (unsigned.length <= 16) return sign + smallCardinal(unsigned.toLong(), alternateTwo)
		// Beyond the named scales, spell exactly without recursive magnitude guesses.
		return sign + spellDigits(unsigned)
	}

	private fun smallCardinal(value: Long, alternateTwo: Boolean): String {
		if (value == 0L) return digitWords[0]
		if (!chinese) {
			fun group(n: Int): String {
				val lower = n % 100
				val tail = when {
					lower == 0 -> ""
					lower < 10 -> digitWords[lower]
					lower < 20 -> teens[lower - 10]
					else -> tens[lower / 10] + if (lower % 10 == 0) "" else "-" + digitWords[lower % 10]
				}
				return (if (n >= 100) digitWords[n / 100] + " hundred" + if (tail.isEmpty()) "" else " " else "") + tail
			}
			var rest = value
			val parts = mutableListOf<String>()
			var index = 0
			while (rest > 0) {
				val n = (rest % 1000).toInt()
				if (n != 0) parts.add(group(n) + scales[index])
				rest /= 1000
				index++
			}
			return parts.asReversed().joinToString(" ")
		}
		val result = StringBuilder()
		var zero = false
		var groupDivisor = 1_000_000_000_000L
		for (scale in 3 downTo 0) {
			val n = (value / groupDivisor % 10_000).toInt()
			groupDivisor /= 10_000
			if (n == 0) { zero = result.isNotEmpty(); continue }
			if (result.isNotEmpty() && (zero || n < 1000)) result.append('零')
			zero = false
			val group = StringBuilder()
			var divisor = 1000
			for (unit in units) {
				val digit = n / divisor % 10
				if (digit == 0) { if (group.isNotEmpty()) zero = true }
				else {
					if (zero) group.append('零')
					group.append(if (alternateTwo && digit == 2 && (divisor >= 100 || n == 2 && scale > 0 && result.isEmpty())) "两" else digitWords[digit]).append(unit)
					zero = false
				}
				divisor /= 10
			}
			result.append(group).append(scales[scale])
			zero = false
		}
		return result.toString().let { if (it.startsWith("一十")) it.substring(1) else it }
	}

	fun ordinal(raw: String): String {
		val cardinal = cardinal(raw, alternateTwo = false)
		if (chinese) return "第" + cardinal
		val start = maxOf(cardinal.lastIndexOf(' '), cardinal.lastIndexOf('-')) + 1
		val last = cardinal.substring(start)
		val ending = when (last) {
			"one" -> "first"; "two" -> "second"; "three" -> "third"; "five" -> "fifth"
			"eight" -> "eighth"; "nine" -> "ninth"; "twelve" -> "twelfth"
			else -> if (last.endsWith('y')) last.dropLast(1) + "ieth" else last + "th"
		}
		return cardinal.substring(0, start) + ending
	}

	fun spellDigits(raw: String): String {
		require(digits.matches(raw))
		digitSpeller?.let { return it(raw) }
		return buildString {
			for (index in raw.indices) {
				if (index > 0) append(' ')
				append(digitWords[raw[index] - '0'])
			}
		}
	}

	fun version(parts: List<String>): String = parts.joinToString(word(" 点 ", " dot "), transform = ::spellDigits)

	internal fun ipv4(parts: List<String>, spellFrom: Int): String = parts.joinToString(word(" 点 ", " dot ")) {
		normalizedNumber(it, it.length >= spellFrom || it.length > 1 && it.startsWith('0'))
	}

	fun decimal(raw: String, spellWhole: Boolean = false): String {
		val parts = raw.split('.', limit = 2)
		val whole = if (spellWhole) (if (raw.startsWith('-')) word("负", "minus ") else "") +
			spellDigits(parts[0].removePrefix("-").removePrefix("+")) else cardinal(parts[0])
		return (if (raw.startsWith('+')) word("正", "plus ") else "") + whole +
			if (parts.size == 1) "" else word("点", " point ") +
				if (chinese && digitSpeller == null) buildString { for (digit in parts[1]) append(digitWords[digit - '0']) } else spellDigits(parts[1])
	}

	fun date(year: Int?, month: Int?, day: Int?, weekday: Int? = null): String =
		if (chinese) buildString {
			if (year != null) append(spellDigits(year.toString())).append("年")
			if (month != null) append(cardinal((month + 1).toString())).append("月")
			if (day != null) append(cardinal(day.toString())).append("日")
			if (weekday != null) append(" ").append(zhWeekdays[weekday])
		} else listOfNotNull(weekday?.let { enWeekdays[it] }, month?.let { enMonths[it] },
			day?.let { ordinal(it.toString()) }, year?.let { cardinal(it.toString()) }).joinToString(" ")

	internal fun normalizedDate(year: Int?, month: Int, day: Int): String =
		date(year, month - 1, day).let { if (chinese) it else it.replace('-', ' ') }

	fun time(hours: Int, minutes: Int, seconds: Int?): String =
		if (chinese) cardinal(hours.toString()) + "点" +
			(if (minutes == 0 && seconds == null) "整" else
				(if (minutes in 1..9) "零" else "") + cardinal(minutes.toString()) + "分") +
			(if (seconds == null) "" else cardinal(seconds.toString()) + "秒")
		else cardinal(hours.toString()) + (if (minutes == 0) " o'clock" else
			(if (minutes < 10) " oh " else " ") + cardinal(minutes.toString())) +
			(if (seconds == null) "" else " and " + cardinal(seconds.toString()) + if (seconds == 1) " second" else " seconds")

	fun duration(hours: Int?, minutes: Int?, seconds: Int?): String {
		val names = if (chinese) listOf("小时", "分钟", "秒") else listOf("hour", "minute", "second")
		return listOf(hours, minutes, seconds).mapIndexedNotNull { index, value ->
			if (value == null || value == 0) null else cardinal(value.toString()) +
				word("", " ") + names[index] + if (!chinese && value != 1) "s" else ""
		}.joinToString(word("", " ")).ifEmpty { word("零秒", "zero seconds") }
	}

	fun quantity(raw: String, unit: String): String {
		val number = raw.replace(",", "")
		return when (unit) {
			"%", "‰" -> if (chinese) (if (number.startsWith('-')) "负" else if (number.startsWith('+')) "正" else "") +
				(if (unit == "%") "百分之" else "千分之") + decimal(number.removePrefix("-").removePrefix("+"))
				else decimal(number) + if (unit == "%") " percent" else " per mille"
			"°" -> decimal(number) + if (chinese) "度"
				else if (BigDecimal(number).abs().compareTo(BigDecimal.ONE) == 0) " degree" else " degrees"
			"℃", "℉" -> if (chinese) (if (number.startsWith('-')) "零下" + decimal(number.substring(1)) else decimal(number)) +
				(if (unit == "℃") "摄氏度" else "华氏度")
				else decimal(number) + (if (BigDecimal(number).abs().compareTo(BigDecimal.ONE) == 0) " degree " else " degrees ") +
					if (unit == "℃") "Celsius" else "Fahrenheit"
			else -> throw IllegalArgumentException("Unsupported measurement: $unit")
		}
	}

	internal fun money(raw: String, currency: String): String {
		val sign = if (raw.startsWith('-')) word("负", "minus ") else if (raw.startsWith('+')) word("正", "plus ") else ""
		val parts = raw.removePrefix("-").removePrefix("+").replace(",", "").split('.', limit = 2)
		val whole = parts[0].trimStart('0').ifEmpty { "0" }
		var fraction = parts.getOrNull(1)
		val precision = if (currency == "JPY") 0 else 2
		val minor = if (fraction != null && fraction.length <= precision) fraction.padEnd(precision, '0').toInt() else 0
		if (fraction != null && fraction.length <= precision) fraction = null
		fun integer(digits: String): String = if (digits.length > 16) spellDigits(digits) else cardinal(digits).let { if (chinese) it else it.replace('-', ' ') }
		val spoken = integer(whole) + if (fraction == null) "" else word(" 点 ", " point ") + spellDigits(fraction)
		if (chinese) {
			val major = when (currency) { "CNY" -> "元"; "USD" -> "美元"; "HKD" -> "港元"; "EUR" -> "欧元"; "GBP" -> "英镑"; else -> "日元" }
			val text = sign + spoken + major
			if (minor == 0) return text
			if (currency == "CNY") {
				val jiao = minor / 10; val fen = minor % 10
				return text + (if (jiao != 0) digitWords[jiao] + "角" else if (whole != "0") "零" else "") +
					if (fen == 0) "" else digitWords[fen] + "分"
			}
			val unit = when (currency) { "USD" -> "美分"; "HKD" -> "仙"; "EUR" -> "欧分"; else -> "便士" }
			return text + integer(minor.toString()) + unit
		}
		val singular = fraction == null && whole == "1"
		val major = when (currency) {
			"CNY" -> "yuan"; "JPY" -> "yen"
			"USD" -> if (singular) "US dollar" else "US dollars"
			"HKD" -> if (singular) "Hong Kong dollar" else "Hong Kong dollars"
			"EUR" -> if (singular) "euro" else "euros"
			else -> if (singular) "pound" else "pounds"
		}
		val unit = when (currency) { "CNY" -> "fen"; "GBP" -> if (minor == 1) "penny" else "pence"; else -> if (minor == 1) "cent" else "cents" }
		return sign + spoken + " " + major + if (minor == 0) "" else " " + integer(minor.toString()) + " " + unit
	}

	fun range(first: String, last: String) = first + word("至", " to ") + last

	internal fun normalizedNumber(raw: String, spellWhole: Boolean = false): String {
		val parts = raw.removePrefix("-").removePrefix("+").replace(",", "").split('.', limit = 2)
		val whole = parts[0].ifEmpty { "0" }
		val sign = if (raw.startsWith('-')) word("负", "minus ") else if (raw.startsWith('+')) word("正", "plus ") else ""
		val unsigned = whole.trimStart('0').ifEmpty { "0" }
		val integer = when {
			spellWhole -> spellDigits(whole)
			unsigned.length > 16 -> spellDigits(unsigned)
			chinese -> cardinal(unsigned)
			else -> cardinal(unsigned).replace('-', ' ')
		}
		return sign + integer + if (parts.size == 1) "" else word(" 点 ", " point ") + spellDigits(parts[1])
	}

	internal fun clock(hours: Int, minutes: Int, seconds: String?, meridiem: String?, utcOffset: Int?): String {
		var hour = hours
		val result = StringBuilder()
		if (chinese) {
			if (meridiem != null) {
				hour %= 12
				val clock = hour + if (meridiem == "pm") 12 else 0
				result.append(when (clock) { in 0..4 -> "凌晨"; in 5..7 -> "早上"; in 8..11 -> "上午"; 12 -> "中午"; in 13..18 -> "下午"; else -> "晚上" })
				if (meridiem == "pm" && hour == 0) hour = 12
			}
			result.append(if (hour == 2) "两点" else normalizedNumber(hour.toString()) + "点")
			if (minutes != 0 || seconds != null) result.append(if (minutes in 1..9) "零" else "").append(normalizedNumber(minutes.toString())).append("分")
			else result.append("整")
			if (seconds != null) result.append(normalizedNumber(seconds)).append("秒")
		} else {
			val spokenHour = normalizedNumber(hour.toString())
			result.append(when {
				minutes != 0 -> spokenHour + (if (minutes < 10) " oh " else " ") + normalizedNumber(minutes.toString())
				hour == 0 || hour == 24 -> if (seconds == null) "midnight" else spokenHour + " hundred hours"
				hour > 12 -> spokenHour + " hundred"
				meridiem == null || seconds != null -> spokenHour + " o'clock"
				else -> spokenHour
			})
			if (seconds != null) result.append(" and ").append(count(seconds, "second", "seconds"))
			if (meridiem != null) result.append(if (meridiem == "am") " a m" else " p m")
		}
		if (utcOffset != null) {
			result.append(word("协调世界时", " UTC"))
			if (utcOffset != 0) {
				result.append(if (utcOffset > 0) word("加", " plus") else word("减", " minus"))
				val offset = kotlin.math.abs(utcOffset)
				if (offset / 60 > 0) result.append(word(normalizedNumber((offset / 60).toString()) + "小时", " " + count((offset / 60).toString(), "hour", "hours")))
				if (offset % 60 > 0) result.append(word(normalizedNumber((offset % 60).toString()) + "分", " " + count((offset % 60).toString(), "minute", "minutes")))
			}
		}
		return result.toString()
	}

	private fun count(raw: String, singular: String, plural: String) = normalizedNumber(raw) + " " +
		if ('.' !in raw && raw.trimStart('0') == "1") singular else plural

	internal fun elapsed(hours: String?, minutes: String, seconds: String): String = if (chinese)
		(hours?.let { normalizedNumber(it) + "小时" } ?: "") + normalizedNumber(minutes) + "分" + normalizedNumber(seconds) + "秒"
		else (hours?.let { count(it, "hour", "hours") + " " } ?: "") + count(minutes, "minute", "minutes") + " " + count(seconds, "second", "seconds")

	internal fun ratio(left: String, right: String) = normalizedNumber(left) + word("比", " to ") + normalizedNumber(right)

	internal fun normalizedQuantity(raw: String, unit: String): String {
		val number = raw.replace(",", "")
		val sign = if (number.startsWith('-')) word("负", "minus ") else if (number.startsWith('+')) word("正", "plus ") else ""
		val unsigned = number.removePrefix("-").removePrefix("+")
		return when (unit) {
			"%", "‰" -> if (chinese) sign + (if (unit == "%") "百分之" else "千分之") + normalizedNumber(unsigned)
				else sign + normalizedNumber(unsigned) + if (unit == "%") " percent" else " per mille"
			"°" -> sign + normalizedNumber(unsigned) + if (chinese) "度"
				else if (BigDecimal(unsigned).compareTo(BigDecimal.ONE) == 0) " degree" else " degrees"
			"℃", "℉" -> if (chinese) (if (number.startsWith('-')) "零下" else sign) + normalizedNumber(unsigned) + if (unit == "℃") "摄氏度" else "华氏度"
				else sign + normalizedNumber(unsigned) + (if (BigDecimal(unsigned).compareTo(BigDecimal.ONE) == 0) " degree " else " degrees ") + if (unit == "℃") "Celsius" else "Fahrenheit"
			else -> error("Unsupported quantity")
		}
	}

	private companion object {
		val integer = Regex("[+-]?[0-9]+")
		val digits = Regex("[0-9]+")
		val zhDigitWords = listOf("零", "一", "二", "三", "四", "五", "六", "七", "八", "九")
		val enDigitWords = listOf("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
		val teens = listOf("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen")
		val tens = listOf("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
		val zhScales = listOf("", "万", "亿", "兆")
		val enScales = listOf("", " thousand", " million", " billion", " trillion", " quadrillion")
		val units = listOf("千", "百", "十", "")
		val zhWeekdays by lazy { DateFormatSymbols(Locale.SIMPLIFIED_CHINESE).weekdays.toList() }
		val enWeekdays by lazy { DateFormatSymbols(Locale.US).weekdays.toList() }
		val enMonths by lazy { DateFormatSymbols(Locale.US).months.toList() }
	}
}
