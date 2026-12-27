"""Spoken readings for explicit semantic values."""

from collections.abc import Callable
import re
from typing import Protocol

from .currencies import FRACTION_DIGITS
from .languages import en, yue, zh
from .recognize import ascii_digits
from .values import (
	Date,
	DateTime,
	Duration,
	Money,
	IPv4,
	DottedNumber,
	Number,
	Pair,
	Percent,
	Ratio,
	Temperature,
	Time,
	Value,
	Version,
)


class _Language(Protocol):
	@property
	def VERSION_SEPARATOR(self) -> str: ...

	def number(
		self,
		sign: str,
		whole: str,
		fraction: str | None,
		spell_whole: bool,
		*,
		spell_digits: Callable[[str], str] | None = None,
	) -> str: ...
	def money(
		self,
		sign: str,
		whole: str,
		fraction: str | None,
		minor: int,
		currency: str,
		*,
		spell_digits: Callable[[str], str] | None = None,
	) -> str: ...
	def percent(
		self,
		sign: str,
		whole: str,
		fraction: str | None,
		per_mille: bool,
		*,
		spell_digits: Callable[[str], str] | None = None,
	) -> str: ...
	def temperature(
		self,
		sign: str,
		whole: str,
		fraction: str | None,
		unit: str,
		*,
		spell_digits: Callable[[str], str] | None = None,
	) -> str: ...
	def date(self, value: Date, *, spell_digits: Callable[[str], str] | None = None) -> str: ...
	def time(self, value: Time, *, spell_digits: Callable[[str], str] | None = None) -> str: ...
	def duration(self, value: Duration, *, spell_digits: Callable[[str], str] | None = None) -> str: ...
	def ratio(self, value: Ratio, *, spell_digits: Callable[[str], str] | None = None) -> str: ...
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


def read_value(
	value: object,
	language: _Language,
	spell_from: int,
	preserve_integers: bool = False,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	if isinstance(value, Version):
		return language.VERSION_SEPARATOR.join(
			language.number("", part, None, True, spell_digits=spell_digits) for part in value.parts
		)
	if isinstance(value, (IPv4, DottedNumber)):
		return language.VERSION_SEPARATOR.join(
			language.number(
				"",
				part,
				None,
				len(part) >= spell_from or len(part) > 1 and part[0] == "0",
				spell_digits=spell_digits,
			)
			for part in value.parts
		)
	if isinstance(value, Number):
		sign, whole, fraction, _ = _amount(value.digits)
		if preserve_integers and fraction is None:
			# The engine keeps contextual readings unless the caller requested digit spelling.
			return (
				language.number(sign, whole, None, True, spell_digits=spell_digits)
				if len(whole) >= spell_from
				else value.digits
			)
		spell = (len(whole) > 1 and whole[0] == "0") or len(whole) >= spell_from
		return language.number(sign, whole, fraction, spell, spell_digits=spell_digits)
	if isinstance(value, Money):
		if value.currency not in FRACTION_DIGITS:
			raise ValueError(f"Unsupported currency: {value.currency!r}")
		sign, whole, fraction, _ = _amount(value.amount)
		precision = FRACTION_DIGITS[value.currency]
		minor = 0
		if fraction is not None and len(fraction) <= precision:
			fraction, minor = None, int(fraction.ljust(precision, "0"))
		return language.money(
			sign, whole.lstrip("0") or "0", fraction, minor, value.currency, spell_digits=spell_digits
		)
	if isinstance(value, Percent):
		sign, whole, fraction, _ = _amount(value.amount)
		return language.percent(
			sign, whole.lstrip("0") or "0", fraction, value.per_mille, spell_digits=spell_digits
		)
	if isinstance(value, Temperature):
		sign, whole, fraction, _ = _amount(value.amount)
		return language.temperature(
			sign, whole.lstrip("0") or "0", fraction, value.unit, spell_digits=spell_digits
		)
	if isinstance(value, Date):
		return language.date(value, spell_digits=spell_digits)
	if isinstance(value, Time):
		return language.time(value, spell_digits=spell_digits)
	if isinstance(value, Duration):
		return language.duration(value, spell_digits=spell_digits)
	if isinstance(value, DateTime):
		return (
			language.date(value.date, spell_digits=spell_digits)
			+ " "
			+ language.time(value.time, spell_digits=spell_digits)
		)
	if isinstance(value, Ratio):
		terms: tuple[object, ...] = (value.left, value.right)
		if not all(type(term) is int and term >= 0 for term in terms):
			raise ValueError("Ratio terms must be nonnegative integers")
		return language.ratio(value, spell_digits=spell_digits)
	if isinstance(value, Pair):
		relation: str = value.relation
		if relation not in ("to", "of"):
			raise ValueError(f"Unsupported pair relation: {relation!r}")
		# Numeric range endpoints express quantities, not digit strings or threshold-preserved integers.
		return language.pair(
			read_value(
				value.first,
				language,
				17 if isinstance(value.first, Number) else spell_from,
				False,
				spell_digits,
			),
			read_value(
				value.second,
				language,
				17 if isinstance(value.second, Number) else spell_from,
				False,
				spell_digits,
			),
			value.relation,
		)
	raise TypeError(f"Cannot read {type(value).__name__}")


def read(
	value: Value,
	locale: str,
	*,
	spell_from: int = 17,
	preserve_integers: bool = False,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	"""Read an explicit value without text recognition or automatic rule selection.

	Use decimal strings for numeric amounts. Invalid amounts, currency codes and locales
	raise ValueError. ``preserve_integers`` only affects ordinary Number values below
	``spell_from``; it does not override the semantics of money, dates or times.
	``spell_digits``, when provided, receives each nonempty ASCII digit sequence spelled
	digit by digit instead of the default language words.
	"""
	return read_value(value, language_for(locale), spell_from, preserve_integers, spell_digits)


def separate_words(spoken: str, left: str, right: str) -> str:
	"""Keep generated Latin words from merging with adjoining source letters."""
	if not spoken:
		return spoken
	if left.isascii() and left.isalpha() and spoken[0].isascii() and spoken[0].isalpha():
		spoken = " " + spoken
	if right.isascii() and right.isalpha() and spoken[-1].isascii() and spoken[-1].isalpha():
		spoken += " "
	return spoken


def language_for(locale: str) -> _Language:
	language = _LANGUAGES.get(locale)
	if language is None:
		raise ValueError(f"Unsupported locale: {locale!r}")
	return language
