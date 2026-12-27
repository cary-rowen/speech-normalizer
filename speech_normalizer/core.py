"""Public scanning and normalization operations."""

from collections.abc import Callable, Collection, Iterator, Mapping
import re
from typing import Literal

from .parsing import VERSION_CONTEXT, NUMBER, parse, parse_ipv4_host
from .money import INVALID_TAIL, SPACE_POSSESSIVE, CURRENCY, UNIT_END, SCALES, ENDPOINT_PATTERN
from .recognize import AMOUNT, COMPOUND_PARTS, HOST_TOKENS, TOKENS, ascii_digits
from .values import (
	Date,
	DateTime,
	Duration,
	Money,
	IPv4,
	DottedNumber,
	Number,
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
_IPV4_HOST_IN_TEXT = re.compile(r"\.[0-9]{1,3}+\.[0-9]{1,3}+\.[0-9]")
_SCALE_SUFFIX = re.compile(r"\s*+[十百千万亿兆萬億]")
_ENGLISH_SCALE = re.compile(rf"{SPACE_POSSESSIVE}(?ai:thousand|million|billion|trillion)(?![A-Za-z])")
_SEMANTIC_TAIL = re.compile(
	rf"(?:[.,．][.．]?\d|{SPACE_POSSESSIVE}(?:[:：/／\\+＋－–—−~-]{SPACE_POSSESSIVE}\d|[:：～]|[%％‰°℃℉$¥￥€£]|[^\W\d_]))"
)
_MONEY_TAIL = re.compile(INVALID_TAIL)
_VERSION_TAIL = re.compile(
	rf"(?:{SPACE_POSSESSIVE}[-+＋－−–—~～]{SPACE_POSSESSIVE}(?:[vV][ :：]*+)?\d++(?:[.．]\d++)++)++"
)
_PERCENT_TAIL = re.compile(
	rf"(?:{SPACE_POSSESSIVE}[%％‰°℃℉])?(?:[\\@#]|[.．][.．]?\d|{SPACE_POSSESSIVE}[/／+＋\-－−–—~～](?:{SPACE_POSSESSIVE}[+＋\-－−–—])*+{SPACE_POSSESSIVE}[.．]?\d)"
)
_SLASH_OPERAND = r"[+＋\-－−–—]?[.．]?\d++(?:[.,．]\d++)*+[%％‰°℃℉]?"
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
	"ipv4",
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
	DottedNumber: "number",
	Version: "version",
	IPv4: "ipv4",
	Money: "money",
	Date: "date",
	Time: "time",
	Duration: "duration",
	DateTime: "datetime",
	Percent: "percent",
	Temperature: "temperature",
	Ratio: "ratio",
}
_NUMERIC_TYPES = (Number, DottedNumber, Version, IPv4)
_DOTTED_TYPES = (DottedNumber, Version, IPv4)
ALL_RULES: frozenset[Rule] = frozenset((*_VALUE_RULES.values(), "time_range", "progress"))


def _is_horizontal_space(char: str) -> bool:
	return char.isspace() and char not in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def _valid_colon_label(text: str, start: int) -> bool:
	pos = start - 1
	has_non_hex_letter = False
	while pos > 0:
		ch = text[pos - 1]
		if ch.isalnum() or ch in "_.-":
			if ch.isalpha() and ch not in "abcdefABCDEF":
				has_non_hex_letter = True
			pos -= 1
		else:
			break
	return has_non_hex_letter and (pos == 0 or text[pos - 1] != ":")


def _has_unsupported_unicode(raw: str) -> bool:
	if raw.isascii():
		return False
	return any(char.isdecimal() and not char.isascii() for char in raw) or any(
		char in "．，／－＋−–—" for char in raw
	)


def _invalid_degree_boundary(text: str, preceding: str, after: int, following: str) -> bool:
	next_char = text[after + 1 : after + 2]
	return bool(
		preceding
		and (preceding in "*×÷^=°" or preceding.isalnum() and not preceding.isalpha())
		or following
		and (
			"A" <= following <= "Z"
			and not (next_char.isascii() and (next_char.isalnum() or next_char == "_"))
			or following == "_"
			or following.isalnum()
			and not following.isalpha()
			or following in "/／\\%％‰°℃℉+＋-－−–—~～*×÷^="
		)
	)


