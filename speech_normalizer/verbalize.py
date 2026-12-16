"""Spoken readings for explicit semantic values."""

import re
from typing import Protocol

from .currencies import FRACTION_DIGITS
from .languages import en, yue, zh
from .recognize import ascii_digits
from .values import Date, DateTime, Duration, Money, Number, Pair, Percent, Ratio, Time, Value, Version


class _Language(Protocol):
	@property
	def VERSION_SEPARATOR(self) -> str: ...

	def number(self, sign: str, whole: str, fraction: str | None, spell_whole: bool) -> str: ...
	def money(self, sign: str, whole: str, fraction: str | None, minor: int, currency: str) -> str: ...
	def percent(self, sign: str, whole: str, fraction: str | None, per_mille: bool) -> str: ...
	def date(self, value: Date) -> str: ...
	def time(self, value: Time) -> str: ...
	def duration(self, value: Duration) -> str: ...
	def ratio(self, value: Ratio) -> str: ...
	def pair(self, first: str, second: str, relation: str) -> str: ...


_LANGUAGES: dict[str, _Language] = {
	**dict.fromkeys(("zh-CN", "zh_CN", "zh", "zh-Hans"), zh),
	**dict.fromkeys(("yue", "yue-Hant-HK", "zh-HK", "zh_HK"), yue),
	**dict.fromkeys(("en", "en-US", "en_US"), en),
}
_AMOUNT = re.compile(r"([+-]?)(?:([1-9][0-9]{0,2}(?:,[0-9]{3})+)|([0-9]+))?(?:\.([0-9]+))?")


def _amount(raw: object) -> tuple[str, str, str | None, bool]:
	"""Split a decimal string into sign, integer digits, fraction digits and grouping, without rounding."""
	if not isinstance(raw, str):
		raise TypeError(f"Expected a decimal string, not {type(raw).__name__}")
	if raw.isascii() and raw.isdecimal():
		return "", raw, None, False
	text = ascii_digits(raw)
	match = _AMOUNT.fullmatch(text)
	if match is None or not (match[2] or match[3] or match[4]):
		raise ValueError(f"Invalid decimal number: {raw!r}")
	return match[1], (match[2] or match[3] or "0").replace(",", ""), match[4], match[2] is not None


def read_value(value: object, language: _Language, spell_from: int) -> str:
	if isinstance(value, Version):
		return language.VERSION_SEPARATOR.join(language.number("", part, None, True) for part in value.parts)
	if isinstance(value, Number):
		sign, whole, fraction, grouped = _amount(value.digits)
		spell = (len(whole) > 1 and whole[0] == "0") or (
			fraction is None and not grouped and len(whole) >= spell_from
		)
		return language.number(sign, whole, fraction, spell)
	if isinstance(value, Money):
		if value.currency not in FRACTION_DIGITS:
			raise ValueError(f"Unsupported currency: {value.currency!r}")
		sign, whole, fraction, _ = _amount(value.amount)
		precision = FRACTION_DIGITS[value.currency]
		minor = 0
		if fraction is not None and len(fraction) <= precision:
			fraction, minor = None, int(fraction.ljust(precision, "0"))
		return language.money(sign, whole.lstrip("0") or "0", fraction, minor, value.currency)
	if isinstance(value, Percent):
		sign, whole, fraction, _ = _amount(value.amount)
		return language.percent(sign, whole.lstrip("0") or "0", fraction, value.per_mille)
	if isinstance(value, Date):
		return language.date(value)
	if isinstance(value, Time):
		return language.time(value)
	if isinstance(value, Duration):
		return language.duration(value)
	if isinstance(value, DateTime):
		return language.date(value.date) + " " + language.time(value.time)
	if isinstance(value, Ratio):
		terms: tuple[object, ...] = (value.left, value.right)
		if not all(type(term) is int and term >= 0 for term in terms):
			raise ValueError("Ratio terms must be nonnegative integers")
		return language.ratio(value)
	if isinstance(value, Pair):
		relation: str = value.relation
		if relation not in ("to", "of"):
			raise ValueError(f"Unsupported pair relation: {relation!r}")
		return language.pair(
			read_value(value.first, language, spell_from),
			read_value(value.second, language, spell_from),
			value.relation,
		)
	raise TypeError(f"Cannot read {type(value).__name__}")


def read(value: Value, locale: str, *, spell_from: int = 17) -> str:
	"""Return the spoken form; ``spell_from`` only affects plain numbers."""
	return read_value(value, language_for(locale), spell_from)


def language_for(locale: str) -> _Language:
	language = _LANGUAGES.get(locale)
	if language is None:
		raise ValueError(f"Unsupported locale: {locale!r}")
	return language
