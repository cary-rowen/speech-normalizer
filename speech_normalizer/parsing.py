"""Validate recognized expressions without choosing a spoken language."""

from collections.abc import Mapping
import re
import unicodedata

from .money import parse_money
from .recognize import ascii_digits
from .values import (
	IPv4,
	DottedNumber,
	Span,
	Date,
	DateTime,
	Number,
	Percent,
	Temperature,
	Time,
	Value,
	Version,
)

NUMBER = re.compile(r"[+-]?(?:(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)")
VERSION_CONTEXT = re.compile(r"(?:版本|(?<![A-Za-z0-9_])(?ai:version|build|release|v))[ :：]*$")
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
		if (
			not part
			or len(part) > 3
			or not part.isdecimal()
			or int(part) > 255
			or len(part) > 1
			and part[0] == "0"
		):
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


def parse_version(raw: str, *, explicit: bool = False) -> Version | None:
	if not raw.isascii():
		return None
	parts = tuple(raw.split("."))
	if len(parts) < (2 if explicit else 3) or not all(part.isdecimal() for part in parts):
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
		if parts[0].startswith("0") or len(parts[0]) != 4 or any(len(part) > 2 for part in parts[1:]):
			return None
		return Date(*map(int, parts))
	except ValueError:
		return None


def parse_time(raw: str) -> Time | None:
	raw = ascii_digits(raw)
	exact = not raw.endswith(("点", "點"))
	if re.search("[点點]", raw):
		if ":" in raw:
			return None
		parts = re.split("[点點分秒]", raw.rstrip("分秒"))
		parts[1] = {"半": "30", "整": "00", "": "00"}.get(parts[1], parts[1])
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


def parse(kind: str, raw: str, before: str, currencies: Mapping[str, str]) -> Value | None:
	original = raw
	raw = ascii_digits(raw)
	if kind in ("number", "date") and "." in raw and VERSION_CONTEXT.search(before):
		return parse_version(raw, explicit=True)
	if kind == "number":
		if raw.isdecimal() or NUMBER.fullmatch(raw):
			return Number(original)
		parts = tuple(raw.split("."))
		return (
			DottedNumber(parts)
			if len(parts) >= 3 and all(p.isascii() and p.isdecimal() for p in parts)
			else None
		)
	if kind == "money":
		return parse_money(raw, currencies)
	if kind in ("date", "datetime"):
		if kind == "date":
			return parse_date(raw, before=before)
		calendar, clock = re.split("[Tt]", raw)
		if re.search(r"[aApP]", clock):
			return None
		calendar_value, clock_value = parse_date(calendar, before=before), parse_time(clock)
		return (
			DateTime(calendar_value, clock_value)
			if calendar_value is not None and isinstance(clock_value, Time)
			else None
		)
	if kind == "time":
		if "-" in raw:
			return None
		value = parse_time(raw)
		return (
			value if isinstance(value, Time) and (value.meridiem or any(ch in raw for ch in "点點")) else None
		)
	if kind == "percent":
		amount = raw[:-1].rstrip()
		return Percent(amount, raw[-1] == "‰") if NUMBER.fullmatch(amount) else None
	if kind == "temperature":
		amount = raw[:-1].rstrip()
		if raw[-1] in ("°", "℃", "℉") and NUMBER.fullmatch(amount):
			return Temperature(amount, "°" if raw[-1] == "°" else "℃" if raw[-1] == "℃" else "℉")
	return None