def _slash_operand(
	text: str,
	end: int,
	currencies: Mapping[str, str],
	preserve_unicode_numbers: bool,
) -> tuple[int, int, Number | None, int] | None:
	slash_pos = end
	while slash_pos < len(text) and _is_horizontal_space(text[slash_pos]):
		slash_pos += 1
	if (
		slash_pos >= len(text)
		or text[slash_pos] != "/"
		or slash_pos + 1 >= len(text)
		or not text[slash_pos + 1].isdecimal()
	):
		return None
	rhs_start = slash_pos + 1
	rhs = next(
		_scan(
			text,
			currencies,
			None,
			preserve_unicode_numbers,
			allow_slash=False,
			limit_one=True,
			min_start=rhs_start,
		),
		None,
	)
	if rhs is None:
		return slash_pos, rhs_start, None, rhs_start
	rhs_end = rhs.end
	rhs_right = text[rhs_end : rhs_end + 1]
	next_pos = rhs_end
	while next_pos < len(text) and _is_horizontal_space(text[next_pos]):
		next_pos += 1
	next_ch = text[next_pos : next_pos + 1]
	slash_tail = (
		_PERCENT_TAIL.match(text, rhs_end)
		if rhs_right and (not _is_horizontal_space(rhs_right) or next_ch in "-－−–—~～")
		else None
	)
	if (
		rhs.start == rhs_start
		and isinstance(rhs.value, Number)
		and rhs_right not in ("/", "／", "\\")
		and not (
			rhs_right in (".", "．")
			and rhs_end + 1 < len(text)
			and (text[rhs_end + 1].isalnum() or text[rhs_end + 1] in "_.．")
		)
		and slash_tail is None
	):
		return slash_pos, rhs_end, rhs.value, rhs_end
	return slash_pos, rhs_end, None, slash_tail.end() if slash_tail is not None else rhs_end


_PLAIN_FIELDS = re.compile(r"\d++(?:[ \t]*+[:：][ \t]*+\d++)++")
_YEAR_LAST = re.compile(r"\d{1,2}([-/])\d{1,2}\1\d{4}")
_MONEY_UNIT = re.compile(CURRENCY + UNIT_END)
_FIELD = re.compile(r"\d+")
_AMOUNT = re.compile(AMOUNT)


def _compound_values(raw: str, currencies: Mapping[str, str]) -> list[Span] | None:
	parts = COMPOUND_PARTS.fullmatch(raw)
	if parts is None or parts[2].strip() not in ("-", "–", "—", "~", "～"):
		return None
	if parts[2].endswith("-") and parts[3][0] in "+＋-－−":
		return None
	values: list[Value] = []
	for index in (1, 3):
		piece = parts[index]
		kind = (
			"number"
			if NUMBER.fullmatch(ascii_digits(piece))
			else "percent"
			if piece[-1] in "%％‰"
			else "temperature"
			if piece[-1] in "°℃℉"
			else "money"
		)
		value = parse(kind, piece, "", currencies)
		if not isinstance(value, (Number, Money, Percent, Temperature)):
			return None
		values.append(value)
	first, last = values
	if isinstance(first, Money) and isinstance(last, Money):
		a, b = (
			ENDPOINT_PATTERN.fullmatch(ascii_digits(parts[1])),
			ENDPOINT_PATTERN.fullmatch(ascii_digits(parts[3])),
		)
		if (
			a
			and b
			and SCALES.get((a[5] or "").lower(), 0) != SCALES.get((b[5] or "").lower(), 0)
			and not (a[6] and b[6])
		):
			return None
	if isinstance(first, Percent) and isinstance(last, Percent) and parts[1][-1] != parts[3][-1]:
		return None

	def unit(value: Value) -> str | None:
		if isinstance(value, Money):
			return value.currency
		if isinstance(value, Percent):
			return "‰" if value.per_mille else "%"
		if isinstance(value, Temperature):
			return value.unit
		return None

	first_unit, last_unit = unit(first), unit(last)
	if first_unit != last_unit:
		if first_unit is not None or last_unit is None:
			return None
		amount = _AMOUNT.match(parts[3])
		if (
			amount is None
			or _SCALE_SUFFIX.match(parts[3], amount.end())
			or _ENGLISH_SCALE.match(parts[3], amount.end())
		):
			return None
		last = parse("number", amount[0], "", currencies)
		if not isinstance(last, Number):
			return None
		return [Span(0, parts.end(1), first), Span(parts.start(3), parts.start(3) + amount.end(), last)]
	return [Span(0, parts.end(1), first), Span(parts.start(3), len(raw), last)]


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
	yield from _scan(
		text,
		currencies if currencies is not None else {},
		enabled_rules,
		preserve_unicode_numbers,
	)


