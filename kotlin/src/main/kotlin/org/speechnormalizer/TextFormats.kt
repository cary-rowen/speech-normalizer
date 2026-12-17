package org.speechnormalizer

import java.time.DateTimeException
import java.time.LocalDate
import java.util.regex.Pattern

object TextFormats {
	private const val amount = "[+-]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})++|[0-9]++)(?:\\.[0-9]++)?"
	private const val hs = MoneyGrammar.horizontalSpace + "+"
	private const val isoClock = """[Tt][\p{Nd}:：.．]++(?:$hs(?:[Zz](?![A-Za-z])|(?:[+＋\-－−–—]$hs)++[.．]?\p{Nd}++(?:[:：.．]\p{Nd}++)*+))*+"""
	private const val calendar = """(?:\p{Nd}{4}[-－−–—/／]\p{Nd}++[-－−–—/／]\p{Nd}++(?:[-－−–—/／.．+＋]\p{Nd}++)*+(?:$isoClock)?|\p{Nd}{1,2}[-－−–—/／]\p{Nd}{1,2}[-－−–—/／]\p{Nd}{4}(?:[-－−–—/／.．+＋]\p{Nd}++)*+|(?:\p{Nd}{4}年)?\p{Nd}++月\p{Nd}++(?:日|[号號](?![\u3400-\u9fff\uf900-\ufaff])))"""
	private const val labeledClock = """\p{Nd}++[点點时時]\p{Nd}++分(?:\p{Nd}++(?:[.．]\p{Nd}++)?秒)?(?![\p{Nd}\u3400-\u9fff\uf900-\ufaff])(?:[:：]\p{Nd}++(?:[.．]\p{Nd}++)*+)*+"""
	// Unsupported numeric widths must protect the full chain, including any date-shaped suffix.
	private const val unicodeNumber = """(?=\p{Nd})(?=(?![0-9])\p{Nd}|[0-9]++(?:[.,][0-9]++)*+(?:．|[.,]?(?![0-9])\p{Nd}))\p{Nd}++(?:[.,．:：/／+\-－−＋–—]\p{Nd}++)*+"""
	private const val addressLabel = """(?<![\p{L}\p{N}_:.-])(?![A-Fa-f0-9]+:)[\p{L}\p{N}_.-]++:"""
	private val pattern = Pattern.compile(
		"""(?<literal>(?<![A-Za-z0-9._%+\-])(?:(?:[A-Za-z][A-Za-z0-9+.-]*://|www\.)[^\s<>"，。；！？]+|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+)|(?<![A-Za-z0-9_])(?:[A-Za-z]:[\\/]|\\\\|/(?![/\s])|\.\.?[\\/]|(?<![.-])[.-]*+[A-Za-z_][A-Za-z0-9_.-]*[/\\])[^\s<>"，。；！？（）();]+|(?<![A-Za-z0-9_])[+-]?[0-9]+(?:\.[0-9]+)?[eE][+-]?[0-9]+|(?:$addressLabel|(?<![A-Fa-f0-9:]))(?:(?:[A-Fa-f0-9]{1,4}:){7}[A-Fa-f0-9]{1,4}(?![A-Fa-f0-9:])|(?:[A-Fa-f0-9]{0,4}:){1,7}:[A-Fa-f0-9:.]*)|(?:$addressLabel|(?<![A-Za-z0-9_:]))(?:[A-Fa-f0-9]{2}:){5}[A-Fa-f0-9]{2}(?![A-Fa-f0-9:]))|""" +
		"(?<money>" + MoneyGrammar.token + ")|" +
		"""(?<clock>\p{Nd}++(?:[ \t]*+[:：][ \t]*+\p{Nd}++(?:[.,．/／+＋\-－−–—][.．]?\p{Nd}++)*+)++(?:[点點时時]\p{Nd}++分(?:\p{Nd}++(?:[.．]\p{Nd}++)?秒)?|[:：]*+)|$labeledClock)|""" +
		"(?<unicodeNumber>$unicodeNumber)|" +
		"(?<quantity>$amount$hs[%％‰℃℉][A-Za-z0-9_%％‰℃℉]*+)|" +
		"""(?<date>$calendar)|""" +
		// Consume the entire numeric candidate, including invalid grouping, in one pass.
		"""(?<![0-9])(?<number>(?:(?<![A-Za-z0-9_%％－−＋])[+-](?!$calendar|$labeledClock|[0-9]++[ \t]*+[:：]))?(?:\p{Nd}++(?:[,.．]\p{Nd}++)*+|[.．]\p{Nd}++(?:[.．]\p{Nd}++)*+)(?:(?:[:：][0-9]++)++(?:[点點时時][0-9]++分(?:[0-9]++(?:[.．][0-9]++)?秒)?)?)?(?:$isoClock)?)""",
	)
	private val fields = Regex("[0-9]+")
	private val quantity = Regex("($amount)$hs([%％‰℃℉])")
	private val moneyTail = Regex(MoneyGrammar.invalidTail)
	private val quantityTail = Regex(
		"""(?:$hs[%％‰℃℉])?(?:[\\@#]|[.．][.．]?\p{Nd}|$hs[/／+＋\-－−–—~～](?:$hs[+＋\-－−–—])*+$hs[.．]?\p{Nd})""")
	private const val slashOperand = """[+＋\-－−–—]?[.．]?\p{Nd}++(?:[.,．]\p{Nd}++)*+[%％‰℃℉]?"""
	private val slashNumeric = Regex("""/$slashOperand(?:[+＋\-－−–—/／~～]++$slashOperand)*+(?<pending>[+＋\-－−–—/／~～]++)?""")
	private val versionTail = Regex("""$hs[-+＋－−–—~～]$hs(?:[vV][ :：]*+)?\p{Nd}++(?:[.．]\p{Nd}++)++""")
	private val quantitySuffix = Regex("$hs[%％‰℃℉]")
	private val durationContext = Regex("""(?:时长|耗时|用时|剩余(?:时间)?|倒计时|播放进度|(?<![A-Za-z0-9_])(?i:duration|elapsed|remaining|countdown))[：:\s]*$""")
	private val words = arrayOf(NumberWords(true), NumberWords(false))
	private val versionContext = Regex("""(?:版本|(?<![A-Za-z0-9_])(?i:version|build|release|v))[ :：]*$""")
	private val decimal = Regex("""[+-]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})++|[0-9]+)?\.[0-9]+""")
	private val plainInteger = Regex("""[+-]?(?:[1-9][0-9]{0,2}(?:,[0-9]{3})++|[0-9]+)""")
	private val scaleSuffix = Regex(MoneyGrammar.whitespace + "*+[十百千万亿兆萬億]")
	private val semanticTail = Regex("""(?:[.,．][.．]?\p{Nd}|$hs(?:[:：/／\\+＋－–—−~\-]$hs\p{Nd}|[:：～]|[%％‰℃℉$¥￥€£]|\p{L}))""")
	private val meridiemTail = Regex(MoneyGrammar.whitespace + "*+" + """[aApP]\.?[mM](?![A-Za-z0-9_])""")
	private val clockFields = Regex("""[0-9]+(?:[:：][0-9]{2}){1,2}""")
	private val labeledClockFields = Regex("""[0-9]{1,2}[时点][0-9]{1,2}分(?:[0-9]{1,2}秒)?""")
	private val dataUnit = Regex("""(?i:(?:(?:[kmgtpezy]i?)?(?:bits?|bytes?)|[kmgtpezy]i?b|b(?=/s|ps))(?:/s|ps)?(?![a-z0-9_/\\]|\.[a-z0-9_]))""")
	private fun asciiLetter(char: Char?) = char != null && (char in 'A'..'Z' || char in 'a'..'z')
	private fun identifier(char: Char?) = char != null && (char in 'A'..'Z' || char in 'a'..'z' || char == '_')
	private fun isHorizontalSpace(char: Char) =
		char.isWhitespace() && char !in "\n\r\u000b\u000c\u001c\u001d\u001e\u0085\u2028\u2029"
	private fun hasAsciiDataUnit(text: String, offset: Int) =
		dataUnit.matchAt(text, offset)?.value?.all { it.code < 128 } == true
	private fun dottedVersionBefore(text: String, endIndex: Int): Boolean {
		var pos = endIndex
		while (pos > 0 && isHorizontalSpace(text[pos - 1])) pos--
		var dots = 0
		var digits = 0
		while (pos > 0) {
			val cp = text.codePointBefore(pos)
			if (Character.isDigit(cp)) {
				digits++
				pos -= Character.charCount(cp)
			} else if (digits > 0 && (cp == '.'.code || cp == '．'.code)) {
				dots++
				digits = 0
				pos -= Character.charCount(cp)
			} else break
		}
		if (digits == 0 || dots == 0) return false
		if (dots >= 2) return true
		return versionContext.containsMatchIn(text.substring(maxOf(0, pos - 24), pos))
	}

