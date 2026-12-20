"""Public scanning and normalization operations."""

from collections.abc import Collection, Iterator, Mapping
import re
from typing import Literal

from .parsing import parse
from .money import INVALID_TAIL, SPACE_POSSESSIVE
from .recognize import TOKENS, HOST_TOKENS
from .values import (
	Date,
	DateTime,
	Duration,
	Money,
	Number,
	Pair,
	Percent,
	Ratio,
	Span,
	Temperature,
	Time,
	Value,
	Version,
)
from .verbalize import language_for, read_value, separate_words

_DIGIT = re.compile(r"\d")
_SCALE_SUFFIX = re.compile(r"\s*+[十百千万亿兆萬億]")
_SEMANTIC_TAIL = re.compile(
	rf"(?:[.,．][.．]?\d|{SPACE_POSSESSIVE}(?:[:：/／\\+＋－–—−~-]{SPACE_POSSESSIVE}\d|[:：～]|[%％‰℃℉$¥￥€£]|[^\W\d_]))"
)
_MONEY_TAIL = re.compile(INVALID_TAIL)
_VERSION_TAIL = re.compile(
	rf"{SPACE_POSSESSIVE}[-+＋－−–—~～]{SPACE_POSSESSIVE}(?:[vV][ :：]*+)?\d++(?:[.．]\d++)++"
)
_PERCENT_TAIL = re.compile(
	rf"(?:{SPACE_POSSESSIVE}[%％‰℃℉])?(?:[\\@#]|[.．][.．]?\d|{SPACE_POSSESSIVE}[/／+＋\-－−–—~～](?:{SPACE_POSSESSIVE}[+＋\-－−–—])*+{SPACE_POSSESSIVE}[.．]?\d)"
)
_SLASH_OPERAND = r"[+＋\-－−–—]?[.．]?\d++(?:[.,．]\d++)*+[%％‰℃℉]?"
_SLASH_NUMERIC = re.compile(
	rf"/{_SLASH_OPERAND}(?:[+＋\-－−–—/／~～]++{_SLASH_OPERAND})*+(?P<pending>[+＋\-－−–—/／~～]++)?"
)
_MERIDIEM_TAIL = re.compile(r"\s*+[aApP]\.?[mM](?![A-Za-z0-9_])")
_DATA_UNIT = re.compile(
	r"(?:(?:[kmgtpezy]i?)?(?:bits?|bytes?)|[kmgtpezy]i?b|b(?=/s|ps))(?:/s|ps)?(?![a-z0-9_/\\]|\.[a-z0-9_])",
	re.IGNORECASE | re.ASCII,
)

Rule = Literal[
	"number",
	"version",
	"money",
	"date",
	"time",
	"duration",
	"datetime",
	"percent",
	"temperature",
	"ratio",
	"time_range",
	"progress",
]
_VALUE_RULES: dict[type[Value], Rule] = {
	Number: "number",
	Version: "version",
	Money: "money",
	Date: "date",
	Time: "time",
	Duration: "duration",
	DateTime: "datetime",
	Percent: "percent",
	Temperature: "temperature",
	Ratio: "ratio",
}
ALL_RULES: frozenset[Rule] = frozenset((*_VALUE_RULES.values(), "time_range", "progress"))


def _is_horizontal_space(char: str) -> bool:
	return char.isspace() and char not in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def _dotted_version_before(text: str, index: int) -> bool:
	pos = index
	while pos > 0 and _is_horizontal_space(text[pos - 1]):
		pos -= 1
	dots = 0
	digits = 0
	while pos > 0:
		ch = text[pos - 1]
		if ch.isdecimal():
			digits += 1
			pos -= 1
		elif digits and ch in (".", "．"):
			dots += 1
			digits = 0
			pos -= 1
		else:
			break
	if not digits or not dots:
		return False
	if dots >= 2:
		return True
	while pos > 0 and text[pos - 1] in " :：":
		pos -= 1
	return (
		pos > 0
		and text[pos - 1] in ("v", "V")
		and (pos == 1 or not (text[pos - 2].isascii() and (text[pos - 2].isalnum() or text[pos - 2] == "_")))
	)


