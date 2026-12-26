"""English (United States) readings."""

from collections.abc import Callable

from ..values import Date, Duration, Ratio, Time

DIGITS = tuple("zero one two three four five six seven eight nine".split())
VERSION_SEPARATOR = " dot "
_SMALL = (*DIGITS, *"ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split())
_TENS = tuple("zero ten twenty thirty forty fifty sixty seventy eighty ninety".split())
MONTHS = tuple(
	"January February March April May June July August September October November December".split()
)
_ORDINALS = tuple(
	"first second third fourth fifth sixth seventh eighth ninth tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth".split()
)
# Singular and plural names of the major and minor units.
_CURRENCIES = {
	"USD": ("US dollar", "US dollars", "cent", "cents"),
	"CNY": ("yuan", "yuan", "fen", "fen"),
	"HKD": ("Hong Kong dollar", "Hong Kong dollars", "cent", "cents"),
	"EUR": ("euro", "euros", "cent", "cents"),
	"GBP": ("pound", "pounds", "penny", "pence"),
	"JPY": ("yen", "yen", "", ""),
}


def integer(value: int) -> str:
	if value < 20:
		return _SMALL[value]
	if value < 100:
		tens, rest = divmod(value, 10)
		return _TENS[tens] + (" " + _SMALL[rest] if rest else "")
	for unit, name in (
		(10**15, "quadrillion"),
		(10**12, "trillion"),
		(10**9, "billion"),
		(10**6, "million"),
		(1000, "thousand"),
	):
		if value >= unit:
			head, tail = divmod(value, unit)
			return integer(head) + " " + name + (" " + integer(tail) if tail else "")
	head, tail = divmod(value, 100)
	return _SMALL[head] + " hundred" + (" " + integer(tail) if tail else "")


def ordinal_day(day: int) -> str:
	if day < 20:
		return _ORDINALS[day - 1]
	if day % 10 == 0:
		return "twentieth" if day == 20 else "thirtieth"
	return _TENS[day // 10] + " " + _ORDINALS[day % 10 - 1]


def spell(digits: str) -> str:
	return " ".join(DIGITS[int(digit)] for digit in digits)


def _spell(digits: str, spell_digits: Callable[[str], str] | None = None) -> str:
	return spell(digits) if spell_digits is None else spell_digits(digits)


def cardinal(digits: str, *, spell_digits: Callable[[str], str] | None = None) -> str:
	"""Read ASCII digits, spelling more than 16 significant digits."""
	digits = digits.lstrip("0") or "0"
	return _spell(digits, spell_digits) if len(digits) > 16 else integer(int(digits))


def _sign(sign: str) -> str:
	return "minus " if sign == "-" else "plus " if sign == "+" else ""


def _decimal(
	whole: str,
	fraction: str | None,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = cardinal(whole, spell_digits=spell_digits)
	return text if fraction is None else f"{text} point {_spell(fraction, spell_digits)}"


def _count(
	whole: str,
	fraction: str | None,
	singular: str,
	plural: str,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	# CLDR English plurals: only an integer 1 without visible fraction digits is singular.
	one = fraction is None and whole.lstrip("0") == "1"
	return _decimal(whole, fraction, spell_digits) + " " + (singular if one else plural)


def _seconds(raw: str, spell_digits: Callable[[str], str] | None = None) -> str:
	whole, _, fraction = raw.partition(".")
	return _count(whole, fraction or None, "second", "seconds", spell_digits)


def number(
	sign: str,
	whole: str,
	fraction: str | None,
	spell_whole: bool,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	text = _sign(sign) + (
		_spell(whole, spell_digits) if spell_whole else cardinal(whole, spell_digits=spell_digits)
	)
	return text if fraction is None else f"{text} point {_spell(fraction, spell_digits)}"


def money(
	sign: str,
	whole: str,
	fraction: str | None,
	minor: int,
	currency: str,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	one, many, minor_one, minor_many = _CURRENCIES[currency]
	text = _sign(sign) + _count(whole, fraction, one, many, spell_digits)
	return text + " " + _count(str(minor), None, minor_one, minor_many) if minor else text


def percent(
	sign: str,
	whole: str,
	fraction: str | None,
	per_mille: bool,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return _sign(sign) + _decimal(whole, fraction, spell_digits) + (" per mille" if per_mille else " percent")


def date(value: Date, *, spell_digits: Callable[[str], str] | None = None) -> str:
	if value.month is None:
		return cardinal(str(value.year))
	text = MONTHS[value.month - 1]
	if value.day is not None:
		text += " " + ordinal_day(value.day)
	return text if value.year is None else text + " " + cardinal(str(value.year))


def temperature(
	sign: str,
	whole: str,
	fraction: str | None,
	unit: str,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	one = whole.lstrip("0") == "1" and (fraction is None or not fraction.strip("0"))
	if unit == "°":
		return _sign(sign) + _decimal(whole, fraction, spell_digits) + (" degree" if one else " degrees")
	return (
		_sign(sign)
		+ _decimal(whole, fraction, spell_digits)
		+ (" degree " if one else " degrees ")
		+ ("Celsius" if unit == "℃" else "Fahrenheit")
	)


def time(value: Time, *, spell_digits: Callable[[str], str] | None = None) -> str:
	hour = cardinal(str(value.hour))
	if value.minute:
		text = hour + (" oh " if value.minute < 10 else " ") + cardinal(str(value.minute))
	elif value.hour in (0, 24):
		text = "midnight" if value.second is None else hour + " hundred hours"
	elif value.hour > 12:
		text = hour + " hundred"
	elif value.meridiem is None or value.second is not None:
		text = hour + " o'clock"
	else:
		text = hour
	if value.second is not None:
		text += " and " + _seconds(value.second, spell_digits)
	if value.meridiem is not None:
		text += " a m" if value.meridiem == "am" else " p m"
	if value.utc_offset is not None:
		text += " UTC"
		if value.utc_offset:
			hours, minutes = divmod(abs(value.utc_offset), 60)
			text += " plus" if value.utc_offset > 0 else " minus"
			if hours:
				text += " " + _count(str(hours), None, "hour", "hours")
			if minutes:
				text += " " + _count(str(minutes), None, "minute", "minutes")
	return text


def duration(value: Duration, *, spell_digits: Callable[[str], str] | None = None) -> str:
	text = "" if value.hours is None else _count(str(value.hours), None, "hour", "hours", spell_digits) + " "
	return (
		text
		+ _count(str(value.minutes), None, "minute", "minutes", spell_digits)
		+ " "
		+ _seconds(value.seconds, spell_digits)
	)


def ratio(value: Ratio, *, spell_digits: Callable[[str], str] | None = None) -> str:
	return (
		cardinal(str(value.left), spell_digits=spell_digits)
		+ " to "
		+ cardinal(str(value.right), spell_digits=spell_digits)
	)


def pair(first: str, second: str, relation: str) -> str:
	return first + (" to " if relation == "to" else " of ") + second
