"""Public scanning and normalization operations."""

from collections.abc import Collection, Iterator, Mapping
import re
from typing import Literal

from .parsing import parse
from .recognize import TOKENS, ascii_digits
from .values import Date, DateTime, Duration, Money, Number, Pair, Percent, Ratio, Span, Time, Value, Version
from .verbalize import language_for, read_value

_DIGIT = re.compile(r"\d")
_DATA_UNIT = re.compile(
	r"(?:[kmgtpezy]i?)?(?:bits?|bytes?|b)(?:/s|ps)?(?![a-z0-9_/\\]|\.[a-z0-9_])",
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
	Ratio: "ratio",
}
ALL_RULES: frozenset[Rule] = frozenset((*_VALUE_RULES.values(), "time_range", "progress"))


def scan(
	text: str,
	*,
	currencies: Mapping[str, str] | None = None,
	enabled_rules: Collection[Rule] | None = None,
) -> Iterator[Span]:
	"""Yield ordered source spans; preserve whitespace gaps and spans whose value is None."""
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
	for match in TOKENS.finditer(text):
		start, end = match.span()
		kind = match.lastgroup or "plain"
		if kind == "space":
			continue
		if kind in ("plain", "newline", "protected"):
			yield Span(start, end, None)
			continue
		value = (
			Number(ascii_digits(match[0]))
			if kind == "integer"
			else parse(kind, match[0], text[max(0, start - 24) : start], currencies)
		)
		left = text[start - 1] if start else ""
		right = text[end : end + 1]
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
			elif left == "." and start > 1 and text[start - 2].isascii() and text[start - 2].isalpha():
				value = None
			elif left in (":", "：") and start > 1 and text[start - 2].isdecimal():
				value = None
		elif (
			value is not None
			and not isinstance(value, Money)
			and any(char and (char.isascii() and char.isalpha() or char == "_") for char in (left, right))
		):
			value = None
		if enabled_rules is not None and value is not None:
			rule = (
				("time_range" if value.relation == "to" else "progress")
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
	enabled_rules: Collection[Rule] | None = None,
) -> str:
	"""Normalize one language, preserving unrecognized text and source punctuation."""
	language = language_for(locale)
	parts: list[str] = []
	cursor = 0
	for span in scan(text, currencies=currencies, enabled_rules=enabled_rules):
		parts.append(text[cursor : span.start])
		parts.append(
			text[span.start : span.end]
			if span.value is None
			else read_value(span.value, language, spell_from)
		)
		cursor = span.end
	parts.append(text[cursor:])
	return "".join(parts)