	sealed interface Value {
		fun render(words: NumberWords, spellFrom: Int = 17): String
	}
	private data class DateValue(val year: Int, val month: Int, val day: Int) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.date(year, month - 1, day)
	}
	private data class TimeValue(val hours: Int?, val minutes: Int?, val seconds: Int?, val duration: Boolean) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = if (duration) words.duration(hours, minutes, seconds)
			else words.time(hours!!, minutes!!, seconds)
	}
	private data class QuantityValue(val number: String, val unit: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.quantity(number, unit)
	}
	private data class DecimalValue(val number: String) : Value {
		override fun render(words: NumberWords, spellFrom: Int): String {
			val whole = number.substringBefore('.').removePrefix("-").removePrefix("+")
			return words.decimal(number, whole.length > 16 || whole.length >= spellFrom ||
				whole.length > 1 && whole.startsWith('0'))
		}
	}
	private data class VersionValue(val parts: List<String>) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.version(parts)
	}
	internal data class RangeValue(val first: Value, val last: Value) : Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.range(first.render(words, spellFrom), last.render(words, spellFrom))
	}
	data class Match(val start: Int, val end: Int, val chinese: Boolean, val value: Value?, val left: Char? = null, val right: Char? = null) {
		fun render(chinese: Boolean, spellFrom: Int = 17): String? {
			var spoken = value?.render(words[if (chinese) 0 else 1], spellFrom) ?: return null
			if (asciiLetter(left) && asciiLetter(spoken.firstOrNull())) spoken = " $spoken"
			if (asciiLetter(right) && asciiLetter(spoken.lastOrNull())) spoken += " "
			return spoken
		}
	}

	fun find(text: String, currencies: Map<String, String> = emptyMap()): List<Match> {
		if (text.none { it.isDigit() || it.isHighSurrogate() }) return emptyList()
		val matcher = pattern.matcher(text)
		val result = ArrayList<Match>()
		var quantityProtectedUntil = 0
		var versionProtectedUntil = 0
		while (matcher.find()) {
			val start = matcher.start()
			val raw = matcher.group().trimEnd()
			val left = text.getOrNull(start - 1)
			val right = text.getOrNull(start + raw.length)
			var boundary = start
			while (boundary > 0 && isHorizontalSpace(text[boundary - 1])) boundary--
			val preceding = text.getOrNull(boundary - 1)
			val semanticBoundary = identifier(left) || left != null && left in ".．/\\@#%％‰℃℉$¥￥=" ||
				preceding != null && preceding in "+-－−＋–—~～/／"
			val ambiguousSign = raw.first() in "+-" && (
				left != null && (Character.isLetterOrDigit(text.codePointBefore(start)) || left in "_+-%％‰℃℉") &&
					!(matcher.start("quantity") >= 0 && raw.last() in "℃℉" &&
						!Character.isDigit(text.codePointBefore(start)) && left !in "℃℉%％‰" &&
						!(left == '度' && start > 1 && Character.isDigit(text.codePointBefore(start - 1)))) ||
				preceding != null && preceding in "%％‰℃℉"
			)
			val protectedBoundary = left != null && (left in ".．/\\@%％‰℃℉－−＋$¥￥€£" || Character.isDigit(text.codePointBefore(start))) ||
				right != null && (right in "@%％‰℃℉" || Character.isDigit(text.codePointAt(start + raw.length)))
			val embedded = start > 1 && text[start - 1] in ",:：" && Character.isDigit(text.codePointBefore(start - 1))
			val inQuantityChain = start < quantityProtectedUntil
			val inVersionChain = start < versionProtectedUntil
			val inProtectedRange = inQuantityChain || inVersionChain
			val slash = if (inQuantityChain && matcher.start("literal") >= 0) slashNumeric.matchEntire(raw) else null
			val isNumericOperand = matcher.start("quantity") >= 0 || matcher.start("number") >= 0 ||
				matcher.start("unicodeNumber") >= 0 ||
				slash != null
			val quantityTailMatch = if (matcher.start("quantity") >= 0 || matcher.start("clock") >= 0 || inQuantityChain && isNumericOperand) {
				quantityTail.matchAt(text, start + raw.length - (slash?.groups?.get("pending")?.value?.length ?: 0))
			} else null
			if (quantityTailMatch != null) {
				quantityProtectedUntil = maxOf(quantityProtectedUntil, quantityTailMatch.range.last + 1)
			}
			if (matcher.start("number") >= 0 && plainInteger.matches(raw) &&
				!inProtectedRange && !embedded && !ambiguousSign && !protectedBoundary &&
				quantitySuffix.matchAt(text, start + raw.length) == null &&
				!identifier(left) && (!identifier(right) || left != '/' && left != '\\' && hasAsciiDataUnit(text, start + raw.length)) &&
				right != '@' && scaleSuffix.matchAt(text, start + raw.length) == null &&
				meridiemTail.matchAt(text, start + raw.length) == null) continue
			var value = if (inProtectedRange || embedded || ambiguousSign || protectedBoundary ||
				semanticBoundary && (matcher.start("clock") >= 0 || matcher.start("quantity") >= 0)) null else when {
				matcher.start("number") >= 0 -> number(raw, text, start)
				matcher.start("money") >= 0 -> if (moneyTail.matchAt(text, start + raw.length) != null) null else Money.parse(raw, currencies)
				matcher.start("date") >= 0 -> if (identifier(left) || identifier(right) ||
					left != null && left in ".．:/\\#=+＋－−–—-" || right != null && right in "．:/\\#=+＋－−–—-" ||
					right == '.' && start + raw.length + 1 < text.length && Character.isLetterOrDigit(text.codePointAt(start + raw.length + 1)) ||
					versionContext.containsMatchIn(text.substring(maxOf(0, start - 24), start))) null else date(raw)
				matcher.start("clock") >= 0 -> if (quantityTailMatch != null || semanticTail.matchAt(text, start + raw.length) != null ||
					right != null && right in "_/\\@#℃℉") null else
					clock(raw, durationContext.containsMatchIn(text.substring(maxOf(0, start - 24), start)))
				matcher.start("quantity") >= 0 -> if (quantityTailMatch != null) null else quantity.matchEntire(raw)?.let {
					QuantityValue(it.groupValues[1], it.groupValues[2].replace('％', '%'))
				}
				else -> null
			}
			if (value is VersionValue || inVersionChain || matcher.start("unicodeNumber") >= 0 && dottedVersionBefore(text, start + raw.length)) {
				val versionTailMatch = versionTail.matchAt(text, start + raw.length)
				if (versionTailMatch != null) {
					versionProtectedUntil = maxOf(versionProtectedUntil, versionTailMatch.range.last + 1)
					value = null
				}
			}
			if (value is VersionValue) {
				if (preceding != null && preceding in "+-－−＋–—~～" &&
					!(preceding == '-' && boundary == start && boundary > 1 &&
						(asciiLetter(text[boundary - 2]) || text[boundary - 2] in '0'..'9') &&
						!dottedVersionBefore(text, boundary - 1))) {
					value = null
				} else {
					var labelPos = start
					while (labelPos > 0 && text[labelPos - 1] in " :：") labelPos--
					if (labelPos > 0 && (text[labelPos - 1] == 'v' || text[labelPos - 1] == 'V') &&
						(labelPos == 1 || !identifier(text[labelPos - 2]) && text[labelPos - 2] !in '0'..'9')) {
						var vBoundary = labelPos - 1
						while (vBoundary > 0 && isHorizontalSpace(text[vBoundary - 1])) vBoundary--
						val vPreceding = text.getOrNull(vBoundary - 1)
						if (vPreceding != null && vPreceding in "+-－−＋–—~～" && dottedVersionBefore(text, vBoundary - 1)) {
							value = null
						}
					}
				}
			}
			result.add(Match(start, start + raw.length, raw.any { it in '\u3400'..'\u9fff' }, value, left, right))
		}
		return result
	}

	private fun number(raw: String, text: String, start: Int): Value? {
		val explicit = versionContext.containsMatchIn(text.substring(maxOf(0, start - 24), start))
		val left = text.getOrNull(start - 1)
		val right = text.getOrNull(start + raw.length)
		val attachedUnit = !explicit && decimal.matches(raw) && left != '/' && left != '\\' &&
			hasAsciiDataUnit(text, start + raw.length)
		if (identifier(left) && !(explicit && (left == 'v' || left == 'V')) || identifier(right) && !attachedUnit) return null
		if (left != null && left in ".．/\\@%％‰℃℉－−＋$¥￥€£" || scaleSuffix.matchAt(text, start + raw.length) != null) return null
		if (raw.startsWith('.') && (left == '/' || left == '\\' || start > 0 && Character.isLetterOrDigit(text.codePointBefore(start)))) return null
		if (right == '@' || quantitySuffix.matchAt(text, start + raw.length) != null) return null
		if (!explicit && decimal.matches(raw)) {
			if (meridiemTail.matchAt(text, start + raw.length) != null) return null
			val number = raw.replace(",", "")
			return DecimalValue(if (number.startsWith('.')) "0$number" else
				if (number.startsWith("+.")) "+0${number.substring(1)}" else
				if (number.startsWith("-.")) "-0${number.substring(1)}" else number)
		}
		val parts = raw.split('.')
		if (parts.size < (if (explicit) 2 else 3) || parts.any { it.isEmpty() || it.any { char -> char !in '0'..'9' } }) return null
		if (!explicit && parts.size == 4 && parts.all { it.length <= 3 && it.toInt() <= 255 }) return null
		return VersionValue(parts)
	}

	private fun date(raw: String): Value? {
		if (raw.any { it !in '0'..'9' && it !in "-/年月日号號" }) return null
		if (raw.takeWhile { it.isDigit() }.length != 4) return null
		if (raw.startsWith('0') && '年' !in raw) return null
		if ('-' in raw && '/' in raw) return null
		val pieces = fields.findAll(raw).map { it.value }.toList()
		if (pieces.size != 3 || pieces.drop(1).any { it.length > 2 }) return null
		val values = pieces.map { it.toIntOrNull() ?: return null }
		if (values.size != 3 || values[0] == 0) return null
		return try {
			LocalDate.of(values[0], values[1], values[2])
			DateValue(values[0], values[1], values[2])
		} catch (_: DateTimeException) { null }
	}

	private fun clock(raw: String, duration: Boolean): Value? {
		if (!clockFields.matches(raw) && !labeledClockFields.matches(raw)) return null
		if (!duration && raw.any { it == ':' || it == '：' }) return null
		if (raw.any { it == ':' || it == '：' } && !clockFields.matches(raw)) return null
		val pieces = fields.findAll(raw).map { it.value }.toList()
		if (pieces.size !in 2..3) return null
		val values = pieces.map { it.toIntOrNull() ?: return null }
		if (values.drop(1).any { it !in 0..59 }) return null
		if (duration && raw.any { it == ':' || it == '：' }) return if (values.size == 2) TimeValue(null, values[0], values[1], true)
			else TimeValue(values[0], values[1], values[2], true)
		if (duration && raw.any { it == '时' || it == '時' }) return TimeValue(values[0], values[1], values.getOrNull(2), true)
		if (pieces[0].length > 2 || values[0] !in 0..24 || (values[0] == 24 && values.drop(1).any { it != 0 })) return null
		return TimeValue(values[0], values[1], values.getOrNull(2), false)
	}

}
