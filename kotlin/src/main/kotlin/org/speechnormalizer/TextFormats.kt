package org.speechnormalizer

import java.time.DateTimeException
import java.time.LocalDate
import java.util.Locale
import java.util.regex.Matcher
import java.util.regex.Pattern

/** Automatic Mandarin/English readings with conservative fallback and UTF-16 source ranges. */
object TextFormats {
	private val tokens by lazy { Pattern.compile(TextGrammar.tokens) }
	private val numberPattern by lazy { Regex(TextGrammar.number) }
	private val versionContext by lazy { Regex(TextGrammar.versionContext) }
	private val durationContext by lazy { Regex(TextGrammar.durationContext) }
	private val ratioContext by lazy { Regex(TextGrammar.ratioContext) }
	private val clockPattern by lazy { Regex(TextGrammar.time) }
	private val dateSeparators by lazy { Regex("[-/年月日号號]") }
	private val clockSeparators by lazy { Regex("[点點时時分秒]") }
	private val ratioPattern by lazy { Regex("[0-9]+[ \\t]*:[ \\t]*[0-9]+") }
	private val scaleSuffix by lazy { Pattern.compile(TextGrammar.scaleSuffix) }
	private val semanticTail by lazy { Pattern.compile(TextGrammar.semanticTail) }
	private val versionTail by lazy { Pattern.compile(TextGrammar.versionTail) }
	private val quantityTail by lazy { Pattern.compile(TextGrammar.quantityTail) }
	private val slashNumeric by lazy { Pattern.compile(TextGrammar.slashNumeric) }
	private val moneyTail by lazy { Pattern.compile(MoneyGrammar.invalidTail) }
	private val meridiemTail by lazy { Pattern.compile(TextGrammar.meridiemTail) }
	private val dataUnit by lazy { Pattern.compile(TextGrammar.dataUnit) }
	private val words = arrayOf(NumberWords(true), NumberWords(false))
	private const val tokenPunctuation = "+-＋－−–—./\\$¥￥€£@[]:_"

	private fun asciiLetter(cp: Int) = cp in 65..90 || cp in 97..122
	private fun word(cp: Int) = Character.isLetterOrDigit(cp) || Character.getType(cp).let {
		it == Character.LETTER_NUMBER.toInt() || it == Character.OTHER_NUMBER.toInt()
	}
	private fun horizontal(cp: Int) = (Character.isWhitespace(cp) || Character.isSpaceChar(cp)) &&
		cp !in 10..13 && cp !in 28..30 && cp != 133 && cp != 0x2028 && cp != 0x2029
	private fun context(text: String, end: Int): String {
		var start = end
		repeat(24) { if (start > 0) start -= Character.charCount(text.codePointBefore(start)) }
		return text.substring(start, end)
	}
	private fun before(text: String, start: Int) = if (start == 0) -1 else text.codePointBefore(start)
	private fun after(text: String, end: Int) = if (end == text.length) -1 else text.codePointAt(end)
	private fun contains(chars: String, cp: Int) = cp >= 0 && cp <= 0xffff && cp.toChar() in chars
	private fun tokenCandidate(cp: Int) = Character.isLetterOrDigit(cp) ||
		(cp in 0..0xffff && cp.toChar() in tokenPunctuation) || cp == 0xff0e
	private fun dottedVersionBefore(text: String, end: Int): Boolean {
		var pos = end
		while (pos > 0 && horizontal(text.codePointBefore(pos))) pos -= Character.charCount(text.codePointBefore(pos))
		var dots = 0
		var digits = 0
		while (pos > 0) {
			val cp = text.codePointBefore(pos)
			if (Character.isDigit(cp)) { digits++; pos -= Character.charCount(cp) }
			else if (digits > 0 && contains(".．", cp)) { dots++; digits = 0; pos-- }
			else break
		}
		if (digits == 0 || dots == 0) return false
		return dots >= 2 || versionContext.containsMatchIn(context(text, pos))
	}

