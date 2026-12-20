package org.speechnormalizer

import org.junit.Assert.assertTrue

// Exercise find/render directly, leaving ordinary integers in the source gaps.
internal fun renderMatches(text: String, chinese: Boolean, threshold: Int = 17): String = buildString {
	var offset = 0
	for (match in TextFormats.find(text, mapOf("¥" to "CNY", "￥" to "CNY", "$" to "USD", "£" to "GBP"))) {
		assertTrue(match.start >= offset && match.end <= text.length)
		append(text, offset, match.start)
		append(match.render(chinese, threshold) ?: text.substring(match.start, match.end))
		offset = match.end
	}
	append(text, offset, text.length)
}
