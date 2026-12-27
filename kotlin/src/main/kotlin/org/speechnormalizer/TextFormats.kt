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
	private val compoundParts by lazy { Regex(TextGrammar.compoundParts) }
	private val amountPattern by lazy { Pattern.compile(TextGrammar.amount) }
	private val moneyUnit by lazy { Pattern.compile(TextGrammar.moneyUnit) }
	private val plainFieldsPattern by lazy { Regex(TextGrammar.plainFields) }
	private val yearLastPattern by lazy { Regex(TextGrammar.yearLast) }
	private val fieldPattern by lazy { Pattern.compile("\\p{Nd}+") }
	private val ipv4Endpoint by lazy { Regex(TextGrammar.ipv4Endpoint) }
	private val ipv4Uri by lazy { Regex(TextGrammar.ipv4Uri) }
	private val versionContext by lazy { Regex(TextGrammar.versionContext) }
	private val clockPattern by lazy { Regex(TextGrammar.time) }
	private val dateSeparators by lazy { Regex("[-/年月日号號]") }
	private val clockSeparators by lazy { Regex("[点點分秒]") }
	private val scaleSuffix by lazy { Pattern.compile(TextGrammar.scaleSuffix) }
	private val englishScale by lazy { Pattern.compile(TextGrammar.englishScale) }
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
	private fun invalidDegreeBoundary(text: String, preceding: Int, afterBoundary: Int, following: Int): Boolean =
		contains("*×÷^=°", preceding) ||
			word(preceding) && !Character.isLetter(preceding) ||
			following in 65..90 && !after(text, afterBoundary + 1).let { asciiLetter(it) || it in 48..57 || it == 95 } ||
			following == 95 || word(following) && !Character.isLetter(following) ||
			contains("/／\\%％‰°℃℉+＋-－−–—~～*×÷^=", following)

	private data class HostMatch(val start: Int, val end: Int, val value: IPv4Value, val protectedEnd: Int)
	private data class SlashOperand(val slashPos: Int, val rhsEnd: Int, val value: NumberValue?, val protectedEnd: Int)
	private data class SplitPiece(val start: Int, val end: Int, val value: Value)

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
	private data class DottedNumberValue(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.ipv4(parts, spellFrom)
	}
	private data class DateValue(val year: Int?, val month: Int, val day: Int) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.normalizedDate(year, month, day)
	}
	private data class TimeValue(val hours: Int, val minutes: Int, val seconds: String?, val meridiem: String?, val offset: Int?) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.clock(hours, minutes, seconds, meridiem, offset)
	}
	private data class DateTimeValue(val date: DateValue, val time: TimeValue) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = date.render(words) + " " + time.render(words)
	}
	private data class QuantityValue(val amount: String, val unit: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.normalizedQuantity(amount, unit)
	}
	private data class VersionValue(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.version(parts)
	}
	private data class IPv4Value(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.ipv4(parts, spellFrom)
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
	 * Find ordered ranges for custom voice routing. Standalone ordinary integers are omitted for the host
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
			if (start >= text.length) return null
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
			if (pattern == dataUnit && !text[start].isLetter()) return null
			if (pattern == moneyUnit && text[start].isWhitespace()) return null
			val context = contexts.getOrPut(pattern) { pattern.matcher(text).useTransparentBounds(true).useAnchoringBounds(false) }
			context.region(start, text.length)
			return if (context.lookingAt()) context.end() else null
		}
		fun isAsciiDataUnit(start: Int): Boolean {
			val unitEnd = at(dataUnit, start)
			return unitEnd != null && text.substring(start, unitEnd).all { it.code < 128 }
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
					val data = isAsciiDataUnit(rhsEnd)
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
		var protectedUntil = 0
		var search = nextCandidate(0)
		while (search < text.length && matcher.find(search)) {
			val start = matcher.start()
			val end = matcher.end()
			// Named-group lookup crosses JNI on Android; generated indices preserve the same capture layout.
			val kind = TextGrammar.groups.first { matcher.start(it.second) >= 0 }.first.let { if (it == "unicodenumber") "number" else it }
			if (kind == "space" || kind == "newline" || kind == "plain") {
				search = nextCandidate(end)
				continue
			}
			if (kind == "protected") {
				if (start < protectedUntil) {
					val slash = slashNumeric.matcher(text.substring(start, end))
					if (slash.matches()) quantityTailEnd(text, end - (slash.group("pending")?.length ?: 0))?.let {
						protectedUntil = maxOf(protectedUntil, it)
					}
				} else if (mayHaveIpv4Host(text, start, end)) {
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
			val raw = matcher.group()
			val inProtectedRange = start < protectedUntil
			val beforeText = if (kind != "integer" && !inProtectedRange) context(text, start) else ""
			val left = before(text, start)
			val right = after(text, end)
			var boundary = start
			val preceding = if (kind == "integer") -1 else {
				while (boundary > 0 && horizontal(text.codePointBefore(boundary))) boundary -= Character.charCount(text.codePointBefore(boundary))
				before(text, boundary)
			}
			var afterBoundary = end
			val following = if (kind == "compound" || kind == "temperature" && raw.endsWith('°')) {
				while (afterBoundary < text.length && horizontal(text.codePointAt(afterBoundary))) afterBoundary += Character.charCount(text.codePointAt(afterBoundary))
				after(text, afterBoundary)
			} else -1
			val plainFields = !inProtectedRange && (kind == "time" || kind == "ratio") && plainFieldsPattern.matches(raw)
			var value = if (inProtectedRange || plainFields) null else if (kind == "integer") NumberValue(raw)
				else parse(kind, raw, beforeText, currencies)
			var pieces: List<SplitPiece>? = null
			if (!inProtectedRange) {
				if (kind == "compound") {
					pieces = compoundValues(raw, currencies)
				} else if (value == null && (
					plainFields ||
					kind == "date" && yearLastPattern.matches(raw)
				)) {
					val found = ArrayList<SplitPiece>()
					val fieldMatcher = fieldPattern.matcher(raw)
					while (fieldMatcher.find()) {
						found.add(SplitPiece(fieldMatcher.start(), fieldMatcher.end(), NumberValue(fieldMatcher.group())))
					}
					if (found.size >= 2) pieces = found
				}
			}
			val firstPiece = pieces?.firstOrNull()?.value
			val temperatureSign = (kind == "temperature" || firstPiece is QuantityValue && firstPiece.unit in listOf("°", "℃", "℉")) &&
				Character.isLetter(left) && !(left == '度'.code && start > 1 && Character.isDigit(before(text, start - 1)))
			if (kind == "compound" && pieces != null && (
				pieces.last().value is Money.Value ||
				pieces.last().end < raw.length && raw.last() !in "%％‰°℃℉"
			)) {
				at(moneyTail, end)?.let {
					protectedUntil = maxOf(protectedUntil, it)
					pieces = null
				}
			}
			val compoundTail = if (kind == "compound") quantityTailEnd(text, end) else null
			if (compoundTail != null) {
				protectedUntil = maxOf(protectedUntil, compoundTail)
				pieces = null
			}
			val dottedVersionTail = if ('.' in raw && (kind == "compound" || inProtectedRange && protectedUntil <= end)) at(versionTail, end) else null
			if (dottedVersionTail != null) {
				protectedUntil = maxOf(protectedUntil, dottedVersionTail)
				pieces = null
			}
			val colonTail = contains(":：", right) && end + 1 < text.length && after(text, end + 1).let {
				asciiLetter(it) || it == 95 || Character.isDigit(it) || contains("+＋-－−.．:：\$¥￥€£", it)
			}
			if (pieces != null) {
				// Splitting never promotes a suffix or reinterprets an identifier's interior.
				val pendingOperator = if (kind == "compound" && contains("-–—~～", following)) {
					var tailStart = afterBoundary + Character.charCount(following)
					while (tailStart < text.length && horizontal(text.codePointAt(tailStart))) {
						tailStart += Character.charCount(text.codePointAt(tailStart))
					}
					val tailCp = after(text, tailStart)
					tailStart == text.length ||
						contains(")]}）］｝】〉》」』，。；！？.,;!?", tailCp) ||
						following != '—'.code && contains("-–~～\n\r\u000b\u000c\u001c\u001d\u001e\u0085\u2028\u2029", tailCp)
				} else false
				val leftIdHyphen = left == '-'.code && start > 1 && before(text, start - 1).let { asciiLetter(it) || it in 48..57 }
				val invalid =
					asciiLetter(left) || contains("_.．/／\\@%％‰\$¥￥€£+－−~～", left) ||
					raw.first() in "+＋-－−" && word(left) && !temperatureSign ||
					leftIdHyphen ||
					left == ':'.code && !validColonLabel(text, start) ||
					(asciiLetter(right) || right == 95) && !isAsciiDataUnit(end) ||
					contains("@%％‰°℃℉／\\+－−~～\$¥￥€£", right) ||
					right == '/'.code && !(Character.isLetter(raw.codePointBefore(raw.length)) && after(text, end + 1).let { it >= 0 && Character.isLetter(it) }) ||
					colonTail ||
					pendingOperator ||
					firstPiece is QuantityValue && (contains("+-－−＋–—~～/／", preceding) || contains("°℃℉", left)) ||
					raw.endsWith('°') && invalidDegreeBoundary(text, preceding, afterBoundary, following) ||
					at(moneyUnit, end) != null ||
					contains(".．", right) && end + 1 < text.length && (word(after(text, end + 1)) || contains("_.．", after(text, end + 1))) ||
					at(scaleSuffix, end) != null || at(englishScale, end) != null || at(meridiemTail, end) != null ||
					versionContext.containsMatchIn(beforeText) && '.' in raw ||
					pieces.any { it.value !is Money.Value && unsupportedUnicode(raw.substring(it.start, it.end)) }
				if (invalid) {
					pieces = null
				} else {
					for (piece in pieces) {
						val pieceStart = start + piece.start
						val pieceEnd = start + piece.end
						val pieceRaw = raw.substring(piece.start, piece.end)
						result.add(Match(
							pieceStart, pieceEnd,
							pieceRaw.any { it in '\u3400'..'\u9fff' },
							piece.value,
							text.getOrNull(pieceStart - 1),
							text.getOrNull(pieceEnd),
						))
					}
					search = nextCandidate(end)
					continue
				}
			}
			if (colonTail && (kind == "compound" || kind == "date")) {
				var p = maxOf(protectedUntil, end)
				while (p < text.length) {
					val cp = text.codePointAt(p)
					if (word(cp) || contains("._．-+－＋−–—~～/:：／\\%％‰°℃℉\$¥￥€£", cp)) p += Character.charCount(cp) else break
				}
				protectedUntil = maxOf(protectedUntil, p)
			}
			if (kind == "compound") value = null
			val tail = when (kind) {
				"percent", "temperature", "time", "duration" -> quantityTailEnd(text, end)
				"compound" -> compoundTail
				"integer", "number" -> if (inProtectedRange) quantityTailEnd(text, end) else null
				else -> null
			}
			if (tail != null) protectedUntil = maxOf(protectedUntil, tail)
			if (kind == "money" && at(moneyTail, end) != null) value = null
			if (value is NumberValue || value is DottedNumberValue || value is VersionValue || value is IPv4Value) {
				val versionPrefix = value is VersionValue && contains("vV", left) &&
					(start == 1 || !((asciiLetter(before(text, start - 1)) || before(text, start - 1) in 48..57) || before(text, start - 1) == 95))
				val data = value is NumberValue && !contains("/\\", left) && isAsciiDataUnit(end)
				if ((asciiLetter(left) || left == 95) && !versionPrefix || (asciiLetter(right) || right == 95) && !data) value = null
				else if (contains(".．/／\\@%％‰\$¥￥€£", left) || contains("@%％‰", right)) value = null
				else if (left == '-'.code && start > 1 && before(text, start - 1).let { asciiLetter(it) || it in 48..57 }) value = null
				else if (contains(",:：", left) && start > 1 && Character.isDigit(before(text, start - 1))) value = null
				else if (value is NumberValue && (at(scaleSuffix, end) != null || at(meridiemTail, end) != null)) value = null
			} else if (value != null && kind != "money" && (asciiLetter(left) || left == 95 || asciiLetter(right) || right == 95)) value = null
			if ((value is TimeValue || value is DateTimeValue) &&
				(tail != null || at(semanticTail, end) != null || contains(".．/\\@", left))) value = null
			if (value is TimeValue && contains("-+－＋−–—~～", preceding)) value = null
			if (value is DottedNumberValue || value is VersionValue || value is IPv4Value) at(versionTail, end)?.let {
				protectedUntil = maxOf(protectedUntil, it)
				value = null
			}
			if (value is DottedNumberValue || value is VersionValue || value is IPv4Value) {
				if (contains("-+－＋−–—~～", preceding) ||
					left == ':'.code && !validColonLabel(text, start) ||
					contains("-+－＋−–—~～_:：/／\\", right) ||
					contains(".．", right) && end + 1 < text.length && (word(after(text, end + 1)) || contains("_.．", after(text, end + 1)))) {
					value = null
					var p = maxOf(protectedUntil, end)
					while (p < text.length) {
						val cp = text.codePointAt(p)
						if (word(cp) || contains("._．-+－＋−–—~～/:：／\\", cp)) p += Character.charCount(cp) else break
					}
					protectedUntil = maxOf(protectedUntil, p)
				}
			}
			if ((value is DateValue || value is DateTimeValue) && (contains("-+－＋−–—:=#", left) ||
				contains("/\\:：-+－＋−–—=#", right) || right == 46 && end + 1 < text.length && word(after(text, end + 1)))) value = null
			if (kind == "date" && value == null) quantityTailEnd(text, end)?.let {
				protectedUntil = maxOf(protectedUntil, it)
			}
			if (value is QuantityValue && (tail != null || contains("+-－−＋–—~～/／", preceding) || contains("°℃℉", left))) value = null
			if (value != null && value !is NumberValue && value !is DottedNumberValue && value !is VersionValue && value !is IPv4Value &&
				(contains("@%％‰/\\", left) || contains("@%％‰\\", right))) value = null
			// A separated unit symbol is ambiguous; a following word is ordinary prose.
			if (kind == "temperature" && raw.endsWith('°') && invalidDegreeBoundary(text, preceding, afterBoundary, following)) value = null
			if (raw.first() in "+＋-－−" && ((word(left) || contains("_+＋-－−%％‰°℃℉", left)) && !temperatureSign ||
				contains("%％‰°℃℉", preceding))) value = null
			// Match the hosts' conservative Unicode-number policy; monetary widths have an explicit grammar.
			if (value != null && kind != "money" && unsupportedUnicode(raw)) value = null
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
						protectedUntil = maxOf(protectedUntil, slash.protectedEnd)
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

	private fun matchesAt(text: String, pattern: Pattern, start: Int): Boolean {
		if (start >= text.length) return false
		val m = pattern.matcher(text).useTransparentBounds(true).useAnchoringBounds(false)
		m.region(start, text.length)
		return m.lookingAt()
	}

	private fun compoundValues(raw: String, currencies: Map<String, String>): List<SplitPiece>? {
		val parts = compoundParts.matchEntire(raw) ?: return null
		val firstGroup = parts.groups[1] ?: return null
		val sepRaw = parts.groupValues[2]
		val lastGroup = parts.groups[3] ?: return null
		val firstRaw = firstGroup.value
		val lastRaw = lastGroup.value
		if (sepRaw.trim { horizontal(it.code) } !in listOf("-", "–", "—", "~", "～")) return null
		if (sepRaw.endsWith('-') && lastRaw.first() in "+＋-－−") return null

		fun parseEndpoint(piece: String): Pair<Value, Money.Endpoint?>? {
			val ascii = Money.ascii(piece)
			if (numberPattern.matches(ascii)) return NumberValue(piece) to null
			if (piece.last() in "%％‰") return (parse("percent", piece, "", currencies) ?: return null) to null
			if (piece.last() in "°℃℉") return (parse("temperature", piece, "", currencies) ?: return null) to null
			val endpoint = Money.parseEndpoint(ascii, currencies) ?: return null
			val value = Money.toValue(endpoint) ?: return null
			return value to endpoint
		}

		val (first, firstMoney) = parseEndpoint(firstRaw) ?: return null
		val (last, lastMoney) = parseEndpoint(lastRaw) ?: return null

		if (firstMoney != null && lastMoney != null &&
			(MoneyGrammar.scales[firstMoney.scale] ?: 0) != (MoneyGrammar.scales[lastMoney.scale] ?: 0) &&
			!(firstMoney.hasSuffix && lastMoney.hasSuffix)) return null
		if (first is QuantityValue && last is QuantityValue && first.unit in listOf("%", "‰") && firstRaw.last() != lastRaw.last()) return null

		fun unitOf(value: Value): String? = when (value) {
			is Money.Value -> value.currency
			is QuantityValue -> value.unit
			else -> null
		}

		val firstUnit = unitOf(first)
		val lastUnit = unitOf(last)
		if (firstUnit != lastUnit) {
			if (firstUnit != null || lastUnit == null) return null
			val amountMatcher = amountPattern.matcher(lastRaw)
			if (!amountMatcher.lookingAt()) return null
			val amountEnd = amountMatcher.end()
			if (matchesAt(lastRaw, scaleSuffix, amountEnd) || matchesAt(lastRaw, englishScale, amountEnd)) return null
			val amountRaw = lastRaw.substring(0, amountEnd)
			val lastNumber = parse("number", amountRaw, "", currencies) as? NumberValue ?: return null
			return listOf(
				SplitPiece(0, firstGroup.range.last + 1, first),
				SplitPiece(lastGroup.range.first, lastGroup.range.first + amountEnd, lastNumber),
			)
		}
		return listOf(
			SplitPiece(0, firstGroup.range.last + 1, first),
			SplitPiece(lastGroup.range.first, raw.length, last),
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

	private fun ipv4(raw: String): IPv4Value? {
		if (raw.length !in 7..15 || raw.count { it == '.' } != 3) return null
		val parts = raw.split('.')
		return if (parts.size == 4 && parts.all { part ->
			part.length in 1..3 && part.all { it in '0'..'9' } && part.toInt() <= 255 && (part.length == 1 || part[0] != '0')
		}) IPv4Value(parts) else null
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

	private fun dotted(raw: String): DottedNumberValue? {
		if ('.' !in raw) return null
		val parts = raw.split('.')
		if (parts.size < 3 || parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } }) return null
		return DottedNumberValue(parts)
	}

	private fun version(raw: String): VersionValue? {
		val parts = raw.split('.')
		if (parts.size < 2 || parts.any { it.isEmpty() || it.any { c -> c !in '0'..'9' } }) return null
		return VersionValue(parts)
	}

	private fun parse(kind: String, original: String, preceding: String, currencies: Map<String, String>): Value? {
		val raw = Money.ascii(original)
		if (kind in listOf("number", "date") && '.' in raw && versionContext.containsMatchIn(preceding)) return version(raw)
		if (kind == "number") return if (numberPattern.matches(raw)) NumberValue(original) else dotted(raw)
		if (kind == "money") return Money.parse(original, currencies)
		if (kind == "date") return date(raw, preceding)
		if (kind == "datetime") {
			val pieces = raw.split('T', 't')
			if (pieces.size != 2 || pieces[1].any { it in "aApP" }) return null
			val date = date(pieces[0], preceding) ?: return null
			val time = clock(pieces[1]) ?: return null
			return DateTimeValue(date, time)
		}
		if (kind == "time") {
			if ('-' in raw) return null
			val value = clock(raw) ?: return null
			return if (value.meridiem != null || raw.any { it in "点點" }) value else null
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
		val parts = raw.trimEnd('年', '月', '日', '号', '號').split(dateSeparators)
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
		if (parts[0].startsWith('0') || parts[0].length != 4 || parts.drop(1).any { it.length > 2 }) return null
		return validatedDate(parts[0].toInt(), parts[1].toInt(), parts[2].toInt())
	}

	private fun validatedDate(year: Int?, month: Int, day: Int): DateValue? = try {
		LocalDate.of(year ?: 2000, month, day)
		DateValue(year, month, day)
	} catch (_: DateTimeException) { null }

	private fun clock(original: String): TimeValue? {
		var raw = original
		if (raw.any { it in "点點" }) {
			if (':' in raw) return null
			val parts = raw.trimEnd('分', '秒').split(clockSeparators)
			if (parts.size !in 2..3) return null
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