def _scan(
	text: str,
	currencies: Mapping[str, str],
	enabled_rules: frozenset[Rule] | None,
	preserve_unicode_numbers: bool,
	*,
	allow_slash: bool = True,
	limit_one: bool = False,
	min_start: int = 0,
) -> Iterator[Span]:
	protected_until = 0
	has_ipv4_protected = not limit_one and _IPV4_HOST_IN_TEXT.search(text) is not None
	check_slash = allow_slash and "/" in text
	pattern = HOST_TOKENS if preserve_unicode_numbers else TOKENS
	pos = min_start
	while pos < len(text):
		for match in pattern.finditer(text, pos):
			start, end = match.span()
			raw = match[0]
			kind = match.lastgroup or "plain"
			if kind == "unicode_number":
				kind = "number"
			if kind == "space":
				continue
			before = text[max(min_start, start - 24) : start] if kind != "integer" else ""
			left = text[start - 1] if start > min_start else ""
			right = text[end : end + 1]
			if start < protected_until and kind == "protected":
				slash = _SLASH_NUMERIC.fullmatch(raw)
				tail = _PERCENT_TAIL.match(text, end - len(slash["pending"] or "")) if slash else None
				if tail:
					protected_until = max(protected_until, tail.end())
			if kind in ("plain", "newline", "protected"):
				if kind == "protected" and has_ipv4_protected and start >= protected_until:
					extracted = (
						parse_ipv4_host(raw)
						if raw[0].isascii() and (raw[0].isdigit() or "://" in raw)
						else None
					)
					if extracted is not None:
						host, protected_end = extracted
						if host.start or not (
							left in ("%", "％", "‰", "$", "¥", "￥", "€", "£")
							or right in ("%", "％", "‰")
							or left == ":"
							and not _valid_colon_label(text, start)
							or VERSION_CONTEXT.search(before)
						):
							if host.start:
								yield Span(start, start + host.start, None)
							yield Span(
								start + host.start,
								start + host.end,
								host.value if enabled_rules is None or "ipv4" in enabled_rules else None,
							)
							if host.end < len(raw):
								yield Span(start + host.end, end, None)
							if limit_one:
								return
							continue
				yield Span(start, end, None)
				if limit_one:
					return
				continue
			preceding, following, after = left, right, end
			# Unsigned integer matches only use immediate neighbors, not distant unit/sign context.
			if kind != "integer":
				boundary = start
				while boundary > min_start and _is_horizontal_space(text[boundary - 1]):
					boundary -= 1
				preceding = text[boundary - 1 : boundary] if boundary > min_start else ""
				while after < len(text) and _is_horizontal_space(text[after]):
					after += 1
				following = text[after : after + 1]
			plain_fields = (
				start >= protected_until
				and kind in ("time", "ratio")
				and _PLAIN_FIELDS.fullmatch(raw) is not None
			)
			value = (
				None
				if start < protected_until or plain_fields
				else Number(raw)
				if kind == "integer"
				else parse(kind, raw, before, currencies)
			)
			pieces = None
			if start >= protected_until:
				if kind == "compound":
					pieces = _compound_values(raw, currencies)
				elif value is None and (plain_fields or kind == "date" and _YEAR_LAST.fullmatch(raw)):
					pieces = [Span(m.start(), m.end(), Number(m[0])) for m in _FIELD.finditer(raw)]
			temperature_sign = (
				(kind == "temperature" or pieces and isinstance(pieces[0].value, Temperature))
				and left.isalpha()
				and not (left == "度" and start > 1 and text[start - 2].isdecimal())
			)
			if (
				kind == "compound"
				and pieces
				and (
					isinstance(pieces[-1].value, Money)
					or pieces[-1].end < len(raw)
					and raw[-1] not in "%％‰°℃℉"
				)
			):
				money_tail = _MONEY_TAIL.match(text, end)
				if money_tail:
					protected_until = max(protected_until, money_tail.end())
					pieces = None
			tail = _PERCENT_TAIL.match(text, end) if kind == "compound" else None
			if tail:
				protected_until = max(protected_until, tail.end())
				pieces = None
			version_tail = (
				_VERSION_TAIL.match(text, end)
				if "." in raw and (kind == "compound" or start < protected_until <= end)
				else None
			)
			if version_tail:
				protected_until = max(protected_until, version_tail.end())
				pieces = None
			colon_tail = (
				right in (":", "：")
				and end + 1 < len(text)
				and (
					text[end + 1].isascii()
					and (text[end + 1].isalnum() or text[end + 1] == "_")
					or text[end + 1].isdecimal()
					or text[end + 1] in "+＋-－−.．:：$¥￥€£"
				)
			)
			if pieces is not None:
				pending_operator = False
				if kind == "compound" and following and following in "-–—~～":
					tail_start = after + 1
					while tail_start < len(text) and _is_horizontal_space(text[tail_start]):
						tail_start += 1
					pending_operator = (
						tail_start == len(text)
						or text[tail_start] in ")]}）］｝】〉》」』，。；！？.,;!?"
						or following != "—"
						and text[tail_start] in "-–~～\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
					)
				if limit_one:
					yield Span(start, end, None)
					return
				# Splitting never promotes a suffix or reinterprets an identifier's interior.
				if (
					left
					and (left.isascii() and left.isalpha() or left in "_.．/／\\@%％‰$¥￥€£+－−~～")
					or raw[0] in "+＋-－−"
					and left
					and left.isalnum()
					and not temperature_sign
					or left == "-"
					and start > 1
					and text[start - 2].isascii()
					and text[start - 2].isalnum()
					or left == ":"
					and not _valid_colon_label(text, start)
					or right
					and (right.isascii() and right.isalpha() or right == "_")
					and not _DATA_UNIT.match(text, end)
					or right
					and right in "@%％‰°℃℉／\\+－−~～$¥￥€£"
					or right == "/"
					and not (raw[-1].isalpha() and text[end + 1 : end + 2].isalpha())
					or colon_tail
					or pending_operator
					or isinstance(pieces[0].value, (Percent, Temperature))
					and (preceding and preceding in "+-－−＋–—~～/／" or left in ("°", "℃", "℉"))
					or raw.endswith("°")
					and _invalid_degree_boundary(text, preceding, after, following)
					or _MONEY_UNIT.match(text, end)
					or right in (".", "．")
					and end + 1 < len(text)
					and (text[end + 1].isalnum() or text[end + 1] in "_.．")
					or _SCALE_SUFFIX.match(text, end)
					or _ENGLISH_SCALE.match(text, end)
					or _MERIDIEM_TAIL.match(text, end)
					or VERSION_CONTEXT.search(before)
					and "." in raw
					or preserve_unicode_numbers
					and any(
						not isinstance(p.value, Money) and _has_unsupported_unicode(raw[p.start : p.end])
						for p in pieces
					)
				):
					pieces = None
				else:
					for piece in pieces:
						v = piece.value
						if (
							v is not None
							and enabled_rules is not None
							and _VALUE_RULES[type(v)] not in enabled_rules
						):
							v = None
						yield Span(start + piece.start, start + piece.end, v)
					if limit_one:
						return
					continue
			if colon_tail and kind in ("compound", "date"):
				protected_until = max(protected_until, end)
				while protected_until < len(text) and (
					text[protected_until].isalnum()
					or text[protected_until] in "._．-+－＋−–—~～/:：／\\%％‰°℃℉$¥￥€£"
				):
					protected_until += 1
			if kind == "compound":
				value = None
			percent_tail = (
				_PERCENT_TAIL.match(text, end)
				if kind in ("percent", "temperature", "time", "duration", "compound")
				or start < protected_until
				and kind in ("number", "integer")
				else None
			)
			if percent_tail:
				protected_until = max(protected_until, percent_tail.end())
			if kind == "money" and _MONEY_TAIL.match(text, end):
				value = None
			if isinstance(value, _NUMERIC_TYPES):
				version_prefix = (
					isinstance(value, Version)
					and left in ("v", "V")
					and (
						start == min_start + 1
						or not (
							text[start - 2].isascii()
							and (text[start - 2].isalnum() or text[start - 2] == "_")
						)
					)
				)
				if (
					left
					and (left.isascii() and left.isalpha() or left == "_")
					and not version_prefix
					or right
					and (right.isascii() and right.isalpha() or right == "_")
					and not (
						isinstance(value, Number) and left not in ("/", "\\") and _DATA_UNIT.match(text, end)
					)
				):
					value = None
				elif left and left in ".．/／\\@%％‰$¥￥€£" or right in ("@", "%", "％", "‰"):
					value = None
				elif left == "-" and start > 1 and text[start - 2].isascii() and text[start - 2].isalnum():
					value = None
				elif left in (",", ":", "：") and start > min_start + 1 and text[start - 2].isdecimal():
					value = None
				elif isinstance(value, Number) and (
					_SCALE_SUFFIX.match(text, end) or _MERIDIEM_TAIL.match(text, end)
				):
					value = None
			elif (
				value is not None
				and kind != "money"
				and any(ch and (ch.isascii() and ch.isalpha() or ch == "_") for ch in (left, right))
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
			if isinstance(value, _DOTTED_TYPES):
				tail = _VERSION_TAIL.match(text, end)
				if tail:
					protected_until = max(protected_until, tail.end())
					value = None
			if isinstance(value, _DOTTED_TYPES) and (
				preceding in ("-", "+", "－", "＋", "−", "–", "—", "~", "～")
				or left == ":"
				and not _valid_colon_label(text, start)
				or right
				and right in "-+－＋−–—~～_:：/／\\"
				or right in (".", "．")
				and end + 1 < len(text)
				and (text[end + 1].isalnum() or text[end + 1] in "_.．")
			):
				value = None
				protected_until = max(protected_until, end)
				while protected_until < len(text) and (
					text[protected_until].isalnum() or text[protected_until] in "._．-+－＋−–—~～/:：／\\"
				):
					protected_until += 1
			if isinstance(value, (Date, DateTime)) and (
				left in ("-", "+", "－", "＋", "−", "–", "—", ":", "=", "#")
				or right in ("/", "\\", ":", "：", "-", "+", "－", "＋", "−", "–", "—", "=", "#")
				or right == "."
				and end + 1 < len(text)
				and text[end + 1].isalnum()
			):
				value = None
			if kind == "date" and value is None:
				tail = _PERCENT_TAIL.match(text, end)
				if tail:
					protected_until = max(protected_until, tail.end())
			if isinstance(value, (Percent, Temperature)) and (
				percent_tail or preceding and preceding in "+-－−＋–—~～/／" or left in ("°", "℃", "℉")
			):
				value = None
			if (
				value is not None
				and not isinstance(value, _NUMERIC_TYPES)
				and (left in ("@", "%", "％", "‰", "/", "\\") or right in ("@", "%", "％", "‰", "\\"))
			):
				value = None
			if (
				kind == "temperature"
				and raw.endswith("°")
				and _invalid_degree_boundary(text, preceding, after, following)
			):
				value = None
			if raw[0] in "+＋-－−" and (
				left
				and (left.isalnum() or left in "_+＋-－−%％‰°℃℉")
				and not temperature_sign
				or preceding
				and preceding in "%％‰°℃℉"
			):
				value = None
			if (
				preserve_unicode_numbers
				and value is not None
				and kind != "money"
				and _has_unsupported_unicode(raw)
			):
				value = None
			if (
				check_slash
				and isinstance(value, Number)
				and end < len(text)
				and (text[end] == "/" or _is_horizontal_space(text[end]))
			):
				slash = _slash_operand(text, end, currencies, preserve_unicode_numbers)
				if slash is not None:
					slash_pos, rhs_end, rhs_value, protected_end = slash
					if rhs_value is not None:
						number_enabled = enabled_rules is None or "number" in enabled_rules
						yield Span(start, end, value if number_enabled else None)
						yield Span(slash_pos, slash_pos + 1, None)
						yield Span(slash_pos + 1, rhs_end, rhs_value if number_enabled else None)
						pos = rhs_end
						break
					if slash_pos == end:
						value = None
						protected_until = max(protected_until, protected_end)
			if (
				enabled_rules is not None
				and value is not None
				and _VALUE_RULES[type(value)] not in enabled_rules
			):
				value = None
			yield Span(start, end, value)
			if limit_one:
				return
		else:
			break


def normalize(
	text: str,
	locale: str,
	*,
	currencies: Mapping[str, str] | None = None,
	spell_from: int = 17,
	preserve_integers: bool = False,
	enabled_rules: Collection[Rule] | None = None,
	preserve_unicode_numbers: bool = False,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	"""Read recognized expressions in one language, preserving rejected text and punctuation.

	``currencies`` resolves ambiguous symbols independently of the output locale.
	``spell_from`` counts ordinary integer digits; fractions and version components always spell.
	Set both preservation flags to True for Kotlin's policy: keep short ordinary integers and
	unsupported Unicode numeric forms, while retaining explicit money/date/time readings.
	``spell_digits``, when provided, formats each nonempty ASCII digit sequence spelled digit by
	digit instead of the default language words.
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
				read_value(span.value, language, spell_from, preserve_integers, spell_digits),
				text[span.start - 1 : span.start] if span.start else "",
				text[span.end : span.end + 1],
			)
		)
		cursor = span.end
	parts.append(text[cursor:])
	return "".join(parts)
