"""Mandarin readings; Cantonese reuses these rules with its own words."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass

from ..values import Date, Duration, Ratio, Time

DIGITS = "零一二三四五六七八九"
VERSION_SEPARATOR = " 点 "
_UNITS = ("", "十", "百", "千")


@dataclass(frozen=True, slots=True)
class Words:
	groups: str
	point: str
	minus: str
	hour: str
	two_hours: str
	hours: str
	utc: str
	behind_utc: str
	# Start hours from CLDR dayPeriodRules for zh and yue.
	day_periods: tuple[tuple[int, str], ...]
	# The CNY minor unit is read as jiao and fen.
	currencies: Mapping[str, tuple[str, str | None]]


MANDARIN = Words(
	groups="万亿兆",
	point="点",
	minus="负",
	hour="点",
	two_hours="两点",
	hours="小时",
	utc="协调世界时",
	behind_utc="减",
	day_periods=((0, "凌晨"), (5, "早上"), (8, "上午"), (12, "中午"), (13, "下午"), (19, "晚上")),
	currencies={
		"USD": ("美元", "美分"),
		"CNY": ("元", None),
		"HKD": ("港元", "仙"),
		"EUR": ("欧元", "欧分"),
		"GBP": ("英镑", "便士"),
		"JPY": ("日元", None),
	},
)


def spell(digits: str) -> str:
	return " ".join(DIGITS[int(digit)] for digit in digits)


def _spell(digits: str, spell_digits: Callable[[str], str] | None = None) -> str:
	return spell(digits) if spell_digits is None else spell_digits(digits)


def integer(
	digits: str,
	words: Words = MANDARIN,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	"""Read ASCII digits with the standard zero rules, spelling more than 16 significant digits."""
	digits = digits.lstrip("0")
	if not digits:
		return "零"
	if len(digits) > 16:
		return _spell(digits, spell_digits)
	if len(digits) == 1:
		return DIGITS[int(digits)]
	if len(digits) == 2:
		tens, ones = divmod(int(digits), 10)
		return ("" if tens == 1 else DIGITS[tens]) + "十" + (DIGITS[ones] if ones else "")
	if len(digits) == 3:
		hundreds, rest = divmod(int(digits), 100)
		tens, ones = divmod(rest, 10)
		tail = DIGITS[tens] + "十" if tens else "零" if ones else ""
		head = "两" if hundreds == 2 and words is MANDARIN else DIGITS[hundreds]
		return head + "百" + tail + (DIGITS[ones] if ones else "")
	result: list[str] = []
	pending_zero = False
	for i, digit in enumerate(digits):
		power = len(digits) - i - 1
		if digit != "0":
			if pending_zero:
				result.append("零")
			if digit != "1" or result or power % 4 != 1:
				result.append(
					"两"
					if words is MANDARIN
					and digit == "2"
					and (power % 4 in (2, 3) or i == 0 and power % 4 == 0)
					else DIGITS[int(digit)]
				)
			result.append(_UNITS[power % 4])
			pending_zero = False
		else:
			pending_zero = True
		if power and power % 4 == 0 and any(d != "0" for d in digits[max(0, i - 3) : i + 1]):
			result.append(words.groups[power // 4 - 1])
			pending_zero = False
	return "".join(result)


def _sign(sign: str, words: Words) -> str:
	return words.minus if sign == "-" else "正" if sign == "+" else ""


def _decimal(
	whole: str,
	fraction: str | None,
	words: Words,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = integer(whole, words, spell_digits=spell_digits)
	return text if fraction is None else f"{text} {words.point} {_spell(fraction, spell_digits)}"


def _seconds(
	raw: str,
	words: Words,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	whole, _, fraction = raw.partition(".")
	return _decimal(whole, fraction or None, words, spell_digits) + "秒"


def number(
	sign: str,
	whole: str,
	fraction: str | None,
	spell_whole: bool,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = _sign(sign, words) + (
		_spell(whole, spell_digits) if spell_whole else integer(whole, words, spell_digits=spell_digits)
	)
	return text if fraction is None else f"{text} {words.point} {_spell(fraction, spell_digits)}"


def money(
	sign: str,
	whole: str,
	fraction: str | None,
	minor: int,
	currency: str,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	major, minor_unit = words.currencies[currency]
	text = _sign(sign, words) + _decimal(whole, fraction, words, spell_digits) + major
	if not minor:
		return text
	if minor_unit is not None:
		return text + integer(str(minor), words) + minor_unit
	jiao, fen = divmod(minor, 10)
	if jiao:
		text += DIGITS[jiao] + "角"
	elif whole != "0":
		text += "零"
	return text + (DIGITS[fen] + "分" if fen else "")


def percent(
	sign: str,
	whole: str,
	fraction: str | None,
	per_mille: bool,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return (
		_sign(sign, words)
		+ ("千分之" if per_mille else "百分之")
		+ _decimal(whole, fraction, words, spell_digits)
	)


def date(
	value: Date,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = "" if value.year is None else _spell(str(value.year), spell_digits) + "年"
	if value.month is not None:
		text += integer(str(value.month), words) + "月"
	if value.day is not None:
		text += integer(str(value.day), words) + "日"
	return text


def temperature(
	sign: str,
	whole: str,
	fraction: str | None,
	unit: str,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	if unit == "°":
		return _sign(sign, words) + _decimal(whole, fraction, words, spell_digits) + "度"
	traditional = words is not MANDARIN
	prefix = "零下" if sign == "-" else _sign(sign, words)
	suffix = (
		("攝氏度" if traditional else "摄氏度") if unit == "℃" else "华氏度" if not traditional else "華氏度"
	)
	return prefix + _decimal(whole, fraction, words, spell_digits) + suffix


def time(
	value: Time,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	hour = value.hour
	text = ""
	if value.meridiem is not None:
		hour %= 12
		clock = hour + 12 if value.meridiem == "pm" else hour
		text = next(name for start, name in reversed(words.day_periods) if clock >= start)
		if value.meridiem == "pm" and not hour:
			hour = 12
	text += words.two_hours if hour == 2 else integer(str(hour), words) + words.hour
	if value.minute or value.second is not None:
		text += ("零" if 0 < value.minute < 10 else "") + integer(str(value.minute), words) + "分"
	elif value.exact:
		text += "整"
	if value.second is not None:
		text += _seconds(value.second, words, spell_digits)
	if value.utc_offset is not None:
		text += words.utc
		if value.utc_offset:
			hours, minutes = divmod(abs(value.utc_offset), 60)
			text += "加" if value.utc_offset > 0 else words.behind_utc
			if hours:
				text += integer(str(hours), words) + words.hours
			if minutes:
				text += integer(str(minutes), words) + "分"
	return text


def duration(
	value: Duration,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = (
		""
		if value.hours is None
		else integer(str(value.hours), words, spell_digits=spell_digits) + words.hours
	)
	return (
		text
		+ integer(str(value.minutes), words, spell_digits=spell_digits)
		+ "分"
		+ _seconds(value.seconds, words, spell_digits)
	)


def ratio(
	value: Ratio,
	*,
	words: Words = MANDARIN,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return (
		integer(str(value.left), words, spell_digits=spell_digits)
		+ "比"
		+ integer(str(value.right), words, spell_digits=spell_digits)
	)


def pair(first: str, second: str, relation: str) -> str:
	return first + ("至" if relation == "to" else " 共 ") + second
