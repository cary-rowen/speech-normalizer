"""Formal Cantonese readings, using CLDR yue words with the shared Chinese rules."""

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


def number(sign: str, whole: str, fraction: str | None, spell_whole: bool) -> str:
	return zh.number(sign, whole, fraction, spell_whole, words=CANTONESE)


def money(sign: str, whole: str, fraction: str | None, minor: int, currency: str) -> str:
	return zh.money(sign, whole, fraction, minor, currency, words=CANTONESE)


def percent(sign: str, whole: str, fraction: str | None, per_mille: bool) -> str:
	return zh.percent(sign, whole, fraction, per_mille, words=CANTONESE)


def date(value: Date) -> str:
	return zh.date(value, words=CANTONESE)


def temperature(sign: str, whole: str, fraction: str | None, unit: str) -> str:
	return zh.temperature(sign, whole, fraction, unit, words=CANTONESE)


def time(value: Time) -> str:
	return zh.time(value, words=CANTONESE)


def duration(value: Duration) -> str:
	return zh.duration(value, words=CANTONESE)


def ratio(value: Ratio) -> str:
	return zh.ratio(value, words=CANTONESE)
