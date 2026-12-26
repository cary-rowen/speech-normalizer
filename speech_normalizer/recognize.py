"""Patterns for numeric expressions and protected text."""

import re
import unicodedata

from .currencies import CURRENCY_ALIASES
from .money import (
	HORIZONTAL_SPACE as _HS_CHAR,
	TOKEN as MONEY_TOKEN,
	CURRENCY as _CURRENCY,
	SCALE as _SCALE,
	SPACE_POSSESSIVE as _HS,
)


_WIDTH = str.maketrans("０１２３４５６７８９．，：／－＋％−–", "0123456789.,:/-+%--")
# Consume malformed separator chains whole; validation decides which formats are supported.
_DECIMAL = r"\d++(?:[,.．]\d++)*+|(?<![\w./\\．])[.．]\d++(?:[.．]\d++)*+(?:[:：]\d++)*+"
AMOUNT = rf"[+＋\-－−]?(?:{_DECIMAL})"
_PREFIX_CURRENCIES = tuple(
	name for name in CURRENCY_ALIASES if name not in ("元", "圆", "圓", "yuan", "yen", "Yen", "euro", "euros")
)
_CURRENCY_INITIALS = re.escape("".join(dict.fromkeys(name[0] for name in _PREFIX_CURRENCIES)))
_PREFIX = (
	"(?:" + "|".join(re.escape(name) for name in sorted(_PREFIX_CURRENCIES, key=len, reverse=True)) + ")"
)
_MONEY_PREFIX = rf"(?=[{_CURRENCY_INITIALS}]){_PREFIX}{_HS}(?:[$¥￥€£]{_HS})?"
# Consume the whole candidate before validation, so malformed tails cannot expose a valid prefix.
_CLOCK = r"\d++(?:[ \t]*+[:：][ \t]*+\d++(?:[.,．/／+＋\-－−–—][.．]?\d++)*+)++(?:[点點时時]\d++分(?:\d++(?:[.．]\d++)?秒)?|[:：]*+)"
_DATE = r"\d{4}[-－−–—/／.．]\d++[-－−–—/／.．]\d++(?:[-－−–—/／.．+＋]\d++)*+"
_CALENDAR = rf"(?:{_DATE}(?:[-－−–—/／]{_DATE})*|\d{{1,2}}[-－−–—/／.．]\d{{1,2}}[-－−–—/／.．]\d{{4}}(?:[-－−–—/／.．+＋]\d++)*+|(?<!\d)(?:\d{{4}}年\d+月\d+|\d+月\d+)(?:日|[号號](?![\u3400-\u9fff\uf900-\ufaff]))(?!\d))"
PERCENT = r"[%％‰]"
_HS_PLUS = _HS_CHAR + "++"
_RANGE_SEP = r"[-－−–—~～]"
RANGE_OP = rf"{_HS}{_RANGE_SEP}{_HS}"
_UNAMBIGUOUS_RANGE_OP = rf"{_HS}[–—~～]{_HS}"
_SPACED_HYPHEN = rf"(?:{_HS_PLUS}-{_HS}|{_HS}-{_HS_PLUS})"
_RANGE_UNSIGNED_SIMPLE = r"(?:0(?!\d)|[1-9]\d*+)"
_RANGE_UNSIGNED_COMPLEX = (
	r"(?:(?:0(?!\d)|[1-9]\d*+)(?:,\d++)*+[.．]\d++"
	r"|(?:0(?!\d)|[1-9]\d*+)(?:,\d++)++"
	r"|(?<![\w./\\．])[.．]\d++)"
)
_PERCENT_RANGE = (
	rf"(?<![\dA-Za-z_.．%％‰°℃℉]){AMOUNT}{_HS}(?:"
	rf"{PERCENT}(?:{RANGE_OP}{AMOUNT}(?:{_HS}{PERCENT})?)++"
	rf"|{_RANGE_SEP}{_HS}{AMOUNT}{_HS}{PERCENT}(?:{RANGE_OP}{AMOUNT}(?:{_HS}{PERCENT})?)*+"
	rf")[\dA-Za-z_%％‰°℃℉]*"
)
_NUMBER_RANGE = (
	rf"(?<![\dA-Za-z_.．/\\@%％‰°℃℉$¥￥€£+＋\-－−–—~～*×÷=])(?={AMOUNT}{_HS}[-–—~～])(?:"
	rf"{AMOUNT}(?:{_UNAMBIGUOUS_RANGE_OP}{AMOUNT}|{_SPACED_HYPHEN}(?!{_CALENDAR}|{_DATE}[Tt]){AMOUNT})++"
	rf"|(?:"
	rf"(?:0(?!\d)|[1-9]\d{{0,2}})-[1-9]\d{{0,2}}"
	rf"|(?:0(?!\d)|[1-9]\d?)-[1-9]\d{{3}}"
	rf"|{_RANGE_UNSIGNED_COMPLEX}-(?:{_RANGE_UNSIGNED_COMPLEX}|{_RANGE_UNSIGNED_SIMPLE})"
	rf"|{_RANGE_UNSIGNED_SIMPLE}-{_RANGE_UNSIGNED_COMPLEX}"
	rf")(?![\d]|,(?=\d)|[.．](?=\d)|-(?:[A-Za-z_]|[.．]?\d))"
	rf")"
)
_LABELED_CLOCK = r"\d++[点點时時]\d++分(?:\d++(?:[.．]\d++)?秒)?(?![\d\u3400-\u9fff\uf900-\ufaff])(?:[:：]\d++(?:[.．]\d++)*+)*+"
_MERIDIEM = r"[aApP]\.?[mM](?![A-Za-z0-9_]|[.．][A-Za-z0-9_])"
_MERIDIEM_CLOCK = rf"\d{{1,2}}(?:[.．]\d{{2}})?{_HS}{_MERIDIEM}"
_ZONE_SIGN = r"[+＋\-－−–—]"
_ZONE = rf"(?:[Zz](?![A-Za-z])|(?:{_ZONE_SIGN}{_HS})++[.．]?\d++(?:[:：.．]\d++)*+)++"
_NUMBER = rf"(?:(?<![\dA-Za-z_%％‰])[+＋\-－−](?!{_DATE}[Tt]|(?=\d++(?:年|月|[-－−–—/／])){_CALENDAR}|{_CLOCK}|{_LABELED_CLOCK}|{_MERIDIEM_CLOCK}))?(?:{_DECIMAL})(?:(?:[:：]\d++)++(?:[点點时時]\d++分(?:\d++(?:[.．]\d++)?秒)?)?)?"
_NEWLINE = r"[\n-\r\x1c-\x1e\x85\u2028\u2029]"
_PLAIN_CHAR = r"[^\d\n-\r\x1c-\x1e\x85\u2028\u2029$¥￥€£+＋\-－−.．]"
_ADDRESS_LABEL = r"(?<![\w:.-])(?![A-Fa-f0-9]+:)[\w.-]++:"
_MAC = rf"(?:{_ADDRESS_LABEL}|(?<![A-Za-z0-9_:]))(?:[A-Fa-f0-9]{{2}}:){{5}}[A-Fa-f0-9]{{2}}(?![A-Fa-f0-9:])"
_ENDPOINT = (
	r"(?=[0-9])(?<![A-Za-z_\d.．/／\\@+＋\-－−–—~～])"
	r"[0-9]{1,3}+(?:\.[0-9]{1,3}+){3}"
	r"(?::[0-9]++(?:/[0-9]++)?|/[0-9]++)"
	r"(?![A-Za-z_\d:：/／\\@+＋\-－−–—~～]|[.\uff0e][\w.\uff0e])"
)
_URI_PUNCTUATION = "“”，。；！？（）【】"
_URI = r"(?<![A-Za-z0-9+.-])(?:[A-Za-z][A-Za-z0-9+.-]*://|(?ai:www\.))"
_PATH = r'(?<![A-Za-z0-9_])(?:[A-Za-z]:[\\/]|\\\\|/(?![/\s])|\.\.?[\\/]|(?<![.-])[.-]*+[A-Za-z_][A-Za-z0-9_.-]*[/\\])[^\s<>"，。；！？（）();]+'
_EMAIL = r"(?<![A-Za-z0-9_.+-])[A-Za-z0-9_.+-]{1,64}@[A-Za-z0-9.-]+\.[A-Za-z]+"
_IPV6 = rf"(?:{_ADDRESS_LABEL}|(?<![A-Fa-f0-9:]))(?:(?:[A-Fa-f0-9]{{1,4}}:){{7}}[A-Fa-f0-9]{{1,4}}(?![A-Fa-f0-9:])|(?:[A-Fa-f0-9]{{0,4}}:){{1,7}}:[A-Fa-f0-9:.]*)"
_PLAIN = rf"(?:(?!{_URI}|{_PATH}|{_EMAIL}|{_IPV6}|{_MAC}|{_MONEY_PREFIX}(?:{AMOUNT}))(?:{_PLAIN_CHAR}|[.．](?!\d))){{1,256}}"
_BOUNDARY = r"(?<![\dA-Za-z_.:：/／+＋\-－−])"
TIME_RANGE = (
	rf"{_BOUNDARY}{_CLOCK}(?:[ \t]*+[–~～至到][ \t]*+|[ \t]++[-－][ \t]++|-(?=\d:)){_CLOCK}(?![\d:：])"
)
TOKENS = re.compile(
	# Common integers bypass the contextual patterns; plain text is yielded in bounded chunks.
	r"(?P<space>[ \t]+)"
	+ rf"|(?P<integer>\d++(?![\dA-Za-z_@+.．:：/／年月点點时時十百千万亿兆萬億~～至到\-－−–—]|,\d|{_HS}(?:{_CURRENCY}|(?ai:{_SCALE})(?![A-Za-z])|{PERCENT}|[°℃℉]|{_MERIDIEM}|[十百千万亿兆萬億:：]|[-－−–—~～至到]{_HS}(?:[$¥￥€£]|[+＋\-－−]?[.．]?\d))))"
	+ rf"|(?P<protected>{_URI}[^\s<>\"{_URI_PUNCTUATION}]+|{_PATH}|{_EMAIL}"
	+ rf"|{_ENDPOINT}"
	+ r"|(?<![A-Za-z0-9_])[+-]?\d+(?:\.\d+)?[eE][+-]?\d+"
	+ rf"|{_MAC}"
	+ rf"|{_IPV6})"
	+ rf"|(?P<money>{MONEY_TOKEN})"
	+ rf"|(?P<datetime>{_DATE}[Tt]{_CLOCK}(?:{_HS}{_MERIDIEM})?(?:{_HS}{_ZONE})*+)(?![\d:：])"
	+ rf"|(?P<date>{_CALENDAR})"
	+ rf"|(?P<duration>{_BOUNDARY}{_CLOCK}[ \t]*+[/／][ \t]*+{_CLOCK})(?![\d:：])"
	+ rf"|(?P<time_range>{TIME_RANGE})"
	+ rf"|(?P<time>(?<![\dA-Za-z_])(?<![\d:：][:：])(?:{_CLOCK}(?:{_HS}{_MERIDIEM})?(?:{_HS}{_ZONE})*+|{_MERIDIEM_CLOCK}|{_LABELED_CLOCK}))(?![\d:：])"
	+ rf"|(?P<ratio>{_BOUNDARY}\d++(?:[ \t]*+[:：][ \t]*+\d++(?:[.,/]\d++)*+)++)(?![\d:：])"
	+ rf"|(?P<percent_range>{_PERCENT_RANGE})"
	+ rf"|(?P<number_range>{_NUMBER_RANGE})"
	+ rf"|(?P<percent>(?<![\d.．%％‰])(?:{AMOUNT}){_HS}{PERCENT}[\dA-Za-z_%％‰°℃℉]*)"
	+ rf"|(?P<temperature>(?<![\d.．%％‰°℃℉])(?:{AMOUNT}){_HS}[°℃℉][\dA-Za-z_%％‰°℃℉]*)"
	+ rf"|(?P<number>{_NUMBER})"
	+ rf"|(?P<newline>{_NEWLINE}(?:[ \t]*{_NEWLINE})*)"
	+ rf"|(?P<plain>{_PLAIN}(?=\b|\s|$)|{_PLAIN}|.)",
)

# The hosts preserve unsupported widths as a complete numeric chain, not separately rescanned suffixes.
_UNICODE_NUMBER = r"(?=\d)(?=(?![0-9])\d|[0-9]++(?:[.,][0-9]++)*+(?:．|[.,]?(?![0-9])\d))\d++(?:[.,．:：/／+\-－−＋–—]\d++)*+"
HOST_TOKENS = re.compile(
	TOKENS.pattern.replace(
		"|(?P<percent>",
		rf"|(?P<unicode_number>{_UNICODE_NUMBER})|(?P<percent>",
	)
)


def ascii_digits(raw: str) -> str:
	if raw.isascii():
		return raw
	raw = raw.translate(_WIDTH)
	if raw.isascii():
		return raw
	return "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in raw)
