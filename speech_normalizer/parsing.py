"""Validate recognized expressions without choosing a spoken language."""

from collections.abc import Mapping
from decimal import Decimal
import re
import unicodedata

from .money import parse_money, SPACE_POSSESSIVE
from .recognize import ascii_digits
from .values import (
	IPv4,
	Span,
	Date,
	DateTime,
	Duration,
	Number,
	Pair,
	Percent,
	Ratio,
	Temperature,
	Time,
	Value,
	Version,
)

_NUMBER = re.compile(r"[+-]?(?:(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)")
PERCENT_RANGE_PARTS = re.compile(
	rf"([+＋\-－−]?(?:\d++(?:[,.．]\d++)*+|[.．]\d++))({SPACE_POSSESSIVE}[%％‰])?"
	rf"({SPACE_POSSESSIVE}[-－−–—~～]{SPACE_POSSESSIVE})"
	rf"([+＋\-－−]?(?:\d++(?:[,.．]\d++)*+|[.．]\d++))({SPACE_POSSESSIVE}[%％‰])"
)
NUMBER_RANGE_PARTS = re.compile(
	rf"([+＋\-－−]?(?:\d++(?:[,.．]\d++)*+|[.．]\d++))"
	rf"({SPACE_POSSESSIVE}[-－−–—~～]{SPACE_POSSESSIVE})"
	rf"([+＋\-－−]?(?:\d++(?:[,.．]\d++)*+|[.．]\d++))"
)
VERSION_CONTEXT = re.compile(r"(?:版本|(?<![A-Za-z0-9_])(?ai:version|build|release|v))[ :：]*$")
_DURATION = re.compile(
	rf"(?:时长|時長|用时|用時|耗时|耗時|剩余(?:时间)?|剩餘(?:時間)?|已播放|倒计时|倒計時|播放进度|播放進度|(?<![A-Za-z0-9_])(?ai:duration|elapsed|remaining|countdown))[ :：]*{SPACE_POSSESSIVE}$"
)
_RATIO = re.compile(r"(?:比例|比值|比分|(?<![A-Za-z0-9_])(?ai:ratio|score|odds))[ :：]*$")
_TIME = re.compile(
	r"([0-9]{1,3})(?:[:.]([0-9]{2})(?::([0-9]{2}(?:\.[0-9]+)?))?)?(?:\s*([ap])\.?m\.?)?(?:\s*(z|[+-][0-9]{2}:[0-9]{2}))?",
	re.IGNORECASE,
)


IPV4_ENDPOINT = re.compile(r"([0-9]{1,3}(?:\.[0-9]{1,3}){3})(?::(0|[1-9][0-9]{0,4})|/(0|[1-9][0-9]?))")
IPV4_URI = re.compile(
	r"\A[A-Za-z][A-Za-z0-9+.-]*+://(?:[^/?#@\s]*+@)?"
	r"([0-9]{1,3}(?:\.[0-9]{1,3}){3})(?::(0|[1-9][0-9]{0,4}))?(?=$|[/?#])"
)


def _trim_uri_end(raw: str, min_end: int) -> int:
	end = len(raw)
	unmatched: dict[str, int] | None = None
	while end > min_end:
		ch = raw[end - 1]
		if ch in ")]}":
			if unmatched is None:
				unmatched = {
					")": raw.count(")", 0, end) - raw.count("(", 0, end),
					"]": raw.count("]", 0, end) - raw.count("[", 0, end),
					"}": raw.count("}", 0, end) - raw.count("{", 0, end),
				}
			if unmatched[ch] > 0:
				unmatched[ch] -= 1
				end -= 1
				continue
			break
		if ch in ".,!;:?'" or (ord(ch) >= 0x80 and unicodedata.category(ch)[0] in ("P", "S")):
			end -= 1
			continue
		break
	return end


def parse_ipv4(raw: str) -> IPv4 | None:
	if not 7 <= len(raw) <= 15 or not raw.isascii() or raw.count(".") != 3:
		return None
	parts = tuple(raw.split("."))
	for part in parts:
		if not part or len(part) > 3 or not part.isdecimal() or int(part) > 255:
			return None
	return IPv4(parts)


