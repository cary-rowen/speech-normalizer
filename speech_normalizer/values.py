"""Semantic values accepted by the verbalizer; months are one-based."""

from dataclasses import dataclass
from datetime import date
import re
from typing import Literal, NamedTuple


@dataclass(frozen=True, slots=True)
class Number:
	"""A decimal string, preserving signs, grouping and fractional zeros."""

	digits: str


@dataclass(frozen=True, slots=True)
class Version:
	"""At least two ASCII digit components, read individually rather than as decimals."""

	parts: tuple[str, ...]

	def __post_init__(self) -> None:
		if len(self.parts) < 2 or not all(part.isascii() and part.isdecimal() for part in self.parts):
			raise ValueError("A version needs at least two nonempty ASCII digit groups")


@dataclass(frozen=True, slots=True)
class DottedNumber:
	"""Three or more unlabeled digit groups; each follows the ordinary spelling threshold."""

	parts: tuple[str, ...]

	def __post_init__(self) -> None:
		if len(self.parts) < 3 or not all(part.isascii() and part.isdecimal() for part in self.parts):
			raise ValueError("A dotted number needs at least three nonempty ASCII digit groups")


@dataclass(frozen=True, slots=True)
class IPv4:
	"""Four decimal octets, preserving leading zeros for digit spelling."""

	parts: tuple[str, ...]

	def __post_init__(self) -> None:
		if len(self.parts) != 4 or not all(
			part.isascii() and part.isdecimal() and len(part) <= 3 and int(part) <= 255 for part in self.parts
		):
			raise ValueError("An IPv4 address needs four ASCII decimal octets from 0 to 255")


@dataclass(frozen=True, slots=True)
class Money:
	"""A decimal amount and an explicit currency code, validated when read."""

	amount: str
	currency: str


@dataclass(frozen=True, slots=True)
class Date:
	"""A calendar date with one-based months; year or day may be omitted."""

	year: int | None
	month: int | None = None
	day: int | None = None

	def __post_init__(self) -> None:
		if self.month is None and (self.year is None or self.day is not None):
			raise ValueError("A date needs a year or month; a day needs a month")
		date(
			self.year if self.year is not None else 2000,
			self.month if self.month is not None else 1,
			self.day if self.day is not None else 1,
		)


def _check_seconds(value: str | None) -> None:
	if value is not None and (
		not re.fullmatch(r"[0-9]{1,2}(?:\.[0-9]+)?", value) or int(value.split(".")[0]) > 59
	):
		raise ValueError("Seconds must be between 0 and 59, with an optional decimal fraction")


@dataclass(frozen=True, slots=True)
class Time:
	"""A clock time; second is a decimal string and utc_offset is minutes from UTC."""

	hour: int
	minute: int = 0
	second: str | None = None
	meridiem: Literal["am", "pm"] | None = None
	utc_offset: int | None = None
	exact: bool = True

	def __post_init__(self) -> None:
		_check_seconds(self.second)
		if not 0 <= self.hour <= 24 or not 0 <= self.minute <= 59:
			raise ValueError("Invalid clock time")
		if self.hour == 24 and (self.minute or self.second and self.second.strip("0.")):
			raise ValueError("Only midnight can use hour 24")
		if self.meridiem is not None and (self.meridiem not in ("am", "pm") or not 1 <= self.hour <= 12):
			raise ValueError("AM/PM requires an hour from 1 to 12")
		if self.utc_offset is not None and abs(self.utc_offset) > 14 * 60:
			raise ValueError("UTC offset exceeds 14 hours")


@dataclass(frozen=True, slots=True)
class Duration:
	"""Elapsed time; minutes may exceed 59 only when hours is omitted."""

	minutes: int
	seconds: str = "0"
	hours: int | None = None

	def __post_init__(self) -> None:
		_check_seconds(self.seconds)
		if self.minutes < 0 or self.hours is not None and (self.hours < 0 or self.minutes > 59):
			raise ValueError("Invalid duration")


@dataclass(frozen=True, slots=True)
class DateTime:
	"""An explicitly paired date and clock time."""

	date: Date
	time: Time


@dataclass(frozen=True, slots=True)
class Percent:
	"""A decimal amount in percent, or per mille when per_mille is True."""

	amount: str
	per_mille: bool = False


@dataclass(frozen=True, slots=True)
class Temperature:
	"""A degree amount, with an optional explicit Celsius or Fahrenheit scale."""

	amount: str
	unit: Literal["°", "℃", "℉"]

	def __post_init__(self) -> None:
		if self.unit not in ("°", "℃", "℉"):
			raise ValueError("Unsupported temperature unit")


@dataclass(frozen=True, slots=True)
class Ratio:
	"""Two nonnegative integer terms, validated when read."""

	left: int
	right: int


@dataclass(frozen=True, slots=True)
class Pair:
	"""Two explicit semantic values joined by a to/of relation."""

	first: Time | Duration | Money | Percent | Number
	second: Time | Duration | Money | Percent | Number
	relation: Literal["to", "of"]


Value = (
	Number
	| DottedNumber
	| Version
	| IPv4
	| Money
	| Date
	| Time
	| DateTime
	| Duration
	| Percent
	| Temperature
	| Ratio
	| Pair
)


class Span(NamedTuple):
	"""An inclusive start and exclusive end in source code points; None preserves the text."""

	start: int
	end: int
	value: Value | None