def scan(
	text: str,
	*,
	currencies: Mapping[str, str] | None = None,
	enabled_rules: Collection[Rule] | None = None,
	preserve_unicode_numbers: bool = False,
) -> Iterator[Span]:
	"""Yield nonoverlapping source spans with exclusive ends, measured in Unicode code points.

	Copy gaps and spans with ``value=None`` unchanged; rejected candidates must not be rescanned.
	``preserve_unicode_numbers=True`` uses the conservative Kotlin-compatible recognition policy.
	Rule selection is validated when the iterator is consumed.
	"""
	if enabled_rules is not None:
		if isinstance(enabled_rules, str):
			raise TypeError("enabled_rules must be a collection of rule names, not a string")
		enabled_rules = frozenset(enabled_rules)
		unknown = enabled_rules - ALL_RULES
		if unknown:
			raise ValueError(f"Unknown normalization rules: {', '.join(sorted(unknown))}")
		if enabled_rules == ALL_RULES:
			enabled_rules = None
	if (enabled_rules is not None and not enabled_rules) or not _DIGIT.search(text):
		if text:
			yield Span(0, len(text), None)
		return
	currencies = currencies if currencies is not None else {}
	quantity_protected_until = 0
	version_protected_until = 0
	for match in (HOST_TOKENS if preserve_unicode_numbers else TOKENS).finditer(text):
		start, end = match.span()
		kind = match.lastgroup or "plain"
		if kind == "unicode_number":
			kind = "number"
		if kind == "space":
			continue
		if kind in ("plain", "newline", "protected"):
			if kind == "protected" and start < quantity_protected_until:
				slash = _SLASH_NUMERIC.fullmatch(match[0])
				slash_tail = _PERCENT_TAIL.match(text, end - len(slash["pending"] or "")) if slash else None
				if slash_tail:
					quantity_protected_until = max(quantity_protected_until, slash_tail.end())
			yield Span(start, end, None)
			continue
		in_quantity_chain = start < quantity_protected_until
		in_version_chain = start < version_protected_until
		in_protected_range = in_quantity_chain or in_version_chain
		is_numeric_operand = kind in ("percent", "temperature", "number", "integer")
		percent_tail = (
			_PERCENT_TAIL.match(text, end)
			if kind in ("percent", "temperature", "time", "duration")
			or (in_quantity_chain and is_numeric_operand)
			else None
		)
		if percent_tail:
			quantity_protected_until = max(quantity_protected_until, percent_tail.end())
		value = (
			None
			if in_protected_range
			else Number(match[0])
			if kind == "integer"
			else parse(kind, match[0], text[max(0, start - 24) : start], currencies)
		)
		left = text[start - 1] if start else ""
		right = text[end : end + 1]
		boundary = start
		while boundary and _is_horizontal_space(text[boundary - 1]):
			boundary -= 1
		preceding = text[boundary - 1 : boundary] if boundary else ""
		if kind == "money" and _MONEY_TAIL.match(text, end):
			value = None
		if isinstance(value, (Number, Version)):
			version_prefix = (
				isinstance(value, Version)
				and left in ("v", "V")
				and (
					start == 1
					or not (
						text[start - 2].isascii() and (text[start - 2].isalnum() or text[start - 2] == "_")
					)
				)
			)
			if (left and (left.isascii() and left.isalpha() or left == "_") and not version_prefix) or (
				right
				and (right.isascii() and right.isalpha() or right == "_")
				# Data-unit suffixes do not turn their preceding number into an identifier.
				and not (
					isinstance(value, Number) and left not in ("/", "\\") and _DATA_UNIT.match(text, end)
				)
			):
				value = None
			elif left and left in ".．/\\@%％‰$¥￥€£" or right in ("@", "%", "％", "‰"):
				value = None
			elif left in (",", ":", "：") and start > 1 and text[start - 2].isdecimal():
				value = None
			elif isinstance(value, Number) and _SCALE_SUFFIX.match(text, end):
				value = None
			elif isinstance(value, Number) and _MERIDIEM_TAIL.match(text, end):
				value = None
		elif (
			value is not None
			and not isinstance(value, Money)
			and any(char and (char.isascii() and char.isalpha() or char == "_") for char in (left, right))
		):
			value = None
		if isinstance(value, (Time, Duration, Ratio, DateTime)) and (
			percent_tail or _SEMANTIC_TAIL.match(text, end) or left in (".", "．", "/", "\\", "@")
		):
			value = None
		if isinstance(value, (Time, Duration)) and preceding in (
			"-",
			"+",
			"－",
			"＋",
			"−",
			"–",
			"—",
			"~",
			"～",
		):
			value = None
		if isinstance(value, Version) or in_version_chain:
			version_tail = _VERSION_TAIL.match(text, end)
			if version_tail:
				version_protected_until = max(version_protected_until, version_tail.end())
				value = None
		if isinstance(value, Version):
			if preceding in ("-", "+", "－", "＋", "−", "–", "—", "~", "～") and not (
				preceding == "-"
				and boundary == start
				and boundary > 1
				and text[boundary - 2].isascii()
				and text[boundary - 2].isalnum()
				and not _dotted_version_before(text, boundary - 1)
			):
				value = None
			else:
				label_pos = start
				while label_pos and text[label_pos - 1] in " :：":
					label_pos -= 1
				if (
					label_pos
					and text[label_pos - 1] in ("v", "V")
					and (
						label_pos == 1
						or not (
							text[label_pos - 2].isascii()
							and (text[label_pos - 2].isalnum() or text[label_pos - 2] == "_")
						)
					)
				):
					v_boundary = label_pos - 1
					while v_boundary and _is_horizontal_space(text[v_boundary - 1]):
						v_boundary -= 1
					v_preceding = text[v_boundary - 1 : v_boundary] if v_boundary else ""
					if v_preceding in (
						"-",
						"+",
						"－",
						"＋",
						"−",
						"–",
						"—",
						"~",
						"～",
					) and _dotted_version_before(text, v_boundary - 1):
						value = None
		if isinstance(value, (Date, DateTime)) and (
			left in ("-", "+", "－", "＋", "−", "–", "—", ":", "=", "#")
			or right in ("/", "\\", ":", "：", "-", "+", "－", "＋", "−", "–", "—", "=", "#")
			or right == "."
			and end + 1 < len(text)
			and text[end + 1].isalnum()
		):
			value = None
		if isinstance(value, (Percent, Temperature)) and (
			percent_tail or preceding and preceding in "+-－−＋–—~～/／"
		):
			value = None
		if (
			value is not None
			and not isinstance(value, (Number, Version))
			and (left in ("@", "%", "％", "‰", "/", "\\") or right in ("@", "%", "％", "‰", "\\"))
		):
			value = None
		temperature_sign = (
			kind == "temperature"
			and left.isalnum()
			and not left.isdecimal()
			and not (left == "度" and start > 1 and text[start - 2].isdecimal())
		)
		if match[0][0] in "+＋-－−" and (
			left
			and (left.isalnum() or left in "_+＋-－−%％‰℃℉")
			and not temperature_sign
			or preceding
			and preceding in "%％‰℃℉"
		):
			value = None
		if (
			preserve_unicode_numbers
			and kind != "money"
			and (
				any(char.isdecimal() and not char.isascii() for char in match[0])
				or any(char in "．，／－＋−–—" for char in match[0])
			)
		):
			value = None
		if enabled_rules is not None and value is not None:
			rule = (
				(
					"money"
					if isinstance(value.first, Money)
					else "time_range"
					if value.relation == "to"
					else "progress"
				)
				if isinstance(value, Pair)
				else _VALUE_RULES[type(value)]
			)
			if rule not in enabled_rules:
				value = None
		yield Span(start, end, value)