def parse_ipv4_host(raw: str) -> tuple[Span, int] | None:
	"""Read only the host; keep the port, prefix length and URI suffix outside its span."""
	if "0" <= raw[0] <= "9":
		match = IPV4_ENDPOINT.fullmatch(raw)
		if match is None or match[3] is not None and int(match[3]) > 32:
			return None
		trimmed_end = len(raw)
	else:
		scheme_end = raw.find("://")
		if scheme_end <= 0:
			return None
		auth_start = scheme_end + 3
		auth_end = len(raw)
		for sep in ("/", "?", "#"):
			idx = raw.find(sep, auth_start, auth_end)
			if idx >= 0:
				auth_end = idx
		if auth_start >= auth_end:
			return None
		host_start = raw.find("@", auth_start, auth_end) + 1 or auth_start
		if host_start >= auth_end or not ("0" <= raw[host_start] <= "9"):
			return None
		trimmed_end = _trim_uri_end(raw, auth_start)
		match = IPV4_URI.match(raw, 0, trimmed_end)
		if match is None:
			return None
	if match[2] is not None and int(match[2]) > 65535:
		return None
	value = parse_ipv4(match[1])
	return (Span(match.start(1), match.end(1), value), trimmed_end) if value is not None else None


def _parse_dotted(original: str, raw: str) -> IPv4 | Version | None:
	if "." not in raw or not raw.isascii():
		return None
	parts = tuple(raw.split("."))
	if len(parts) < 3:
		return None
	ipv4_range = len(parts) == 4
	for part in parts:
		if not part.isdecimal():
			return None
		if ipv4_range and (len(part) > 3 or int(part) > 255):
			ipv4_range = False
	if ipv4_range:
		return IPv4(parts) if original == raw else None
	return Version(parts)


def parse_version(raw: str, *, explicit: bool = False) -> Version | None:
	if not raw.isascii():
		return None
	parts = tuple(raw.split("."))
	if len(parts) < (2 if explicit else 3):
		return None
	# IPv4 uses its own digit threshold; explicit version labels keep version semantics.
	ipv4_range = not explicit and len(parts) == 4
	for part in parts:
		if not part.isdecimal():
			return None
		if ipv4_range and (len(part) > 3 or int(part) > 255):
			ipv4_range = False
	if ipv4_range:
		return None
	return Version(parts)


def parse_date(raw: str, *, before: str = "") -> Date | None:
	if before and VERSION_CONTEXT.search(before):
		return None
	raw = ascii_digits(raw)
	labeled = "年" in raw or "月" in raw
	# A dotted sequence does not establish a calendar date without input-format context.
	if not labeled and len(set(re.findall(r"[-/]", raw))) != 1:
		return None
	parts = re.split(r"[-/年月日号號]", raw.rstrip("年月日号號"))
	if not all(part.isdecimal() for part in parts):
		return None
	try:
		if labeled:
			if any(len(part) > 2 for part in parts[-2:]):
				return None
			values = [int(part) for part in parts]
			if "年" not in raw:
				return Date(None, *values)
			return Date(*values)
		if len(parts) != 3:
			return None
		if len(parts[0]) != 4:
			first, second = int(parts[0]), int(parts[1])
			if first > 12:
				parts = [parts[2], parts[1], parts[0]]
			elif second > 12 or first == second:
				parts = [parts[2], parts[0], parts[1]]
			else:
				return None
		if parts[0].startswith("0") or len(parts[0]) != 4 or any(len(part) > 2 for part in parts[1:]):
			return None
		return Date(*map(int, parts))
	except ValueError:
		return None


def parse_time(raw: str, *, duration: bool = False) -> Time | Duration | None:
	raw = ascii_digits(raw)
	exact = not raw.endswith(("点", "點", "时", "時"))
	if re.search("[点點时時]", raw):
		if ":" in raw:
			return None
		# Explicit hour/minute labels take precedence over the MM:SS duration convention.
		duration = duration and not any(unit in raw for unit in "点點")
		parts = re.split("[点點时時分秒]", raw.rstrip("分秒"))
		parts[1] = {"半": "30", "整": "00", "": "00"}.get(parts[1], parts[1])
		if duration and len(parts) == 2:
			parts.append("00")
		for index, part in enumerate(parts):
			whole, point, fraction = part.partition(".")
			parts[index] = whole.zfill(2) + point + fraction
		raw = ":".join(parts)
	match = _TIME.fullmatch(raw)
	if not match:
		return None
	hour, minute, second, meridiem, zone = match.groups()
	if ":" not in raw and meridiem is None:
		return None
	hours, minutes = int(hour), int(minute or "0")
	try:
		if duration:
			if meridiem or zone:
				return None
			return Duration(hours, str(minutes)) if second is None else Duration(minutes, second, hours)
		if len(hour) > 2:
			return None
		offset = None
		if zone:
			offset = 0
			if zone.lower() != "z":
				zone_hours, zone_minutes = int(zone[1:3]), int(zone[4:])
				if zone_minutes > 59:
					return None
				offset = (zone_hours * 60 + zone_minutes) * (-1 if zone[0] == "-" else 1)
		return Time(
			hours,
			minutes,
			second,
			"am" if meridiem and meridiem.lower() == "a" else "pm" if meridiem else None,
			offset,
			exact,
		)
	except ValueError:
		return None


