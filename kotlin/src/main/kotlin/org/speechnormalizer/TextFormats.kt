package org.speechnormalizer

import java.math.BigDecimal
import java.time.DateTimeException
import java.time.LocalDate
import java.util.Locale
import java.util.regex.Matcher
import java.util.regex.Pattern

/** Automatic Mandarin/English readings with conservative fallback and UTF-16 source ranges. */
object TextFormats {
	private val tokens by lazy { Pattern.compile(TextGrammar.tokens) }
	private val numberPattern by lazy { Regex(TextGrammar.number) }
	private val percentRangePattern by lazy { Regex(TextGrammar.percentRange) }
	private val numberRangePattern by lazy { Regex(TextGrammar.numberRange) }
	private val ipv4Endpoint by lazy { Regex(TextGrammar.ipv4Endpoint) }
	private val ipv4Uri by lazy { Regex(TextGrammar.ipv4Uri) }
	private val versionContext by lazy { Regex(TextGrammar.versionContext) }
	private val durationContext by lazy { Regex(TextGrammar.durationContext) }
	private val ratioContext by lazy { Regex(TextGrammar.ratioContext) }
	private val clockPattern by lazy { Regex(TextGrammar.time) }
	private val dateSeparators by lazy { Regex("[-/年月日号號]") }
	private val clockSeparators by lazy { Regex("[点點时時分秒]") }
	private val ratioPattern by lazy { Regex("[0-9]+[ \\t]*:[ \\t]*[0-9]+") }
	private val scaleSuffix by lazy { Pattern.compile(TextGrammar.scaleSuffix) }
	private val englishScale by lazy { Pattern.compile(TextGrammar.englishScale) }
	private val percentChainNext by lazy { Pattern.compile(TextGrammar.percentChainNext) }
	private val percentChainUnit by lazy { Pattern.compile(TextGrammar.percentChainUnit) }
	private val rangeTail by lazy { Pattern.compile(TextGrammar.rangeTail) }
	private val semanticTail by lazy { Pattern.compile(TextGrammar.semanticTail) }
	private val versionTail by lazy { Pattern.compile(TextGrammar.versionTail) }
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
	private fun validColonLabel(text: String, start: Int): Boolean {
		var pos = start - 1
		var hasNonHexLetter = false
		while (pos > 0) {
			val cp = text.codePointBefore(pos)
			if (Character.isLetterOrDigit(cp) || contains("_.-", cp)) {
				if (Character.isLetter(cp) && !contains("abcdefABCDEF", cp)) hasNonHexLetter = true
				pos -= Character.charCount(cp)
			} else break
		}
		return hasNonHexLetter && (pos == 0 || text[pos - 1] != ':')
	}
	private fun trailingUriSymbol(cp: Int) = cp >= 0x80 && when (Character.getType(cp)) {
		Character.CONNECTOR_PUNCTUATION.toInt(), Character.DASH_PUNCTUATION.toInt(),
		Character.START_PUNCTUATION.toInt(), Character.END_PUNCTUATION.toInt(),
		Character.INITIAL_QUOTE_PUNCTUATION.toInt(), Character.FINAL_QUOTE_PUNCTUATION.toInt(),
		Character.OTHER_PUNCTUATION.toInt(), Character.MATH_SYMBOL.toInt(),
		Character.CURRENCY_SYMBOL.toInt(), Character.MODIFIER_SYMBOL.toInt(),
		Character.OTHER_SYMBOL.toInt() -> true
		else -> false
	}
	private fun countDiff(raw: String, end: Int, close: Char, open: Char): Int {
		var diff = 0
		for (i in 0 until end) {
			if (raw[i] == close) diff++ else if (raw[i] == open) diff--
		}
		return diff
	}
	private fun trimUriEnd(raw: String, minEnd: Int): Int {
		var end = raw.length
		var unmatchedParen = -1
		var unmatchedBracket = -1
		var unmatchedBrace = -1
		while (end > minEnd) {
			val cp = raw.codePointBefore(end)
			val last = raw[end - 1]
			when (last) {
				')' -> {
					if (unmatchedParen < 0) unmatchedParen = countDiff(raw, end, ')', '(')
					if (unmatchedParen > 0) { unmatchedParen--; end--; continue }
					break
				}
				']' -> {
					if (unmatchedBracket < 0) unmatchedBracket = countDiff(raw, end, ']', '[')
					if (unmatchedBracket > 0) { unmatchedBracket--; end--; continue }
					break
				}
				'}' -> {
					if (unmatchedBrace < 0) unmatchedBrace = countDiff(raw, end, '}', '{')
					if (unmatchedBrace > 0) { unmatchedBrace--; end--; continue }
					break
				}
			}
			if (last in ".,!;:?'" || trailingUriSymbol(cp)) {
				end -= Character.charCount(cp)
				continue
			}
			break
		}
		return end
	}
	private fun mayHaveIpv4Host(text: String, start: Int, end: Int): Boolean {
		if (end - start < 9) return false
		val first = text[start]
		if (first in '0'..'9') {
			val dotLimit = minOf(start + 4, end)
			for (i in start + 1 until dotLimit) {
				val c = text[i]
				if (c == '.') return true
				if (c !in '0'..'9') return false
			}
			return false
		}
		if (!asciiLetter(first.code)) return false
		var i = start + 1
		while (i < end) {
			val c = text[i]
			if (c == ':') break
			if (!(c in 'a'..'z' || c in 'A'..'Z' || c in '0'..'9' || c == '+' || c == '.' || c == '-')) return false
			i++
		}
		if (i + 3 >= end || text[i] != ':' || text[i + 1] != '/' || text[i + 2] != '/') return false
		val authStart = i + 3
		if (text[authStart] in '0'..'9') return true
		for (p in authStart until end) {
			val c = text[p]
			if (c == '/' || c == '?' || c == '#') return false
			if (c == '@') return p + 1 < end && text[p + 1] in '0'..'9'
		}
		return false
	}
	private data class HostMatch(val start: Int, val end: Int, val value: IPv4Value, val protectedEnd: Int)
	private data class SlashOperand(val slashPos: Int, val rhsEnd: Int, val value: NumberValue?, val protectedEnd: Int)
	private data class PlainRange(val firstStart: Int, val firstEnd: Int, val first: NumberValue, val lastStart: Int, val lastEnd: Int, val last: NumberValue)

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
		override fun render(words: NumberWords, spellFrom: Int) = words.normalizedDate(year, month, day)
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
	private data class RangeNumberValue(val raw: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.normalizedNumber(raw, false)
	}
	private data class RatioValue(val left: String, val right: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.ratio(left, right)
	}
	private data class VersionValue(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.version(parts)
	}
	private data class IPv4Value(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.ipv4(parts, spellFrom)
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
		/** True when [value] is an ordinary number rather than a semantic format or rejected span. */
		val plainNumber: Boolean get() = value is NumberValue
		/** Read this match, including Latin word separation; null means copy its source unchanged. */
		fun render(chinese: Boolean, spellFrom: Int = 17): String? =
			renderWith(words[if (chinese) 0 else 1], spellFrom)
		/** Read this match with an optional callback for spelled ASCII digit sequences. */
		fun render(chinese: Boolean, spellFrom: Int = 17, spellDigits: ((String) -> String)?): String? {
			if (value == null) return null
			val numberWords = if (spellDigits == null) words[if (chinese) 0 else 1] else NumberWords(chinese, spellDigits)
			return renderWith(numberWords, spellFrom)
		}
		internal fun renderWith(numberWords: NumberWords, spellFrom: Int): String? {
			var spoken = value?.render(numberWords, spellFrom) ?: return null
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
	fun normalize(text: String, chinese: Boolean, spellFrom: Int = 17, currencies: Map<String, String> = emptyMap()): String =
		normalize(text, chinese, spellFrom, currencies, null)

	/**
	 * Normalize a complete string with an optional callback for spelled ASCII digit sequences.
	 * Passing null matches the default wording of [normalize].
	 */
	fun normalize(
		text: String,
		chinese: Boolean,
		spellFrom: Int = 17,
		currencies: Map<String, String> = emptyMap(),
		spellDigits: ((String) -> String)?,
	): String {
		val matches = scan(text, currencies, true)
		if (matches.isEmpty()) return text
		val numberWords = if (spellDigits == null) words[if (chinese) 0 else 1] else NumberWords(chinese, spellDigits)
		return buildString {
			var cursor = 0
			for (match in matches) {
				append(text, cursor, match.start)
				append(match.renderWith(numberWords, spellFrom) ?: text.substring(match.start, match.end))
				cursor = match.end
			}
			append(text, cursor, text.length)
		}
	}

	internal fun quantityTailEnd(text: String, start: Int): Int? {
		var pos = start
		var afterUnit = start
		while (pos < text.length && horizontal(text.codePointAt(pos))) {
			pos += Character.charCount(text.codePointAt(pos))
		}
		if (pos < text.length && text[pos] in "%％‰°℃℉") {
			pos++
			afterUnit = pos
		} else {
			pos = start
		}
		if (pos >= text.length) return null
		val ch = text[pos]
		if (ch in "\\@#") return pos + 1
		if (ch in ".．") {
			var p = pos + 1
			if (p < text.length && text[p] in ".．") p++
			if (p < text.length && Character.isDigit(text.codePointAt(p))) return p + Character.charCount(text.codePointAt(p))
		}
		var op = afterUnit
		while (op < text.length && horizontal(text.codePointAt(op))) {
			op += Character.charCount(text.codePointAt(op))
		}
		if (op >= text.length || text[op] !in "/／+＋-－−–—~～") return null
		var p = op + 1
		while (true) {
			while (p < text.length && horizontal(text.codePointAt(p))) p += Character.charCount(text.codePointAt(p))
			if (p < text.length && text[p] in "+＋-－−–—") p++ else break
		}
		if (p < text.length && text[p] in ".．") p++
		if (p < text.length && Character.isDigit(text.codePointAt(p))) return p + Character.charCount(text.codePointAt(p))
		return null
	}

	private fun scan(text: String, currencies: Map<String, String>, includeIntegers: Boolean): List<Match> {
		if (text.codePoints().noneMatch { Character.isDigit(it) }) return emptyList()
		val checkSlash = '/' in text
		val contexts = HashMap<Pattern, Matcher>()
		val matcher = tokens.matcher(text)
		fun at(pattern: Pattern, start: Int): Int? {
			// Reject impossible numeric suffixes before ART rebinds the full input for region().
			if (pattern == scaleSuffix || pattern == meridiemTail) {
				var next = start
				while (next < text.length && (text[next].isWhitespace() || text[next] == '\u0085')) next++
				val first = text.getOrNull(next) ?: return null
				if (!first.isLetter()) return null
			}
			if (pattern == englishScale) {
				var next = start
				while (next < text.length && horizontal(text.codePointAt(next))) next += Character.charCount(text.codePointAt(next))
				val first = text.getOrNull(next) ?: return null
				if (!asciiLetter(first.code)) return null
			}
			if (pattern == dataUnit && (start == text.length || !text[start].isLetter())) return null
			val context = contexts.getOrPut(pattern) { pattern.matcher(text).useTransparentBounds(true).useAnchoringBounds(false) }
			context.region(start, text.length)
			return if (context.lookingAt()) context.end() else null
		}
		fun hasRangeSepAhead(start: Int): Boolean {
			var pos = start
			while (pos < text.length && horizontal(text.codePointAt(pos))) pos += Character.charCount(text.codePointAt(pos))
			return pos < text.length && text[pos] in "-－−–—~～"
		}
		fun slashOperand(end: Int): SlashOperand? {
			var slashPos = end
			while (slashPos < text.length && horizontal(text.codePointAt(slashPos))) {
				slashPos += Character.charCount(text.codePointAt(slashPos))
			}
			if (slashPos >= text.length || text[slashPos] != '/' ||
				slashPos + 1 >= text.length || !Character.isDigit(text.codePointAt(slashPos + 1))) return null
			val rhsStart = slashPos + 1
			if (!matcher.find(rhsStart)) return SlashOperand(slashPos, rhsStart, null, rhsStart)
			val rhsMatchStart = matcher.start()
			val rhsEnd = matcher.end()
			val rhsKind = TextGrammar.groups.first { matcher.start(it.second) >= 0 }.first.let { if (it == "unicodenumber") "number" else it }
			val rhsRight = after(text, rhsEnd)
			var nextPos = rhsEnd
			while (nextPos < text.length && horizontal(text.codePointAt(nextPos))) {
				nextPos += Character.charCount(text.codePointAt(nextPos))
			}
			val nextCp = after(text, nextPos)
			val slashTail = if (rhsRight >= 0 && (!horizontal(rhsRight) || contains("-－−–—~～", nextCp)))
				quantityTailEnd(text, rhsEnd) else null
			var rhsValue: NumberValue? = null
			if (rhsMatchStart == rhsStart && (rhsKind == "integer" || rhsKind == "number") &&
				!contains("/／\\", rhsRight) &&
				!(contains(".．", rhsRight) && rhsEnd + 1 < text.length &&
					(word(after(text, rhsEnd + 1)) || contains("_.．", after(text, rhsEnd + 1)))) &&
				slashTail == null) {
				val rhsRaw = matcher.group()
				if (!unsupportedUnicode(rhsRaw) && (rhsKind == "integer" || numberPattern.matches(rhsRaw))) {
					val unitEnd = at(dataUnit, rhsEnd)
					val data = unitEnd != null && text.substring(rhsEnd, unitEnd).all { it.code < 128 }
					if (!((asciiLetter(rhsRight) || rhsRight == 95) && !data) &&
						!contains("@%％‰", rhsRight) &&
						at(scaleSuffix, rhsEnd) == null && at(meridiemTail, rhsEnd) == null) {
						rhsValue = NumberValue(rhsRaw)
					}
				}
			}
			return if (rhsValue != null) SlashOperand(slashPos, rhsEnd, rhsValue, rhsEnd)
				else SlashOperand(slashPos, rhsEnd, null, slashTail ?: rhsEnd)
		}
		val result = ArrayList<Match>()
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
		var percentChainCheckedUntil = 0
		var search = nextCandidate(0)
		while (search < text.length && matcher.find(search)) {
			val start = matcher.start()
			var end = matcher.end()
			// Named-group lookup crosses JNI on Android; generated indices preserve the same capture layout.
			var kind = TextGrammar.groups.first { matcher.start(it.second) >= 0 }.first.let { if (it == "unicodenumber") "number" else it }
			if (kind == "space" || kind == "newline" || kind == "plain") {
				search = nextCandidate(matcher.end())
				continue
			}
			if (kind == "protected") {
				if (start < quantityProtectedUntil) {
					val slash = slashNumeric.matcher(text.substring(start, end))
					if (slash.matches()) quantityTailEnd(text, end - (slash.group("pending")?.length ?: 0))?.let {
						quantityProtectedUntil = maxOf(quantityProtectedUntil, it)
					}
				} else if (start >= versionProtectedUntil && mayHaveIpv4Host(text, start, end)) {
					val host = ipv4Host(text.substring(start, end))
					if (host != null && (host.start > 0 || run {
						val left = before(text, start)
						val right = after(text, end)
						!contains("%％‰\$¥￥€£", left) && !contains("%％‰", right) &&
							(left != ':'.code || validColonLabel(text, start)) &&
							!versionContext.containsMatchIn(context(text, start))
					})) {
						val hostStart = start + host.start
						val hostEnd = start + host.end
						if (host.start > 0) result.add(Match(start, hostStart, false, null, numeric = false))
						result.add(Match(hostStart, hostEnd, false, host.value, text.getOrNull(hostStart - 1), text.getOrNull(hostEnd)))
						if (host.end < host.protectedEnd) result.add(Match(hostEnd, start + host.protectedEnd, false, null, numeric = false))
						search = nextCandidate(end)
						continue
					}
				}
				result.add(Match(start, end, false, null, numeric = false))
				search = nextCandidate(end)
				continue
			}
			var raw = matcher.group()
			val inQuantityChain = start < quantityProtectedUntil
			val inVersionChain = start < versionProtectedUntil
			var inProtectedRange = inQuantityChain || inVersionChain
			if (!inProtectedRange && kind == "numberrange" && '.' in raw && '-' in raw &&
				versionContext.containsMatchIn(context(text, start))) {
				val parts = numberRangePattern.matchEntire(raw)
				if (parts != null && parts.groupValues[2] == "-" && '.' in parts.groupValues[1] &&
					'.' !in parts.groupValues[3] && '．' !in parts.groupValues[3] && version(parts.groupValues[1], true) != null) {
					// Version suffixes resume at the hyphen under the ordinary number policy.
					raw = parts.groupValues[1]
					end = start + raw.length
					kind = "number"
				}
			}
			val tail = when (kind) {
				"percent", "percentrange", "temperature", "time", "duration", "numberrange" -> quantityTailEnd(text, end)
				"integer", "number" -> if (inQuantityChain) quantityTailEnd(text, end) else null
				else -> null
			}
			if (tail != null) quantityProtectedUntil = maxOf(quantityProtectedUntil, tail)
			val trailingRange = if (kind == "numberrange" && end < text.length && text[end] in ":：点點时時年月")
				at(rangeTail, end) else null
			if (trailingRange != null) quantityProtectedUntil = maxOf(quantityProtectedUntil, trailingRange)
			if (!inProtectedRange && kind == "number" && end >= percentChainCheckedUntil && hasRangeSepAhead(end)) {
				var cursor = end
				var steps = 0
				while (true) {
					val nextEnd = at(percentChainNext, cursor) ?: break
					cursor = nextEnd
					steps++
				}
				if (cursor > percentChainCheckedUntil) percentChainCheckedUntil = cursor
				if (steps > 0) {
					val unitEnd = at(percentChainUnit, cursor)
					if (unitEnd != null) {
						quantityProtectedUntil = maxOf(quantityProtectedUntil, unitEnd)
						inProtectedRange = true
					}
				}
			}
			val beforeText = if (kind != "integer" && !inProtectedRange) context(text, start) else ""
			var value = if (inProtectedRange) null else if (kind == "integer") NumberValue(raw)
				else parse(kind, raw, beforeText, currencies)
			val left = before(text, start)
			val right = after(text, end)
			var boundary = start
			val preceding = if (kind == "integer") -1 else {
				while (boundary > 0 && horizontal(text.codePointBefore(boundary))) boundary -= Character.charCount(text.codePointBefore(boundary))
				before(text, boundary)
			}
			var afterBoundary = end
			val following = if (kind == "numberrange" || kind == "percentrange" || kind == "temperature" && raw.endsWith('°')) {
				while (afterBoundary < text.length && horizontal(text.codePointAt(afterBoundary))) afterBoundary += Character.charCount(text.codePointAt(afterBoundary))
				after(text, afterBoundary)
			} else -1
			val pendingRange = if (contains("-－−–—~～", following)) {
				var tailStart = afterBoundary + 1
				while (tailStart < text.length && horizontal(text.codePointAt(tailStart))) tailStart += Character.charCount(text.codePointAt(tailStart))
				tailStart == text.length || contains(")]}）］｝】〉》」』，。；！？,;!?", after(text, tailStart)) ||
					following != '—'.code && contains("\n\r\u000b\u000c\u001c\u001d\u001e\u0085\u2028\u2029", after(text, tailStart))
			} else false
			if (kind == "money" && at(moneyTail, end) != null) value = null
			var rangeBoundaryOk = false
			if (value is NumberValue || value is VersionValue || value is IPv4Value) {
				val versionPrefix = value is VersionValue && contains("vV", left) &&
					(start == 1 || !((asciiLetter(before(text, start - 1)) || before(text, start - 1) in 48..57) || before(text, start - 1) == 95))
				val unitEnd = at(dataUnit, end)
				val data = value is NumberValue && !contains("/\\", left) && unitEnd != null && text.substring(end, unitEnd).all { it.code < 128 }
				if ((asciiLetter(left) || left == 95) && !versionPrefix || (asciiLetter(right) || right == 95) && !data) value = null
				else if (contains(".．/\\@%％‰$¥￥€£", left) || contains("@%％‰", right)) value = null
				else if (contains(",:：", left) && start > 1 && Character.isDigit(before(text, start - 1))) value = null
				else if (value is NumberValue && (at(scaleSuffix, end) != null || at(meridiemTail, end) != null)) value = null
			} else if (kind == "numberrange") {
				val unitEnd = at(dataUnit, end)
				val data = !contains("/\\", left) && unitEnd != null && text.substring(end, unitEnd).all { it.code < 128 }
				rangeBoundaryOk = !(asciiLetter(left) || left == 95 || (asciiLetter(right) || right == 95) && !data ||
					contains(".．/\\@%％‰$¥￥€£°℃℉", left) || contains("@%％‰\\°℃℉-－−–~～", right) ||
					contains(".．", right) && end + 1 < text.length && (word(after(text, end + 1)) || after(text, end + 1) == 95) ||
					trailingRange != null ||
					contains(",:：", left) && start > 1 && Character.isDigit(before(text, start - 1)) ||
					tail != null || contains("+-－−＋–—~～/／*×÷=", preceding) || contains("=×÷*%％‰°℃℉", following) ||
					pendingRange ||
					at(scaleSuffix, end) != null || at(englishScale, end) != null || at(meridiemTail, end) != null)
				if (value != null && !rangeBoundaryOk) value = null
			} else if (value != null && kind != "money" && (asciiLetter(left) || left == 95 || asciiLetter(right) || right == 95)) value = null
			if (kind == "percentrange" && value != null && (
				tail != null || contains("+-－−＋–—~～/／*×÷=", preceding) || contains("=×÷*", following) ||
				(pendingRange) ||
				contains(".．$¥￥€£", left) || contains("°℃℉-－−–~～", right) ||
				(contains(",:：", left) && start > 1 && Character.isDigit(before(text, start - 1)))
			)) value = null
			if ((value is TimeValue || value is DurationValue || value is RatioValue || value is DateTimeValue) &&
				(tail != null || at(semanticTail, end) != null || contains(".．/\\@", left))) value = null
			if ((value is TimeValue || value is DurationValue) && contains("-+－＋−–—~～", preceding)) value = null
			if (value is VersionValue || value is IPv4Value || inVersionChain) at(versionTail, end)?.let {
				versionProtectedUntil = maxOf(versionProtectedUntil, it)
				value = null
			}
			if (value is VersionValue || value is IPv4Value) {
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
				if (value is IPv4Value && (contains("-+－＋−–—~～／", left) ||
					left == ':'.code && !validColonLabel(text, start) ||
					contains("-+－＋−–—~～_:：/／\\", right) ||
					contains(".．", right) && end + 1 < text.length && (word(after(text, end + 1)) || contains("_.．", after(text, end + 1))))) value = null
			}
			if ((value is DateValue || value is DateTimeValue) && (contains("-+－＋−–—:=#", left) ||
				contains("/\\:：-+－＋−–—=#", right) || right == 46 && end + 1 < text.length && word(after(text, end + 1)))) value = null
			if (value is QuantityValue && (tail != null || contains("+-－−＋–—~～/／", preceding) || contains("°℃℉", left))) value = null
			if (value != null && value !is NumberValue && value !is VersionValue && value !is IPv4Value &&
				(contains("@%％‰/\\", left) || contains("@%％‰\\", right))) value = null
			// A separated unit symbol is ambiguous; a following word is ordinary prose.
			if (kind == "temperature" && raw.endsWith('°') && (contains("*×÷^=°", preceding) ||
				word(preceding) && !Character.isLetter(preceding) ||
				following in 65..90 && !after(text, afterBoundary + 1).let { asciiLetter(it) || it in 48..57 || it == 95 } ||
				following == 95 || word(following) && !Character.isLetter(following) ||
				contains("/／\\%％‰°℃℉+＋-－−–—~～*×÷^=", following))) value = null
			val temperatureSign = kind == "temperature" && Character.isLetter(left) && !(left == '度'.code && start > 1 && Character.isDigit(before(text, start - 1)))
			if (raw.first() in "+＋-－−" && ((word(left) || contains("_+＋-－−%％‰°℃℉", left)) && !temperatureSign ||
				contains("%％‰°℃℉", preceding))) value = null
			// Match the hosts' conservative Unicode-number policy; monetary widths have an explicit grammar.
			if (value != null) {
				if (kind == "percentrange") {
					val parts = percentRangePattern.matchEntire(raw)
					val firstUnit = parts?.groups?.get(2)?.value?.trim { horizontal(it.code) }
					val lastUnit = parts?.groupValues?.get(5)?.trim { horizontal(it.code) }
					if (parts == null || unsupportedUnicode(parts.groupValues[1]) || unsupportedUnicode(parts.groupValues[4]) ||
						(firstUnit != null && firstUnit != lastUnit)) value = null
				} else if (kind == "numberrange") {
					val parts = numberRangePattern.matchEntire(raw)
					if (parts == null || unsupportedUnicode(parts.groupValues[1]) || unsupportedUnicode(parts.groupValues[3])) value = null
				} else if (kind != "money" && unsupportedUnicode(raw)) value = null
			}
			if (!inProtectedRange && kind == "numberrange" && value == null &&
				rangeBoundaryOk && !contains("/／", right)) {
				val plainPair = rangePlainNumbers(raw, start, beforeText, left, preceding)
				if (plainPair != null) {
					if (includeIntegers || '.' in plainPair.first.raw) {
						result.add(Match(plainPair.firstStart, plainPair.firstEnd, false, plainPair.first,
							text.getOrNull(plainPair.firstStart - 1), text.getOrNull(plainPair.firstEnd)))
					}
					if (includeIntegers || '.' in plainPair.last.raw) {
						result.add(Match(plainPair.lastStart, plainPair.lastEnd, false, plainPair.last,
							text.getOrNull(plainPair.lastStart - 1), text.getOrNull(plainPair.lastEnd)))
					}
					search = nextCandidate(end)
					continue
				}
			}
			if (checkSlash && value is NumberValue && end < text.length &&
				(text[end] == '/' || horizontal(text.codePointAt(end)))) {
				val slash = slashOperand(end)
				if (slash != null) {
					if (slash.value != null) {
						if (includeIntegers || '.' in value.raw) {
							result.add(Match(start, end, false, value, text.getOrNull(start - 1), text.getOrNull(end)))
						}
						if (includeIntegers || '.' in slash.value.raw) {
							result.add(Match(slash.slashPos + 1, slash.rhsEnd, false, slash.value, text.getOrNull(slash.slashPos), text.getOrNull(slash.rhsEnd)))
						}
						search = nextCandidate(slash.rhsEnd)
						continue
					}
					if (slash.slashPos == end) {
						value = null
						quantityProtectedUntil = maxOf(quantityProtectedUntil, slash.protectedEnd)
					}
				}
			}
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

	private fun rangePlainNumbers(raw: String, start: Int, beforeText: String, left: Int, preceding: Int): PlainRange? {
		val match = numberRangePattern.matchEntire(raw) ?: return null
		val firstGroup = match.groups[1] ?: return null
		val sepRaw = match.groupValues[2]
		val lastGroup = match.groups[3] ?: return null
		val firstRaw = firstGroup.value
		val lastRaw = lastGroup.value
		if (unsupportedUnicode(firstRaw) || unsupportedUnicode(lastRaw)) return null
		val first = rangeEndpoint(firstRaw) ?: return null
		val last = rangeEndpoint(lastRaw) ?: return null
		if (('.' in first || '.' in last) && versionContext.containsMatchIn(beforeText)) return null
		val sep = sepRaw.trim { horizontal(it.code) }
		if (sep !in listOf("-", "–", "—", "~", "～")) return null
		if (firstRaw.first() in "+＋-－−" && (word(left) || contains("_+＋-－−%％‰°℃℉", left) || contains("%％‰°℃℉", preceding))) return null
		if (lastRaw.first() in "+＋-－−" && (sepRaw.isEmpty() || !horizontal(sepRaw.codePointBefore(sepRaw.length)))) return null
		return PlainRange(
			start + firstGroup.range.first, start + firstGroup.range.last + 1, NumberValue(first),
			start + lastGroup.range.first, start + lastGroup.range.last + 1, NumberValue(last),
		)
	}

	private fun unsupportedUnicode(raw: String): Boolean {
		var index = 0
		while (index < raw.length) {
			val cp = raw.codePointAt(index)
			if (cp >= 128 && (Character.isDigit(cp) || contains("．，／－＋−–—", cp))) return true
			index += Character.charCount(cp)
		}
		return false
	}

	private fun validRangeSeparator(sepRaw: String, first: String, last: String): Boolean {
		val sep = sepRaw.trim { horizontal(it.code) }
		if (sep == "-") return sepRaw == "-" && first.first() !in "+-" && last.first() !in "+-"
		return sep in listOf("–", "—", "~", "～")
	}

	private fun rangeEndpoint(raw: String): String? {
		val text = Money.ascii(raw)
		if (text.length > 4300 || !numberPattern.matches(text)) return null
		val whole = text.removePrefix("-").removePrefix("+").substringBefore('.').replace(",", "")
		if (whole.length > 1 && whole.startsWith('0')) return null
		return text
	}

	private fun validRangeOrder(sepRaw: String, first: String, last: String): Boolean {
		val cmp = BigDecimal(first.replace(",", "")).compareTo(BigDecimal(last.replace(",", "")))
		return if (sepRaw == "-") cmp < 0 else cmp != 0
	}

	private fun parsePercentRange(raw: String): RangeValue? {
		val match = percentRangePattern.matchEntire(raw) ?: return null
		val first = rangeEndpoint(match.groupValues[1]) ?: return null
		val firstUnitRaw = match.groups[2]?.value
		val sepRaw = match.groupValues[3]
		val last = rangeEndpoint(match.groupValues[4]) ?: return null
		val lastUnitRaw = match.groupValues[5]
		if (!validRangeSeparator(sepRaw, first, last)) return null
		val lastUnit = Money.ascii(lastUnitRaw.trim { horizontal(it.code) })
		if (firstUnitRaw != null && Money.ascii(firstUnitRaw.trim { horizontal(it.code) }) != lastUnit) return null
		if (!validRangeOrder(sepRaw, first, last)) return null
		return RangeValue(QuantityValue(first, lastUnit), QuantityValue(last, lastUnit))
	}

	private fun parseNumberRange(raw: String, preceding: String): RangeValue? {
		val match = numberRangePattern.matchEntire(raw) ?: return null
		val first = rangeEndpoint(match.groupValues[1]) ?: return null
		val sepRaw = match.groupValues[2]
		val last = rangeEndpoint(match.groupValues[3]) ?: return null
		if (!validRangeSeparator(sepRaw, first, last)) return null
		if (('.' in first || '.' in last) && versionContext.containsMatchIn(preceding)) return null
		if (!validRangeOrder(sepRaw, first, last)) return null
		return RangeValue(RangeNumberValue(first), RangeNumberValue(last))
	}

	private fun ipv4(raw: String): IPv4Value? {
		if (raw.length !in 7..15 || raw.count { it == '.' } != 3) return null
		val parts = raw.split('.')
		return if (parts.size == 4 && parts.all { part -> part.length in 1..3 && part.all { it in '0'..'9' } && part.toInt() <= 255 }) IPv4Value(parts) else null
	}

	private fun ipv4Host(raw: String): HostMatch? {
		val trimmedEnd: Int
		val match = if (raw.first() in '0'..'9') {
			val endpoint = ipv4Endpoint.matchEntire(raw) ?: return null
			if (endpoint.groups[3] != null && endpoint.groupValues[3].toInt() > 32) return null
			trimmedEnd = raw.length
			endpoint
		} else {
			val schemeEnd = raw.indexOf("://")
			if (schemeEnd <= 0) return null
			val authStart = schemeEnd + 3
			var authEnd = raw.length
			for (i in authStart until raw.length) if (raw[i] in "/?#") { authEnd = i; break }
			if (authStart >= authEnd) return null
			val at = raw.indexOf('@', authStart).takeIf { it in authStart until authEnd } ?: -1
			val hostStart = if (at >= 0) at + 1 else authStart
			if (hostStart >= authEnd || raw[hostStart] !in '0'..'9') return null
			trimmedEnd = trimUriEnd(raw, authStart)
			val candidate = if (trimmedEnd == raw.length) raw else raw.substring(0, trimmedEnd)
			ipv4Uri.find(candidate) ?: return null
		}
		if (match.groups[2] != null && match.groupValues[2].toInt() > 65535) return null
		val host = match.groups[1]!!
		return HostMatch(host.range.first, host.range.last + 1, ipv4(host.value) ?: return null, trimmedEnd)
	}

	private fun dotted(original: String, raw: String): Value? {
		if ('.' !in raw) return null
		val parts = raw.split('.')
		if (parts.size < 3) return null
		var ipv4Range = parts.size == 4
		for (part in parts) {
			if (part.isEmpty() || part.any { it !in '0'..'9' }) return null
			if (ipv4Range && (part.length > 3 || part.toInt() > 255)) ipv4Range = false
		}
		if (ipv4Range) return if (original == raw) IPv4Value(parts) else null
		return VersionValue(parts)
	}

	private fun version(raw: String, explicit: Boolean = false): VersionValue? {
		val parts = raw.split('.')
		if (parts.size < (if (explicit) 2 else 3) || parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } }) return null
		if (!explicit && parts.size == 4 && parts.all { it.length <= 3 && it.toInt() <= 255 }) return null
		return VersionValue(parts)
	}

	private fun parse(kind: String, original: String, preceding: String, currencies: Map<String, String>): Value? {
		if (kind == "percentrange") return parsePercentRange(original)
		if (kind == "numberrange") return parseNumberRange(original, preceding)
		val raw = Money.ascii(original)
		if (kind in listOf("number", "date") && '.' in raw && versionContext.containsMatchIn(preceding)) return version(raw, true)
		if (kind == "number") return if (numberPattern.matches(raw)) NumberValue(raw) else dotted(original, raw)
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
