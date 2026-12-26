"""Freeze Python readings for exact Kotlin parity; independent expectations remain in the source corpora."""

import base64
import json
from pathlib import Path
import sys

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from speech_normalizer import normalize  # noqa: E402

currencies = {"$": "USD", "¥": "CNY", "￥": "CNY", "£": "GBP"}
sources: dict[str, None] = {}
for name in ("en", "zh"):
	for case in json.loads((root / f"tests/cases/{name}.json").read_text(encoding="utf-8")):
		sources[case["input"]] = None
for name in ("fallback.tsv", "kotlin-readings.tsv"):
	for row in (root / "tests/shared" / name).read_text(encoding="utf-8").splitlines():
		sources[row.split("\t")[1]] = None
for name in (
	"money.tsv",
	"versions.tsv",
	"decimals.tsv",
	"kotlin-money-widths.tsv",
	"rules-contract.tsv",
	"ipv4.tsv",
):
	for row in (root / "tests/shared" / name).read_text(encoding="utf-8").splitlines():
		sources[row.split("\t")[0]] = None
for row in (root / "tests/shared/kotlin-fallback.txt").read_text(encoding="utf-8").splitlines():
	sources[row] = None
for hour in (0, 2, 8, 12, 13, 23, 24, 25):
	for minute in (0, 5, 59, 60):
		for suffix in (" AM", " PM", " a.m.", "", ":30.50", ":60"):
			sources[f"{hour:02}:{minute:02}{suffix}"] = None
for text in (
	"29/02/2024",
	"02/29/2024",
	"03/04/2026",
	"3月4日",
	"2月29日",
	"2月30日",
	"2026-03-04T08:05:06.50Z",
	"2026-03-04T08:05+08:00",
	"2026-03-04T08:05-05:30",
	"2026-03-04T08:05+14:01",
	"2026-03-04T08:05 AM",
	"12點30分",
	"时长1時30分",
	"比例3:2",
	"score 2:1",
	"ratio 1:0",
	"odds 10:3",
	"温度-3.5℃",
	"-1.00℉",
	".5%",
	"+.5℃",
	"１２.５０元",
	"１００ USD",
	"v1.２",
	"##标签",
	"（#标签）",
	"12:30.5",
	"1000万人",
):
	sources[text] = None
for label in ("duration:", "elapsed ", "remaining ", "countdown ", "耗时", "剩余时间 ", "倒計時", "已播放"):
	for clock in ("01:30", "01:00:00", "12:30.5", "1时30分", "1時30分", "12点30分"):
		for ending in ("", ", 50%", "\n+.5", "+ .5"):
			sources[label + clock + ending] = None

for label in ("version ", "verſion ", "buİld ", "duratıon ", "ratıo ", "DURATION ", "RATIO "):
	for value in ("1.2", "12:30", "3:2"):
		sources[label + value] = None


def encode(text: str) -> str:
	return base64.b64encode(text.encode()).decode("ascii")


lines = []
for source in sources:
	for threshold in (2, 4, 9, 17):
		readings = [
			normalize(
				source,
				locale,
				currencies=currencies,
				spell_from=threshold,
				preserve_integers=True,
				preserve_unicode_numbers=True,
			)
			for locale in ("zh-CN", "en-US")
		]
		lines.append("\t".join((str(threshold), encode(source), *(encode(value) for value in readings))))
text = "\n".join(lines) + "\n"
target = root / "tests/shared/rules-parity.tsv"
if "--check" in sys.argv:
	assert target.read_text(encoding="utf-8") == text, "Run tools/sync_rule_fixtures.py"
else:
	target.write_text(text, encoding="utf-8", newline="\n")
print(f"{len(sources)} inputs, {len(lines) * 2} exact language/threshold checks")
