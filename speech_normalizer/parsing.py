"""Validate recognized expressions without choosing a spoken language."""

from collections.abc import Mapping
import re

from .money import parse_money, SPACE_POSSESSIVE
from .recognize import ascii_digits
from .values import Date, DateTime, Duration, Number, Percent, Ratio, Temperature, Time, Value, Version

_NUMBER = re.compile(r"[+-]?(?:(?:[1-9][0-9]{0,2}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?|\.[0-9]+)")
_VERSION = re.compile(r"(?:版本|(?<![A-Za-z0-9_])(?ai:version|build|release|v))[ :：]*$")
_DURATION = re.compile(
	rf"(?:时长|時長|用时|用時|耗时|耗時|剩余(?:时间)?|剩餘(?:時間)?|已播放|倒计时|倒計時|播放进度|播放進度|(?<![A-Za-z0-9_])(?ai:duration|elapsed|remaining|countdown))[ :：]*{SPACE_POSSESSIVE}$"
)
_RATIO = re.compile(r"(?:比例|比值|比分|(?<![A-Za-z0-9_])(?ai:ratio|score|odds))[ :：]*$")
_TIME = re.compile(
	r"([0-9]{1,3})(?:[:.]([0-9]{2})(?::([0-9]{2}(?:\.[0-9]+)?))?)?(?:\s*([ap])\.?m\.?)?(?:\s*(z|[+-][0-9]{2}:[0-9]{2}))?",
	re.IGNORECASE,
)


def parse_version(raw: str, *, explicit: bool = False) -> Version | None:
	parts = tuple(raw.split("."))
	if len(parts) < (2 if explicit else 3) or not all(part.isascii() and part.isdecimal() for part in parts):
		return None
	# Bare IPv4-shaped text is ambiguous; a version label makes its meaning explicit.
	if not explicit and len(parts) == 4 and all(len(part) <= 3 and int(part) <= 255 for part in parts):
		return None
	return Version(parts)


def parse_date(raw: str, *, before: str = "") -> Date | None:
	if before and _VERSION.search(before):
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


def parse(kind: str, raw: str, before: str, currencies: Mapping[str, str]) -> Value | None:
	original = raw
	raw = ascii_digits(raw)
	if kind in ("number", "date") and "." in raw and _VERSION.search(before):
		return parse_version(raw, explicit=True)
	if kind == "number":
		return Number(original) if raw.isdecimal() or _NUMBER.fullmatch(raw) else parse_version(raw)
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
		if raw[-1] in ("℃", "℉") and _NUMBER.fullmatch(amount):
			return Temperature(amount, "℃" if raw[-1] == "℃" else "℉")
	return None
