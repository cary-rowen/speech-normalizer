"""Currency identifiers; ambiguous symbols require a host mapping."""

CURRENCY_ALIASES: dict[str, str | None] = {
	"$": None,
	"¥": None,
	"￥": None,
	"£": None,
	"USD": "USD",
	"US$": "USD",
	"美元": "USD",
	"美金": "USD",
	"CNY": "CNY",
	"RMB": "CNY",
	"人民币": "CNY",
	"人民幣": "CNY",
	"元": "CNY",
	"yuan": "CNY",
	"HKD": "HKD",
	"HK$": "HKD",
	"港元": "HKD",
	"港币": "HKD",
	"港幣": "HKD",
	"EUR": "EUR",
	"€": "EUR",
	"欧元": "EUR",
	"歐元": "EUR",
	"euro": "EUR",
	"euros": "EUR",
	"GBP": "GBP",
	"英镑": "GBP",
	"英鎊": "GBP",
	"JPY": "JPY",
	"日元": "JPY",
	"日圓": "JPY",
	"yen": "JPY",
	"Yen": "JPY",
	"dollar": None,
	"pound": None,
}

FRACTION_DIGITS = {"USD": 2, "CNY": 2, "HKD": 2, "EUR": 2, "GBP": 2, "JPY": 0}

SYMBOL_CURRENCIES = {
	"$": ("USD", "HKD"),
	"¥": ("CNY", "JPY"),
	"￥": ("CNY", "JPY"),
	"€": ("EUR",),
	"£": ("GBP",),
}
