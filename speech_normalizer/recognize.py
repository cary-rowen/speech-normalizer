"""Patterns for numeric expressions and protected text."""

import re
import unicodedata

from .currencies import CURRENCY_ALIASES


_WIDTH = str.maketrans("０１２３４５６７８９．，：／－＋％−–", "0123456789.,:/-+%--")
_SPACE = r"[ \t\u00a0\u202f]"
# Keep comma decimals with dot grouping whole; parsing rejects this unsupported format.
_DECIMAL = r"\d+(?:[.．]\d{3})+[,，]\d+|\d+(?:[,，]\d+)*(?:[.．]\d+)*|(?<![\dA-Za-z_.．])[.．]\d+"
_AMOUNT = rf"[+＋\-－−]?(?:{_DECIMAL})"
_CURRENCY = (
	"(?:"
	+ "|".join(
		re.escape(name)
		for name in sorted(CURRENCY_ALIASES, key=len, reverse=True)
		if name not in ("dollar", "pound")
	)
	+ ")"
)
_PREFIX_CURRENCIES = tuple(
	name for name in CURRENCY_ALIASES if name not in ("元", "圆", "圓", "yuan", "yen", "Yen", "euros")
)
_CURRENCY_INITIALS = re.escape("".join(dict.fromkeys(name[0] for name in _PREFIX_CURRENCIES)))
_PREFIX = (
	"(?:" + "|".join(re.escape(name) for name in sorted(_PREFIX_CURRENCIES, key=len, reverse=True)) + ")"
)
_MONEY_PREFIX = rf"(?=[{_CURRENCY_INITIALS}]){_PREFIX}{_SPACE}*(?:[$¥￥€£]{_SPACE}*)?"
_MONEY_SUFFIX = rf"{_SPACE}*{_CURRENCY}(?![\dA-Za-z_\u3400-\u9fff\uf900-\ufaff])"
_MONEY_SCALE = rf"(?:{_SPACE}*[百千万萬亿億兆元]+|[A-Za-z]+|{_SPACE}+(?i:k|m|b|t|mn|bn|thousand|million|billion|trillion)(?![A-Za-z]))?"
_CLOCK = r"\d{1,3}[ \t]*[:：][ \t]*\d{2}(?:[ \t]*[:：][ \t]*\d{2}(?:[.．]\d+)?)?"
_DATE = r"\d{4}[-－–/／.．]\d{1,2}[-－–/／.．]\d{1,2}"
_NUMERIC_DATE = (
	rf"(?<![\dA-Za-z_./／．－–-])(?:{_DATE}|\d{{1,2}}[-－–/／.．]\d{{1,2}}[-－–/／.．]\d{{4}})"
	+ r"(?![\d./／．－–-])"
)
_PERCENT = r"[%％‰]"
_LABELED_CLOCK = r"\d{1,2}[点點时時]\d{1,2}分(?:\d{1,2}(?:[.．]\d+)?秒)?(?!\d)"
_MERIDIEM = r"[aApP]\.?[mM]\.?(?![A-Za-z])"
_MERIDIEM_CLOCK = rf"\d{{1,2}}(?:[.．]\d{{2}})?{_SPACE}*{_MERIDIEM}"
_ZONE_SIGN = r"[+＋\-－−–]"
_ZONE = rf"(?:[Zz](?![A-Za-z])|{_ZONE_SIGN}[ \t]*\d{{2}}[:：]\d{{2}})(?![\d:：])"
_NUMBER = rf"(?:(?<![\dA-Za-z_%％‰])[+＋\-－−])?(?:{_DECIMAL})"
_NEWLINE = r"[\n-\r\x1c-\x1e\x85\u2028\u2029]"
_PLAIN_CHAR = r"[^\d\n-\r\x1c-\x1e\x85\u2028\u2029$¥￥€£+＋\-－−.．]"
_MAC = r"(?<![A-Za-z0-9_])(?:[A-Fa-f0-9]{2}:){5}[A-Fa-f0-9]{2}(?![A-Fa-f0-9])"
_PLAIN = (
	rf"(?:(?!(?i:https?://|www\.)|{_MAC}|{_MONEY_PREFIX}(?:{_AMOUNT})){_PLAIN_CHAR}|[.．](?!\d)){{1,256}}"
)
_BOUNDARY = r"(?<![\dA-Za-z_.:：/／+＋\-－−])"
TIME_RANGE = rf"{_BOUNDARY}{_CLOCK}(?:[ \t]*[–~～至到][ \t]*|[ \t]+[-－][ \t]+|-(?=\d:)){_CLOCK}(?![\d:：])"
TOKENS = re.compile(
	# Common integers bypass the contextual patterns; plain text is yielded in bounded chunks.
	r"(?P<space>[ \t]+)"
	+ rf"|(?P<integer>\d+(?![\dA-Za-z_@+.,，．:：/／年月点點时時\-－–]|{_SPACE}*(?:{_CURRENCY}|{_PERCENT}|{_MERIDIEM}|[:：])))"
	+ r"|(?P<protected>(?i:https?://|www\.)[^\s]+|[A-Za-z0-9_.+-]{1,64}@[A-Za-z0-9.-]+\.[A-Za-z]+"
	+ r"|(?<![A-Za-z0-9_])[+-]?\d+(?:\.\d+)?[eE][+-]?\d+"
	+ rf"|{_MAC}"
	+ r"|(?:[A-Fa-f0-9]{0,4}:){1,7}:[A-Fa-f0-9:]*)"
	+ rf"|(?P<money>(?<![A-Za-z0-9_])[+＋\-－−]?{_MONEY_PREFIX}(?:{_AMOUNT})(?:{_MONEY_SUFFIX})?{_MONEY_SCALE}"
	+ rf"|(?<![\d.,，．])(?:{_AMOUNT}){_MONEY_SUFFIX})"
	+ rf"|(?P<datetime>(?<![\dA-Za-z_./-]){_DATE}[Tt]{_CLOCK}(?:[ \t]*{_ZONE})?)(?![\d:：])"
	+ rf"|(?P<date>{_NUMERIC_DATE}|(?<!\d)(?:\d{{4}}年(?:\d+月(?:\d+[日号號])?)?|\d+月\d+[日号號])(?!\d))"
	+ rf"|(?P<duration>{_BOUNDARY}{_CLOCK}[ \t]*[/／][ \t]*{_CLOCK})(?![\d:：])"
	+ rf"|(?P<time_range>{TIME_RANGE})"
	+ rf"|(?P<time>(?<![\dA-Za-z_:：])(?:{_CLOCK}(?:{_SPACE}*{_MERIDIEM})?(?:[ \t]*{_ZONE})?|{_MERIDIEM_CLOCK}|{_LABELED_CLOCK}))(?![\d:：])"
	+ rf"|(?P<ratio>{_BOUNDARY}\d+[ \t]*[:：][ \t]*\d+)(?![\d:：])"
	+ rf"|(?P<percent>(?<![\d.．%％‰])(?:{_AMOUNT})[ \t]*{_PERCENT})"
	+ rf"|(?P<number>{_NUMBER})"
	+ rf"|(?P<newline>{_NEWLINE}(?:[ \t]*{_NEWLINE})*)"
	+ rf"|(?P<plain>{_PLAIN}(?=\b|\s|$)|{_PLAIN}|.)",
)


def ascii_digits(raw: str) -> str:
	if raw.isascii():
		return raw
	raw = raw.translate(_WIDTH)
	if raw.isascii():
		return raw
	return "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in raw)
