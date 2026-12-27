package org.speechnormalizer

import java.util.Locale

internal object Money {
	private val endpoint = Regex(MoneyGrammar.endpoint)
	private val number = Regex("[+-]?(?:(?:[1-9][0-9]{0,2}(?:,[0-9]{3})++|[0-9]++)(?:\\.[0-9]++)?|\\.[0-9]++)")
	internal data class Endpoint(val amount: String, val currency: String?, val scale: String, val allowed: Set<String>?, val hasSuffix: Boolean)
	internal data class Value(val amount: String, val currency: String) : TextFormats.Value {
		override fun render(words: NumberWords, spellFrom: Int) = words.money(amount, currency)
	}

	fun parse(raw: String, currencies: Map<String, String>): TextFormats.Value? {
		val single = parseEndpoint(ascii(raw), currencies) ?: return null
		return toValue(single)
	}

	internal fun toValue(endpoint: Endpoint): Value? =
		endpoint.currency?.let { Value(shift(endpoint.amount, endpoint.scale), it) }

	internal fun parseEndpoint(raw: String, currencies: Map<String, String>): Endpoint? {
		val groups = endpoint.matchEntire(raw)?.groupValues ?: return null
		if (groups[3].isNotEmpty() && groups[2] in MoneyGrammar.symbols) return null
		if (groups[2] in MoneyGrammar.symbols && groups[6] in MoneyGrammar.symbols) return null
		val sign = groups[1]; val amount = groups[4]
		if (!number.matches(amount) || sign.isNotEmpty() && amount.first() in "+-") return null
		var allowed: Set<String>? = null
		var currency: String? = null
		for (label in listOf(groups[2], groups[3], groups[6])) {
			if (label.isEmpty()) continue
			val resolved = MoneyGrammar.aliases[label] ?: currencies[label]
			val options = MoneyGrammar.symbols[label] ?: setOfNotNull(resolved)
			allowed = allowed?.intersect(options) ?: options
			if (allowed.isEmpty()) return null
			if (resolved != null && resolved in allowed) currency = resolved
		}
		val scale = groups[5].lowercase(Locale.ROOT)
		if (scale.isNotEmpty() && scale !in MoneyGrammar.scales) return null
		return Endpoint(sign + amount, currency, scale, allowed, groups[6].isNotEmpty())
	}

	private fun shift(raw: String, scale: String): String {
		val power = MoneyGrammar.scales[scale] ?: return raw
		val sign = if (raw.first() in "+-") raw.take(1) else ""
		val parts = raw.substring(sign.length).replace(",", "").split('.', limit = 2)
		val fraction = parts.getOrElse(1) { "" }
		val whole = (parts[0] + fraction.take(power) + "0".repeat(maxOf(0, power - fraction.length))).trimStart('0').ifEmpty { "0" }
		val tail = fraction.drop(power).trimEnd('0')
		return sign + whole + if (tail.isNotEmpty()) "." + tail else ""
	}

	internal fun ascii(raw: String): String {
		val first = raw.indexOfFirst { it.code >= 128 && (it.isDigit() || it.isHighSurrogate() || it in "．，：／＋－−–％") }
		if (first < 0) return raw
		return buildString(raw.length) {
			append(raw, 0, first)
			var offset = first
			while (offset < raw.length) {
				val cp = raw.codePointAt(offset)
				offset += Character.charCount(cp)
				val digit = if (Character.isDigit(cp)) Character.digit(cp, 10) else -1
				if (digit >= 0) append(('0'.code + digit).toChar()) else appendCodePoint(when (cp) {
					0xff0e -> '.'.code; 0xff0c -> ','.code; 0xff0b -> '+'.code
					0xff1a -> ':'.code; 0xff0f -> '/'.code; 0xff05 -> '%'.code
					0xff0d, 0x2212, 0x2013 -> '-'.code; else -> cp
				})
			}
		}
	}
}
