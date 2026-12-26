"""Formal Cantonese readings, using CLDR yue words with the shared Chinese rules."""

from collections.abc import Callable

from . import zh
from .zh import pair as pair
from ..values import Date, Duration, Ratio, Time

VERSION_SEPARATOR = " 點 "

CANTONESE = zh.Words(
	groups="萬億兆",
	point="點",
	minus="負",
	hour="點",
	two_hours="兩點",
	hours="小時",
	utc="協調世界時",
	behind_utc="減",
	day_periods=((0, "凌晨"), (5, "清晨"), (8, "朝早"), (12, "中午"), (13, "下午"), (19, "夜晚")),
	currencies={
		"USD": ("美元", "美分"),
		"CNY": ("元", None),
		"HKD": ("港幣", "仙"),
		"EUR": ("歐元", "歐分"),
		"GBP": ("英鎊", "便士"),
		"JPY": ("日圓", None),
	},
)


def number(
	sign: str,
	whole: str,
	fraction: str | None,
	spell_whole: bool,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return zh.number(sign, whole, fraction, spell_whole, words=CANTONESE, spell_digits=spell_digits)


def money(
	sign: str,
	whole: str,
	fraction: str | None,
	minor: int,
	currency: str,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return zh.money(sign, whole, fraction, minor, currency, words=CANTONESE, spell_digits=spell_digits)


def percent(
	sign: str,
	whole: str,
	fraction: str | None,
	per_mille: bool,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return zh.percent(sign, whole, fraction, per_mille, words=CANTONESE, spell_digits=spell_digits)


def date(value: Date, *, spell_digits: Callable[[str], str] | None = None) -> str:
	return zh.date(value, words=CANTONESE, spell_digits=spell_digits)


def temperature(
	sign: str,
	whole: str,
	fraction: str | None,
	unit: str,
	*,
	spell_digits: Callable[[str], str] | None = None,
) -> str:
	return zh.temperature(sign, whole, fraction, unit, words=CANTONESE, spell_digits=spell_digits)


def time(value: Time, *, spell_digits: Callable[[str], str] | None = None) -> str:
	return zh.time(value, words=CANTONESE, spell_digits=spell_digits)


def duration(value: Duration, *, spell_digits: Callable[[str], str] | None = None) -> str:
	return zh.duration(value, words=CANTONESE, spell_digits=spell_digits)


def ratio(value: Ratio, *, spell_digits: Callable[[str], str] | None = None) -> str:
	return zh.ratio(value, words=CANTONESE, spell_digits=spell_digits)