def normalize(
	text: str,
	locale: str,
	*,
	currencies: Mapping[str, str] | None = None,
	spell_from: int = 17,
	preserve_integers: bool = False,
	enabled_rules: Collection[Rule] | None = None,
	preserve_unicode_numbers: bool = False,
) -> str:
	"""Read recognized expressions in one language, preserving rejected text and punctuation.

	``currencies`` resolves ambiguous symbols independently of the output locale.
	``spell_from`` counts ordinary integer digits; fractions and version components always spell.
	Set both preservation flags to True for Kotlin's policy: keep short ordinary integers and
	unsupported Unicode numeric forms, while retaining explicit money/date/time readings.
	See docs/integration.md for rule selection and caller annotation precedence.
	"""
	language = language_for(locale)
	parts: list[str] = []
	cursor = 0
	for span in scan(
		text,
		currencies=currencies,
		enabled_rules=enabled_rules,
		preserve_unicode_numbers=preserve_unicode_numbers,
	):
		parts.append(text[cursor : span.start])
		parts.append(
			text[span.start : span.end]
			if span.value is None
			else separate_words(
				read_value(span.value, language, spell_from, preserve_integers),
				text[span.start - 1 : span.start] if span.start else "",
				text[span.end : span.end + 1],
			)
		)
		cursor = span.end
	parts.append(text[cursor:])
	return "".join(parts)