def _valid_range_separator(sep_raw: str, first: str, last: str) -> bool:
	sep = sep_raw.strip()
	if sep == "-":
		return sep_raw == "-" and first[0] not in "+-" and last[0] not in "+-"
	return sep in ("–", "—", "~", "～")


def _range_endpoint(raw: str) -> str | None:
	text = ascii_digits(raw)
	if len(text) > 4300 or not _NUMBER.fullmatch(text):
		return None
	whole = text.lstrip("+-").partition(".")[0].replace(",", "")
	if len(whole) > 1 and whole.startswith("0"):
		return None
	return text


def _valid_range_order(sep_raw: str, first: str, last: str) -> bool:
	first_num = Decimal(first.replace(",", ""))
	last_num = Decimal(last.replace(",", ""))
	if sep_raw == "-":
		return first_num < last_num
	return first_num != last_num


def parse_percent_range(raw: str) -> Pair | None:
	match = PERCENT_RANGE_PARTS.fullmatch(raw)
	if match is None:
		return None
	first_raw, first_unit_raw, sep_raw, last_raw, last_unit_raw = match.groups()
	first = _range_endpoint(first_raw)
	last = _range_endpoint(last_raw)
	if first is None or last is None or not _valid_range_separator(sep_raw, first, last):
		return None
	last_unit = ascii_digits(last_unit_raw.strip())
	if first_unit_raw is not None and ascii_digits(first_unit_raw.strip()) != last_unit:
		return None
	if not _valid_range_order(sep_raw, first, last):
		return None
	per_mille = last_unit == "‰"
	return Pair(Percent(first, per_mille), Percent(last, per_mille), "to")


def parse_number_range(raw: str, *, before: str = "") -> Pair | None:
	match = NUMBER_RANGE_PARTS.fullmatch(raw)
	if match is None:
		return None
	first_raw, sep_raw, last_raw = match.groups()
	first = _range_endpoint(first_raw)
	last = _range_endpoint(last_raw)
	if first is None or last is None or not _valid_range_separator(sep_raw, first, last):
		return None
	if before and ("." in first or "." in last) and VERSION_CONTEXT.search(before):
		return None
	if not _valid_range_order(sep_raw, first, last):
		return None
	return Pair(Number(first), Number(last), "to")


def parse(kind: str, raw: str, before: str, currencies: Mapping[str, str]) -> Value | None:
	original = raw
	if kind == "percent_range":
		return parse_percent_range(original)
	if kind == "number_range":
		return parse_number_range(original, before=before)
	raw = ascii_digits(raw)
	if kind in ("number", "date") and "." in raw and VERSION_CONTEXT.search(before):
		return parse_version(raw, explicit=True)
	if kind == "number":
		return Number(original) if raw.isdecimal() or _NUMBER.fullmatch(raw) else _parse_dotted(original, raw)
	if kind == "money":
		return parse_money(raw, currencies)
	if kind in ("date", "datetime"):
		if kind == "date":
			return parse_version(raw) if "." in raw else parse_date(raw, before=before)
		calendar, clock = re.split("[Tt]", raw)
		if re.search(r"[aApP]", clock):
			return None
		calendar_value, clock_value = parse_date(calendar, before=before), parse_time(clock)
		return (
			DateTime(calendar_value, clock_value)
			if calendar_value is not None and isinstance(clock_value, Time)
			else None
		)
	if kind in ("time", "duration", "time_range", "ratio"):
		if _RATIO.search(before) and re.fullmatch(r"[0-9]+[ \t]*:[ \t]*[0-9]+", raw):
			left, right = raw.split(":")
			try:
				return Ratio(int(left), int(right))
			except ValueError:
				return None
		if kind == "ratio":
			return None
		if kind == "time":
			# A bare negative offset also looks like a clock range; an ISO date disambiguates it.
			if "-" in raw:
				return None
			value = parse_time(raw, duration=bool(_DURATION.search(before)))
			if (
				isinstance(value, Time)
				and value.meridiem is None
				and not any(unit in raw for unit in "点點时時")
			):
				return None
			return value
		# Colon sequences alone cannot distinguish clocks, citations, ratios or playback progress.
		return None
	if kind == "percent":
		amount = raw[:-1].rstrip()
		return Percent(amount, raw[-1] == "‰") if _NUMBER.fullmatch(amount) else None
	if kind == "temperature":
		amount = raw[:-1].rstrip()
		if raw[-1] in ("°", "℃", "℉") and _NUMBER.fullmatch(amount):
			return Temperature(amount, "°" if raw[-1] == "°" else "℃" if raw[-1] == "℃" else "℉")
	return None