	sealed interface Value {
		fun render(words: NumberWords, spellFrom: Int = 17): String
	}
	private data class NumberValue(val raw: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int): String {
			val whole = raw.removePrefix("-").removePrefix("+").substringBefore('.').replace(",", "").ifEmpty { "0" }
			if ('.' !in raw && whole.length < spellFrom) return raw
			return words.normalizedNumber(raw, whole.length >= spellFrom || whole.length > 1 && whole.startsWith('0'))
		}
	}
	private data class DateValue(val year: Int?, val month: Int, val day: Int) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.date(year, month - 1, day).replace('-', ' ')
	}
	private data class TimeValue(val hours: Int, val minutes: Int, val seconds: String?, val meridiem: String?, val offset: Int?) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.clock(hours, minutes, seconds, meridiem, offset)
	}
	private data class DurationValue(val hours: String?, val minutes: String, val seconds: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.elapsed(hours, minutes, seconds)
	}
	private data class DateTimeValue(val date: DateValue, val time: TimeValue) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = date.render(words) + " " + time.render(words)
	}
	private data class QuantityValue(val amount: String, val unit: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.normalizedQuantity(amount, unit)
	}
	private data class RatioValue(val left: String, val right: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.ratio(left, right)
	}
	private data class VersionValue(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.version(parts)
	}
	internal data class RangeValue(val first: Value, val last: Value) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.range(first.render(words, spellFrom), last.render(words, spellFrom))
	}
	/**
	 * Source interval [start, end). A null value preserves the entire interval.
	 * [chinese] is a Han-script hint, not the output language; [numeric] distinguishes numeric
	 * candidates from protected nonnumeric text. Rejected numeric candidates still stay whole.
	 */
	data class Match(val start: Int, val end: Int, val chinese: Boolean, val value: Value?, val left: Char? = null, val right: Char? = null, val numeric: Boolean = true) {
		/** Read this match, including Latin word separation; null means copy its source unchanged. */
		fun render(chinese: Boolean, spellFrom: Int = 17): String? {
			var spoken = value?.render(words[if (chinese) 0 else 1], spellFrom) ?: return null
			if (left != null && asciiLetter(left.code) && spoken.firstOrNull()?.let { asciiLetter(it.code) } == true) spoken = " " + spoken
			if (right != null && asciiLetter(right.code) && spoken.lastOrNull()?.let { asciiLetter(it.code) } == true) spoken += " "
			return spoken
		}
	}

	/**
	 * Find ordered ranges for custom voice routing. Ordinary integers are omitted for the host
	 * to handle in the gaps. Use [normalize] to apply the built-in integer spelling threshold.
	 */
	fun find(text: String, currencies: Map<String, String> = emptyMap()): List<Match> = scan(text, currencies, false)

	/**
	 * Normalize a complete string. True selects Mandarin; false selects US English.
	 * Keeps short ordinary integers and unsupported Unicode forms, matching Python with
	 * preserve_integers=True and preserve_unicode_numbers=True. Currency symbols need explicit mappings.
	 */
	fun normalize(text: String, chinese: Boolean, spellFrom: Int = 17, currencies: Map<String, String> = emptyMap()): String = buildString {
		var cursor = 0
		for (match in scan(text, currencies, true)) {
			append(text, cursor, match.start)
			append(match.render(chinese, spellFrom) ?: text.substring(match.start, match.end))
			cursor = match.end
		}
		append(text, cursor, text.length)
	}

	private fun scan(text: String, currencies: Map<String, String>, includeIntegers: Boolean): List<Match> {
		if (text.codePoints().noneMatch { Character.isDigit(it) }) return emptyList()
		val contexts = HashMap<Pattern, Matcher>()
		fun at(pattern: Pattern, start: Int): Int? {
			// Reject impossible numeric suffixes before ART rebinds the full input for region().
			if (pattern == scaleSuffix || pattern == meridiemTail) {
				var next = start
				while (next < text.length && (text[next].isWhitespace() || text[next] == '\u0085')) next++
				val first = text.getOrNull(next) ?: return null
				if (!first.isLetter()) return null
			}
			if (pattern == dataUnit && (start == text.length || !text[start].isLetter())) return null
			val context = contexts.getOrPut(pattern) { pattern.matcher(text).useTransparentBounds(true).useAnchoringBounds(false) }
			context.region(start, text.length)
			return if (context.lookingAt()) context.end() else null
		}
		val result = ArrayList<Match>()
		val matcher = tokens.matcher(text)
		fun nextCandidate(from: Int): Int {
			var offset = from
			while (offset < text.length) {
				val cp = text.codePointAt(offset)
				if (tokenCandidate(cp)) return offset
				offset += Character.charCount(cp)
			}
			return text.length
		}
		var quantityProtectedUntil = 0
		var versionProtectedUntil = 0
		var search = nextCandidate(0)
		while (search < text.length && matcher.find(search)) {
			val start = matcher.start()
			val end = matcher.end()
			// Named-group lookup crosses JNI on Android; generated indices preserve the same capture layout.
			val kind = TextGrammar.groups.first { matcher.start(it.second) >= 0 }.first.let { if (it == "unicodenumber") "number" else it }
			if (kind == "space" || kind == "newline" || kind == "plain") {
				search = nextCandidate(matcher.end())
				continue
			}
			val raw = matcher.group()
			if (kind == "protected") {
				if (start < quantityProtectedUntil) {
					val slash = slashNumeric.matcher(raw)
					if (slash.matches()) at(quantityTail, end - (slash.group("pending")?.length ?: 0))?.let {
						quantityProtectedUntil = maxOf(quantityProtectedUntil, it)
					}
				}
				result.add(Match(start, end, false, null, numeric = false))
				search = nextCandidate(end)
				continue
			}
			val inQuantityChain = start < quantityProtectedUntil
			val inVersionChain = start < versionProtectedUntil
			val numeric = kind in listOf("integer", "number", "percent", "temperature")
			val tail = if (kind in listOf("percent", "temperature", "time", "duration") || inQuantityChain && numeric)
				at(quantityTail, end) else null
			if (tail != null) quantityProtectedUntil = maxOf(quantityProtectedUntil, tail)
			var value = if (inQuantityChain || inVersionChain) null else if (kind == "integer") NumberValue(raw)
				else parse(kind, raw, context(text, start), currencies)
			val left = before(text, start)
			val right = after(text, end)
			var boundary = start
			while (boundary > 0 && horizontal(text.codePointBefore(boundary))) boundary -= Character.charCount(text.codePointBefore(boundary))
			val preceding = before(text, boundary)
			if (kind == "money" && at(moneyTail, end) != null) value = null
			if (value is NumberValue || value is VersionValue) {
				val versionPrefix = value is VersionValue && contains("vV", left) &&
					(start == 1 || !((asciiLetter(before(text, start - 1)) || before(text, start - 1) in 48..57) || before(text, start - 1) == 95))
				val unitEnd = at(dataUnit, end)
				val data = value is NumberValue && !contains("/\\", left) && unitEnd != null && text.substring(end, unitEnd).all { it.code < 128 }
				if ((asciiLetter(left) || left == 95) && !versionPrefix || (asciiLetter(right) || right == 95) && !data) value = null
				else if (contains(".．/\\@%％‰$¥￥€£", left) || contains("@%％‰", right)) value = null
				else if (contains(",:：", left) && start > 1 && Character.isDigit(before(text, start - 1))) value = null
				else if (value is NumberValue && (at(scaleSuffix, end) != null || at(meridiemTail, end) != null)) value = null
			} else if (value != null && kind != "money" && (asciiLetter(left) || left == 95 || asciiLetter(right) || right == 95)) value = null
			if ((value is TimeValue || value is DurationValue || value is RatioValue || value is DateTimeValue) &&
				(tail != null || at(semanticTail, end) != null || contains(".．/\\@", left))) value = null
			if ((value is TimeValue || value is DurationValue) && contains("-+－＋−–—~～", preceding)) value = null
			if (value is VersionValue || inVersionChain) at(versionTail, end)?.let {
				versionProtectedUntil = maxOf(versionProtectedUntil, it)
				value = null
			}
			if (value is VersionValue) {
				if (contains("-+－＋−–—~～", preceding) && !(preceding == 45 && boundary == start && boundary > 1 &&
					(asciiLetter(before(text, boundary - 1)) || before(text, boundary - 1) in 48..57) && !dottedVersionBefore(text, boundary - 1))) value = null
				else {
					var label = start
					while (label > 0 && text[label - 1] in " :：") label--
					if (label > 0 && text[label - 1] in "vV" && (label == 1 ||
						!(asciiLetter(before(text, label - 1)) || before(text, label - 1) in 48..57 || before(text, label - 1) == 95))) {
						var vBoundary = label - 1
						while (vBoundary > 0 && horizontal(text.codePointBefore(vBoundary))) vBoundary -= Character.charCount(text.codePointBefore(vBoundary))
						if (contains("-+－＋−–—~～", before(text, vBoundary)) && dottedVersionBefore(text, vBoundary - 1)) value = null
					}
				}
			}
			if ((value is DateValue || value is DateTimeValue) && (contains("-+－＋−–—:=#", left) ||
				contains("/\\:：-+－＋−–—=#", right) || right == 46 && end + 1 < text.length && word(after(text, end + 1)))) value = null
			if (value is QuantityValue && (tail != null || contains("+-－−＋–—~～/／", preceding))) value = null
			if (value != null && value !is NumberValue && value !is VersionValue &&
				(contains("@%％‰/\\", left) || contains("@%％‰\\", right))) value = null
			val temperatureSign = kind == "temperature" && word(left) && !Character.isDigit(left) &&
				!contains("_+＋-－−%％‰℃℉", left) && !(left == '度'.code && start > 1 && Character.isDigit(before(text, start - 1)))
			if (raw.first() in "+＋-－−" && ((word(left) || contains("_+＋-－−%％‰℃℉", left)) && !temperatureSign ||
				contains("%％‰℃℉", preceding))) value = null
			// Match the hosts' conservative Unicode-number policy; monetary widths have an explicit grammar.
			if (kind != "money" && (raw.codePoints().anyMatch { Character.isDigit(it) && it !in 48..57 } || raw.any { it in "．，／－＋−–—" })) value = null
			// Ordinary integers remain the host's digit-threshold fallback.
			if (!includeIntegers && value is NumberValue && '.' !in value.raw) {
				search = nextCandidate(end)
				continue
			}
			result.add(Match(start, end, raw.any { it in '\u3400'..'\u9fff' }, value, text.getOrNull(start - 1), text.getOrNull(end)))
			search = nextCandidate(end)
		}
		return result
	}

	private fun version(raw: String, explicit: Boolean = false): VersionValue? {
		val parts = raw.split('.')
		if (parts.size < (if (explicit) 2 else 3) || parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } }) return null
		if (!explicit && parts.size == 4 && parts.all { it.length <= 3 && it.toInt() <= 255 }) return null
		return VersionValue(parts)
	}

	private fun parse(kind: String, original: String, preceding: String, currencies: Map<String, String>): Value? {
		val raw = Money.ascii(original)
		if (kind in listOf("number", "date") && '.' in raw && versionContext.containsMatchIn(preceding)) return version(raw, true)
		if (kind == "number") return if (numberPattern.matches(raw)) NumberValue(raw) else version(raw)
		if (kind == "money") return Money.parse(original, currencies)
		if (kind == "date") return if ('.' in raw) version(raw) else date(raw, preceding)
		if (kind == "datetime") {
			val pieces = raw.split('T', 't')
			if (pieces.size != 2 || pieces[1].any { it in "aApP" }) return null
			val date = date(pieces[0], preceding) ?: return null
			val time = clock(pieces[1], false) as? TimeValue ?: return null
			return DateTimeValue(date, time)
		}
		if (kind in listOf("time", "duration", "timerange", "ratio")) {
			if (ratioContext.containsMatchIn(preceding) && ratioPattern.matches(raw)) {
				val parts = raw.split(':').map { it.trim() }
				if (parts.any { it.length > 4300 }) return null
				return RatioValue(parts[0].trimStart('0').ifEmpty { "0" }, parts[1].trimStart('0').ifEmpty { "0" })
			}
			if (kind != "time" || '-' in raw) return null
			val value = clock(raw, durationContext.containsMatchIn(preceding))
			if (value is TimeValue && value.meridiem == null && raw.none { it in "点點时時" }) return null
			return value
		}
		if (kind == "percent" || kind == "temperature") {
			val number = raw.dropLast(1).trimEnd()
			if (!numberPattern.matches(number)) return null
			return QuantityValue(number, raw.takeLast(1))
		}
		return null
	}

	private fun date(raw: String, preceding: String): DateValue? {
		if (versionContext.containsMatchIn(preceding)) return null
		val labeled = raw.any { it in "年月" }
		if (!labeled && raw.filter { it in "-/" }.toSet().size != 1) return null
		var parts = raw.trimEnd('年', '月', '日', '号', '號').split(dateSeparators)
		if (parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } }) return null
		if (labeled) {
			if (parts.size !in 2..3 || parts.takeLast(2).any { it.length > 2 }) return null
			val numbers = parts.map { it.toIntOrNull() ?: return null }
			val year = if ('年' in raw) numbers.first() else null
			if (year != null && (year !in 1..9999 || numbers.size != 3)) return null
			if (year == null && numbers.size != 2) return null
			return validatedDate(year, numbers[numbers.size - 2], numbers.last())
		}
		if (parts.size != 3) return null
		if (parts[0].length != 4) {
			val first = parts[0].toIntOrNull() ?: return null
			val second = parts[1].toIntOrNull() ?: return null
			parts = when { first > 12 -> listOf(parts[2], parts[1], parts[0])
				second > 12 || first == second -> listOf(parts[2], parts[0], parts[1])
				else -> return null }
		}
		if (parts[0].startsWith('0') || parts[0].length != 4 || parts.drop(1).any { it.length > 2 }) return null
		return validatedDate(parts[0].toInt(), parts[1].toInt(), parts[2].toInt())
	}

	private fun validatedDate(year: Int?, month: Int, day: Int): DateValue? = try {
		LocalDate.of(year ?: 2000, month, day)
		DateValue(year, month, day)
	} catch (_: DateTimeException) { null }

	private fun clock(original: String, durationContext: Boolean): Value? {
		var raw = original
		var duration = durationContext
		if (raw.any { it in "点點时時" }) {
			if (':' in raw) return null
			duration = duration && raw.none { it in "点點" }
			var parts = raw.trimEnd('分', '秒').split(clockSeparators)
			if (parts.size !in 2..3) return null
			if (duration && parts.size == 2) parts = parts + "00"
			raw = parts.joinToString(":") { it.substringBefore('.').padStart(2, '0') + if ('.' in it) "." + it.substringAfter('.') else "" }
		}
		val groups = clockPattern.matchEntire(raw)?.groupValues ?: return null
		val hour = groups[1].toIntOrNull() ?: return null
		val minute = groups[2].ifEmpty { "0" }.toInt()
		val seconds = groups[3].takeIf { it.isNotEmpty() }
		val meridiem = groups[4].takeIf { it.isNotEmpty() }?.lowercase(Locale.ROOT)?.plus("m")
		val zone = groups[5].takeIf { it.isNotEmpty() }
		if (':' !in raw && meridiem == null) return null
		if (seconds != null && seconds.substringBefore('.').toInt() > 59) return null
		if (duration) {
			if (meridiem != null || zone != null) return null
			if (seconds != null && minute > 59) return null
			return if (seconds == null) DurationValue(null, hour.toString(), minute.toString())
				else DurationValue(hour.toString(), minute.toString(), seconds)
		}
		if (groups[1].length > 2 || hour !in 0..24 || minute !in 0..59 ||
			hour == 24 && (minute != 0 || seconds != null && seconds.any { it != '0' && it != '.' }) ||
			meridiem != null && hour !in 1..12) return null
		var offset: Int? = null
		if (zone != null) {
			offset = 0
			if (!zone.equals("z", true)) {
				val h = zone.substring(1, 3).toInt()
				val m = zone.substring(4).toInt()
				if (m > 59 || h * 60 + m > 840) return null
				offset = (h * 60 + m) * if (zone[0] == '-') -1 else 1
			}
		}
		return TimeValue(hour, minute, seconds, meridiem, offset)
	}
}
