"""Exact monetary parsing; TOKEN and ENDPOINT also generate the Kotlin grammar."""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
import re

from .currencies import CURRENCY_ALIASES, SYMBOL_CURRENCIES
from .values import Money, Pair

HORIZONTAL_SPACE = r"[^\S\r\n\v\f\x1c-\x1e\x85\u2028\u2029]"
SPACE = HORIZONTAL_SPACE + "*"
SPACE_POSSESSIVE = HORIZONTAL_SPACE + "*+"
CURRENCY = "(?:" + "|".join(re.escape(s) for s in sorted(CURRENCY_ALIASES, key=len, reverse=True)) + ")"
PREFIX = (
	"(?:"
	+ "|".join(
		re.escape(s)
		for s in sorted(CURRENCY_ALIASES, key=len, reverse=True)
		if s not in ("元", "圆", "圓", "yuan", "yen", "Yen", "euro", "euros", "dollar", "pound")
	)
	+ ")"
)
SCALES = {
	"万": 4,
	"萬": 4,
	"亿": 8,
	"億": 8,
	"万亿": 12,
	"萬億": 12,
	"thousand": 3,
	"million": 6,
	"billion": 9,
	"trillion": 12,
}
SCALE = "(?:" + "|".join(sorted(SCALES, key=len, reverse=True)) + ")"
# Consume unsupported scales and malformed decimals whole; do not normalize their prefixes.
RAW_NUMBER = r"[+＋\-－−]?(?:\d++(?:[.,．]\d++)*+|[.．]\d++)"
HAN = r"[\u3400-\u9fff\uf900-\ufaff]"
UNIT_END = rf"(?:(?!{HAN})|(?=[至到]{SPACE}(?:{PREFIX}|[\d+＋\-－−.．])))"
RAW_SCALE = rf"(?:{SPACE}[十百千万亿兆萬億]++(?={SPACE}{CURRENCY}{UNIT_END}|{UNIT_END})|{SPACE}(?ai:thousand|million|billion|trillion)(?![A-Za-z])|[A-Za-z]+)?"
LABEL = rf"{PREFIX}{SPACE}(?:[$¥￥€£]{SPACE})?"
HEAD = rf"[+＋\-－−]?{LABEL}"
TAIL = rf"(?!{SPACE}[$¥￥€£]{SPACE}[\d.．]){SPACE}{CURRENCY}{UNIT_END}"
BARE = rf"{RAW_NUMBER}{RAW_SCALE}"
WITH_PREFIX = rf"{HEAD}{BARE}(?:{TAIL})?"
WITH_SUFFIX = rf"{BARE}{TAIL}"
ANY_ENDPOINT = rf"(?:{HEAD})?{BARE}(?:{TAIL})?"
SEPARATOR = rf"{SPACE}[-–—~～至到]{SPACE}"
INITIALS = re.escape("".join(dict.fromkeys(s[0] for s in CURRENCY_ALIASES)))
_CANDIDATE = (
	rf"(?=[\d+＋\-－−.．{INITIALS}])(?<![A-Za-z0-9_.,．])(?:"
	rf"(?:{WITH_PREFIX}|{WITH_SUFFIX})(?:{SEPARATOR}{ANY_ENDPOINT}(?:{SEPARATOR}{ANY_ENDPOINT})*+)?+|"
	rf"{BARE}{SEPARATOR}(?:{WITH_PREFIX}|{WITH_SUFFIX})(?:{SEPARATOR}{ANY_ENDPOINT})*+)"
)
# Validate after consuming the candidate; a rejected tail must not restart inside an amount.
_LABEL_POSSESSIVE = rf"{PREFIX}{SPACE_POSSESSIVE}(?:[$¥￥€£]{SPACE_POSSESSIVE})?"
_OP_TAIL = rf"[:：/／+＋\-－−–—~～至到](?:{SPACE_POSSESSIVE}[+＋\-－−–—])?{SPACE_POSSESSIVE}"
_PROTECTED_ENDPOINT = (
	rf"(?:[+＋\-－−]?{_LABEL_POSSESSIVE})?{RAW_NUMBER}"
	rf"(?:{SPACE_POSSESSIVE}(?:[十百千万亿兆萬億]++|[A-Za-z]++))?"
	rf"(?:{SPACE_POSSESSIVE}{CURRENCY}{UNIT_END})?"
)
INVALID_TAIL = (
	rf"(?:[\d_@$¥￥€£]|\s*+(?:[\d]|[^\W\d_]|[%％‰°℃℉]|[.,．][.．]?\d)|"
	rf"{SPACE_POSSESSIVE}{_OP_TAIL}{_PROTECTED_ENDPOINT})"
)
TOKEN = (
	_CANDIDATE
	+ rf"(?:(?={INVALID_TAIL}){SPACE_POSSESSIVE}(?:(?:[,.．]|{_OP_TAIL}){_PROTECTED_ENDPOINT}(?:(?:[,.．]|{SPACE_POSSESSIVE}{_OP_TAIL}){_PROTECTED_ENDPOINT})*+[^\s,，。;；!?！？()（）]*+|[^\s,，。;；!?！？()（）]++))?+"
)
ENDPOINT = (
	rf"([+-]?)(?:({PREFIX})(?:{SPACE_POSSESSIVE}([$¥￥€£]))?{SPACE_POSSESSIVE})?"
	rf"([+-]?(?:[0-9][0-9,.]*|\.[0-9]+))(?:{SPACE_POSSESSIVE}((?ai:{SCALE})))?(?:{SPACE_POSSESSIVE}({CURRENCY}))?"
)
_ENDPOINT = re.compile(ENDPOINT)
_RANGE = re.compile(rf"({ANY_ENDPOINT}){SEPARATOR}({ANY_ENDPOINT})")
_NUMBER = re.compile(r"[+-]?(?:(?:[1-9][0-9]{0,2}(?:,[0-9]{3})++|[0-9]++)(?:\.[0-9]++)?|\.[0-9]++)")


