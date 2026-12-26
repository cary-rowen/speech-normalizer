"""Public scanning and normalization operations."""

from collections.abc import Callable, Collection, Iterator, Mapping
import re
from typing import Literal

from .parsing import (
	NUMBER_RANGE_PARTS,
	PERCENT_RANGE_PARTS,
	VERSION_CONTEXT,
	parse,
	parse_version,
	parse_ipv4_host,
	range_endpoint,
)
from .money import INVALID_TAIL, SPACE_POSSESSIVE
from .recognize import AMOUNT, HOST_TOKENS, PERCENT, RANGE_OP, TOKENS
from .values import (
	Date,
	DateTime,
	Duration,
	Money,
	IPv4,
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
_IPV4_HOST_IN_TEXT = re.compile(r"\.[0-9]{1,3}+\.[0-9]{1,3}+\.[0-9]")
_SCALE_SUFFIX = re.compile(r"\s*+[十百千万亿兆萬億]")
_ENGLISH_SCALE = re.compile(rf"{SPACE_POSSESSIVE}(?ai:thousand|million|billion|trillion)(?![A-Za-z])")
_PERCENT_CHAIN_NEXT = re.compile(rf"{RANGE_OP}{AMOUNT}")
_PERCENT_CHAIN_UNIT = re.compile(rf"{SPACE_POSSESSIVE}{PERCENT}[\dA-Za-z_%％‰]*")
_RANGE_TAIL = re.compile(
	r"(?:[:：]\d++(?:[:：]\d++)*+|[点點时時]\d++分(?:\d++(?:[.．]\d++)?秒)?|月\d++(?:日|[号號](?![\u3400-\u9fff\uf900-\ufaff]))|年\d++月(?:\d++(?:日|[号號](?![\u3400-\u9fff\uf900-\ufaff])))?)"
)
_SEMANTIC_TAIL = re.compile(
	rf"(?:[.,．][.．]?\d|{SPACE_POSSESSIVE}(?:[:：/／\\+＋－–—−~-]{SPACE_POSSESSIVE}\d|[:：～]|[%％‰°℃℉$¥￥€£]|[^\W\d_]))"
)
_MONEY_TAIL = re.compile(INVALID_TAIL)
_VERSION_TAIL = re.compile(
	rf"{SPACE_POSSESSIVE}[-+＋－−–—~～]{SPACE_POSSESSIVE}(?:[vV][ :：]*+)?\d++(?:[.．]\d++)++"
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
_NUMERIC_TYPES = (Number, Version, IPv4)
_DOTTED_TYPES = (Version, IPv4)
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


def _percent_chain_end(text: str, start: int) -> tuple[int, bool]:
	pos = start
	while pos < len(text) and _is_horizontal_space(text[pos]):
		pos += 1
	if pos >= len(text) or text[pos] not in "-－−–—~～":
		return start, False
	cursor = start
	steps = 0
	while True:
		step = _PERCENT_CHAIN_NEXT.match(text, cursor)
		if step is None:
			break
		cursor = step.end()
		steps += 1
	if not steps:
		return start, False
	unit = _PERCENT_CHAIN_UNIT.match(text, cursor)
	if unit is not None:
		return unit.end(), True
	return cursor, False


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


def _range_plain_numbers(
	raw: str,
	start: int,
	before: str,
	preserve_unicode_numbers: bool,
	left: str,
	preceding: str,
) -> tuple[tuple[int, int, Number], tuple[int, int, Number]] | None:
	parts = NUMBER_RANGE_PARTS.fullmatch(raw)
	if parts is None:
		return None
	first_raw, sep_raw, last_raw = parts.groups()
	if preserve_unicode_numbers and (
		_has_unsupported_unicode(first_raw) or _has_unsupported_unicode(last_raw)
	):
		return None
	first = range_endpoint(first_raw)
	last = range_endpoint(last_raw)
	if first is None or last is None:
		return None
	if before and ("." in first or "." in last) and VERSION_CONTEXT.search(before):
		return None
	if sep_raw.strip() not in ("-", "–", "—", "~", "～"):
		return None
	if first_raw[0] in "+＋-－−" and (
		left and (left.isalnum() or left in "_+＋-－−%％‰°℃℉") or preceding and preceding in "%％‰°℃℉"
	):
		return None
	if last_raw[0] in "+＋-－−" and not (sep_raw and _is_horizontal_space(sep_raw[-1])):
		return None
	return (start, start + parts.end(1), Number(first)), (
		start + parts.start(3),
		start + len(raw),
		Number(last),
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
	quantity_protected_until = 0
	version_protected_until = 0
	percent_chain_checked_until = 0
	has_ipv4_protected = not limit_one
	ipv4_protected_checked = False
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
			if kind in ("plain", "newline", "protected"):
				if kind == "protected" and (has_ipv4_protected or start < quantity_protected_until):
					if start < quantity_protected_until:
						slash = _SLASH_NUMERIC.fullmatch(raw)
						slash_tail = (
							_PERCENT_TAIL.match(text, end - len(slash["pending"] or "")) if slash else None
						)
						if slash_tail:
							quantity_protected_until = max(quantity_protected_until, slash_tail.end())
					elif start >= version_protected_until:
						if not ipv4_protected_checked:
							ipv4_protected_checked = True
							if not _IPV4_HOST_IN_TEXT.search(text):
								has_ipv4_protected = False
								yield Span(start, end, None)
								continue
						extracted = (
							parse_ipv4_host(raw)
							if ("0" <= raw[0] <= "9" or (raw[0] >= "A" and "://" in raw))
							else None
						)
						if extracted is not None:
							host, protected_end = extracted
							if host.start == 0:
								left_ch = text[start - 1] if start else ""
								right_ch = text[end : end + 1]
								if (
									left_ch in ("%", "％", "‰", "$", "¥", "￥", "€", "£")
									or right_ch in ("%", "％", "‰")
									or (left_ch == ":" and not _valid_colon_label(text, start))
									or VERSION_CONTEXT.search(text[max(0, start - 24) : start])
								):
									extracted = None
							if extracted is not None:
								value = (
									host.value if (enabled_rules is None or "ipv4" in enabled_rules) else None
								)
								if host.start:
									yield Span(start, start + host.start, None)
								yield Span(start + host.start, start + host.end, value)
								if host.end < protected_end:
									yield Span(start + host.end, start + protected_end, None)
								if protected_end < len(raw):
									yield Span(start + protected_end, end, None)
								if limit_one:
									return
								continue
				yield Span(start, end, None)
				if limit_one:
					return
				continue
			in_quantity_chain = start < quantity_protected_until
			in_version_chain = start < version_protected_until
			in_protected_range = in_quantity_chain or in_version_chain
			restart = False
			if (
				not in_protected_range
				and kind == "number_range"
				and "." in raw
				and "-" in raw
				and VERSION_CONTEXT.search(text[max(min_start, start - 24) : start])
			):
				parts = NUMBER_RANGE_PARTS.fullmatch(raw)
				if (
					parts is not None
					and parts[2] == "-"
					and "." in parts[1]
					and "." not in parts[3]
					and "．" not in parts[3]
					and parse_version(parts[1], explicit=True) is not None
				):
					# Version suffixes resume at the hyphen under the ordinary number policy.
					raw = parts[1]
					end = start + len(raw)
					kind = "number"
					restart = True
			percent_tail = (
				_PERCENT_TAIL.match(text, end)
				if kind in ("percent", "percent_range", "temperature", "time", "duration", "number_range")
				or (
					in_quantity_chain
					and kind
					in ("percent", "percent_range", "temperature", "number", "number_range", "integer")
				)
				else None
			)
			if percent_tail:
				quantity_protected_until = max(quantity_protected_until, percent_tail.end())
			range_tail = (
				_RANGE_TAIL.match(text, end)
				if kind == "number_range" and end < len(text) and text[end] in ":：点點时時年月"
				else None
			)
			if range_tail:
				quantity_protected_until = max(quantity_protected_until, range_tail.end())
			if (
				not in_protected_range
				and kind == "number"
				and end >= percent_chain_checked_until
				and end < len(text)
				and (text[end] in "-－−–—~～" or _is_horizontal_space(text[end]))
			):
				chain_end, is_percent_chain = _percent_chain_end(text, end)
				if chain_end > percent_chain_checked_until:
					percent_chain_checked_until = chain_end
				if is_percent_chain:
					quantity_protected_until = max(quantity_protected_until, chain_end)
					in_protected_range = True
			before = (
				text[max(min_start, start - 24) : start]
				if kind != "integer" and not in_protected_range and start > min_start
				else ""
			)
			value = (
				None
				if in_protected_range
				else Number(raw)
				if kind == "integer"
				else parse(kind, raw, before, currencies)
			)
			left = text[start - 1] if start > min_start else ""
			right = text[end : end + 1]
			if kind == "integer":
				boundary = start
				preceding = ""
			else:
				boundary = start
				while boundary > min_start and _is_horizontal_space(text[boundary - 1]):
					boundary -= 1
				preceding = text[boundary - 1 : boundary] if boundary > min_start else ""
			if kind in ("number_range", "percent_range") or kind == "temperature" and raw.endswith("°"):
				after_boundary = end
				while after_boundary < len(text) and _is_horizontal_space(text[after_boundary]):
					after_boundary += 1
				following = text[after_boundary : after_boundary + 1] if after_boundary < len(text) else ""
			else:
				after_boundary = end
				following = ""
			pending_range = False
			if following and following in "-－−–—~～":
				tail_start = after_boundary + 1
				while tail_start < len(text) and _is_horizontal_space(text[tail_start]):
					tail_start += 1
				pending_range = (
					tail_start == len(text)
					or text[tail_start] in ")]}）］｝】〉》」』，。；！？,;!?"
					or following != "—"
					and text[tail_start] in "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"
				)
			if kind == "money" and _MONEY_TAIL.match(text, end):
				value = None
			range_boundary_ok = False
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
				elif left in (",", ":", "：") and start > min_start + 1 and text[start - 2].isdecimal():
					value = None
				elif isinstance(value, Number) and _SCALE_SUFFIX.match(text, end):
					value = None
				elif isinstance(value, Number) and _MERIDIEM_TAIL.match(text, end):
					value = None
			elif kind == "number_range":
				range_boundary_ok = not (
					(left and (left.isascii() and left.isalpha() or left == "_"))
					or (
						right
						and (right.isascii() and right.isalpha() or right == "_")
						and not (left not in ("/", "\\") and _DATA_UNIT.match(text, end))
					)
					or (left and left in ".．/\\@%％‰$¥￥€£°℃℉")
					or (right and right in "@%％‰\\°℃℉-－−–~～")
					or (
						right in (".", "．")
						and end + 1 < len(text)
						and (text[end + 1].isalnum() or text[end + 1] == "_")
					)
					or range_tail
					or (left in (",", ":", "：") and start > min_start + 1 and text[start - 2].isdecimal())
					or percent_tail
					or (preceding and preceding in "+-－−＋–—~～/／*×÷=")
					or (following and following in "=×÷*%％‰°℃℉")
					or pending_range
					or _SCALE_SUFFIX.match(text, end)
					or _ENGLISH_SCALE.match(text, end)
					or _MERIDIEM_TAIL.match(text, end)
				)
				if value is not None and not range_boundary_ok:
					value = None
			elif (
				value is not None
				and kind != "money"
				and any(char and (char.isascii() and char.isalpha() or char == "_") for char in (left, right))
			):
				value = None
			if (
				kind == "percent_range"
				and value is not None
				and (
					percent_tail
					or (preceding and preceding in "+-－−＋–—~～/／*×÷=")
					or (following and following in "=×÷*")
					or pending_range
					or (left and left in ".．$¥￥€£")
					or (left in (",", ":", "：") and start > 1 and text[start - 2].isdecimal())
					or (right and right in "°℃℉-－−–~～")
				)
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
			if isinstance(value, _DOTTED_TYPES) or in_version_chain:
				version_tail = _VERSION_TAIL.match(text, end)
				if version_tail:
					version_protected_until = max(version_protected_until, version_tail.end())
					value = None
			if isinstance(value, _DOTTED_TYPES):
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
				if isinstance(value, IPv4) and (
					left in ("-", "+", "－", "＋", "−", "–", "—", "~", "～", "／")
					or (left == ":" and not _valid_colon_label(text, start))
					or right
					in ("-", "+", "－", "＋", "−", "–", "—", "~", "～", "_", ":", "：", "/", "／", "\\")
					or right in (".", "．")
					and end + 1 < len(text)
					and (text[end + 1].isalnum() or text[end + 1] in "_.．")
				):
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
				percent_tail or preceding and preceding in "+-－−＋–—~～/／" or left in ("°", "℃", "℉")
			):
				value = None
			if (
				value is not None
				and not isinstance(value, _NUMERIC_TYPES)
				and (left in ("@", "%", "％", "‰", "/", "\\") or right in ("@", "%", "％", "‰", "\\"))
			):
				value = None
			# A separated unit symbol is ambiguous; a following word is ordinary prose.
			if kind == "temperature" and raw.endswith("°"):
				next_char = text[after_boundary + 1 : after_boundary + 2]
				if (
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
				):
					value = None
			temperature_sign = (
				kind == "temperature"
				and left.isalpha()
				and not (left == "度" and start > 1 and text[start - 2].isdecimal())
			)
			if raw[0] in "+＋-－−" and (
				left
				and (left.isalnum() or left in "_+＋-－−%％‰°℃℉")
				and not temperature_sign
				or preceding
				and preceding in "%％‰°℃℉"
			):
				value = None
			if preserve_unicode_numbers and value is not None:
				if kind == "percent_range":
					parts = PERCENT_RANGE_PARTS.fullmatch(raw)
					if (
						parts is None
						or _has_unsupported_unicode(parts[1])
						or _has_unsupported_unicode(parts[4])
						or (parts[2] is not None and parts[2].strip() != parts[5].strip())
					):
						value = None
				elif kind == "number_range":
					parts = NUMBER_RANGE_PARTS.fullmatch(raw)
					if (
						parts is None
						or _has_unsupported_unicode(parts[1])
						or _has_unsupported_unicode(parts[3])
					):
						value = None
				elif kind != "money" and _has_unsupported_unicode(raw):
					value = None
			if (
				not in_protected_range
				and not limit_one
				and kind == "number_range"
				and value is None
				and range_boundary_ok
				and right not in ("/", "／")
			):
				plain_pair = _range_plain_numbers(
					raw, start, before, preserve_unicode_numbers, left, preceding
				)
				if plain_pair is not None:
					(first_start, first_end, first_val), (last_start, last_end, last_val) = plain_pair
					number_enabled = enabled_rules is None or "number" in enabled_rules
					yield Span(first_start, first_end, first_val if number_enabled else None)
					yield Span(first_end, last_start, None)
					yield Span(last_start, last_end, last_val if number_enabled else None)
					continue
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
						quantity_protected_until = max(quantity_protected_until, protected_end)
			if enabled_rules is not None and value is not None:
				rule = (
					(
						"money"
						if isinstance(value.first, Money)
						else "percent"
						if isinstance(value.first, Percent)
						else "number"
						if isinstance(value.first, Number)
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
			if limit_one:
				return
			if restart:
				pos = end
				break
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