def _code(label: str, currencies: Mapping[str, str]) -> str | None:
	return CURRENCY_ALIASES.get(label) or currencies.get(label)


@dataclass(frozen=True, slots=True)
class _Endpoint:
	amount: str
	currency: str | None
	scale: str
	allowed: frozenset[str] | None
	has_suffix: bool


def _endpoint(raw: str, currencies: Mapping[str, str]) -> _Endpoint | None:
	match = _ENDPOINT.fullmatch(raw)
	if match is None:
		return None
	sign, prefix, symbol, number, scale, suffix = match.groups()
	if symbol and prefix in SYMBOL_CURRENCIES:
		return None
	if prefix in SYMBOL_CURRENCIES and suffix in SYMBOL_CURRENCIES:
		return None
	if not _NUMBER.fullmatch(number) or sign and number[0] in "+-":
		return None
	allowed = None
	code = None
	for label in (prefix, symbol, suffix):
		if not label:
			continue
		resolved = _code(label, currencies)
		options = frozenset(SYMBOL_CURRENCIES.get(label, (resolved,) if resolved else ()))
		allowed = options if allowed is None else allowed & options
		if not allowed:
			return None
		if resolved in allowed:
			code = resolved
	normalized_scale = (scale or "").lower()
	if normalized_scale and normalized_scale not in SCALES:
		return None
	return _Endpoint(sign + number, code, normalized_scale, allowed, bool(suffix))


def _shift(raw: str, power: int) -> str:
	if not power:
		return raw
	sign = raw[:1] if raw[0] in "+-" else ""
	whole, _, fraction = raw[len(sign) :].replace(",", "").partition(".")
	whole = (whole + fraction[:power] + "0" * max(0, power - len(fraction))).lstrip("0") or "0"
	fraction = fraction[power:].rstrip("0")
	return sign + whole + ("." + fraction if fraction else "")


def parse_money(raw: str, currencies: Mapping[str, str]) -> Money | Pair | None:
	"""Resolve exact amounts; ambiguous ranges and conflicting currencies remain unchanged."""
	single = _endpoint(raw, currencies)
	if single is not None:
		return (
			Money(_shift(single.amount, SCALES.get(single.scale, 0)), single.currency)
			if single.currency
			else None
		)
	range_match = _RANGE.fullmatch(raw)
	if range_match is None:
		return None
	first = _endpoint(range_match[1], currencies)
	if first is None:
		return None
	last = _endpoint(range_match[2], currencies)
	if last is None:
		return None
	separator = raw[range_match.end(1) : range_match.start(2)].strip()
	if separator == "-" or first.allowed is None or last.allowed is None:
		return None
	if first.currency is None or first.currency != last.currency:
		return None
	# A trailing scale may apply to both endpoints unless each has its own unit.
	if first.scale != last.scale and not (first.has_suffix and last.has_suffix):
		return None
	code = first.currency
	first_amount = _shift(first.amount, SCALES.get(first.scale, 0))
	last_amount = _shift(last.amount, SCALES.get(last.scale, 0))
	if Decimal(first_amount.replace(",", "")) > Decimal(last_amount.replace(",", "")):
		return None
	return Pair(
		Money(first_amount, code),
		Money(last_amount, code),
		"to",
	)
