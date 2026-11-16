"""T-8: spoken-form text normalisation (REQ-018 / US-011).

Kokoro reads what it is given, so `$3,000,000` becomes "dollar three comma zero..."
unless the number is written out first. `to_spoken` rewrites the numeric forms a
data-explainer script actually contains — money, percentages, decimals, ordinals,
years and plain integers — into the words a listener expects, and leaves everything
else (proper names such as "Gatun", mixed-alphanumeric ids such as "EP01", ordinary
prose) exactly as written.

Pure and dependency-free by design: it imports only the standard library, so it runs
in the default test suite with no model present and is a leaf nothing else feeds.

The word tables below are language facts, not tunables, so they live here rather than
in YAML; a future per-channel pronunciation override (e.g. how to say a place name)
would be the pack's concern, not this function's.
"""

from __future__ import annotations

import re

_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight",
         "nine", "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen",
         "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy",
         "eighty", "ninety"]
_SCALES = ["", " thousand", " million", " billion", " trillion"]

_ORDINALS = {
    "1": "first", "2": "second", "3": "third", "5": "fifth", "8": "eighth",
    "9": "ninth", "12": "twelfth",
}


def _under_thousand(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] + (f"-{_ONES[ones]}" if ones else "")
    hundreds, rest = divmod(n, 100)
    head = f"{_ONES[hundreds]} hundred"
    return f"{head} {_under_thousand(rest)}" if rest else head


def _int_to_words(n: int) -> str:
    """Cardinal words for a non-negative integer, e.g. 197000 -> 'one hundred
    ninety-seven thousand'."""
    if n == 0:
        return "zero"
    if n >= 1000 ** len(_SCALES):
        # Beyond a trillion has no name in the table. Read it digit by digit rather
        # than raise: the caller promises never to crash, and no glyph may survive.
        return _digits(str(n))
    groups: list[str] = []
    scale = 0
    while n > 0:
        n, chunk = divmod(n, 1000)
        if chunk:
            groups.append(_under_thousand(chunk) + _SCALES[scale])
        scale += 1
    return " ".join(reversed(groups))


def _ordinal_words(n: int) -> str:
    key = str(n)
    if key in _ORDINALS:
        return _ORDINALS[key]
    words = _int_to_words(n)
    # Twenty-first, thirtieth, etc.: the last word takes the ordinal suffix.
    head, _, last = words.rpartition(" ")
    tail = last.rpartition("-")[2] if "-" in last else last
    suffix = _ORDINALS.get(str(_ONES.index(tail)) if tail in _ONES else "", None)
    if suffix and "-" in last:
        last = last.rsplit("-", 1)[0] + "-" + suffix
    elif tail.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last = last + "th"
    return (f"{head} {last}" if head else last)


def _year_words(y: int) -> str:
    """Year-style reading for 1900-2099: 1914 -> 'nineteen fourteen',
    2025 -> 'twenty twenty-five', 2007 -> 'two thousand seven', 2000 -> 'two
    thousand', 1900 -> 'nineteen hundred'."""
    hi, lo = divmod(y, 100)
    if y == 1000:
        return "one thousand"
    if lo == 0:
        return f"{_int_to_words(hi)} hundred" if hi < 20 else _int_to_words(y)
    if y >= 2000 and y % 1000 < 10:
        return _int_to_words(y)          # two thousand seven
    if lo < 10:
        return f"{_int_to_words(hi)} oh {_ONES[lo]}"
    return f"{_int_to_words(hi)} {_under_thousand(lo)}"


_EARLY_YEAR = re.compile(
    r"((?:\b(?:[Ii]n|[Yy]ear|[Bb]y|[Ss]ince|[Uu]ntil|[Tt]ill|[Ff]rom|[Cc]irca|[Aa]round|[Bb]efore|[Aa]fter|c\.)\s+)"
    r"|(?:\b[A-Z][a-z]+(?:,|'s)\s+))(1[0-8]\d\d)\b(?!,\d)")
_ERA_YEAR = re.compile(r"\b(1[0-8]\d\d)(?=\s+(?:AD|BC|CE|BCE)\b)")


def _plural(words: str) -> str:
    """'eighteen ninety' -> 'eighteen nineties'; 'nineteen hundred' -> '... hundreds'."""
    return words[:-1] + "ies" if words.endswith("y") else words + "s"


def _digits(s: str) -> str:
    return " ".join(_ONES[int(c)] for c in s)


def _currency(m: re.Match) -> str:
    whole, _, frac = m.group(1).replace(",", "").partition(".")
    n = int(whole)
    if frac:
        return f"{_int_to_words(n)} point {_digits(frac)} dollars"
    return f"{_int_to_words(n)} dollar" + ("" if n == 1 else "s")


def to_spoken(text: str, *, lang: str = "en") -> str:
    """Rewrite numeric forms in `text` into spoken words. Non-numeric text — names,
    mixed-alphanumeric identifiers, prose — is returned unchanged. Never raises."""
    if lang != "en":
        return text  # only English is normalised today; other languages pass through
    # Order matters: the more specific pattern must consume its digits first.
    text = re.sub(r"\$(\d[\d,]*(?:\.\d+)?)", _currency, text)
    text = re.sub(r"(\d[\d,]*(?:\.\d+)?)%",
                  lambda m: f"{to_spoken(m.group(1))} percent", text)
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b",
                  lambda m: _ordinal_words(int(m.group(1))), text)
    text = re.sub(r"\b(\d[\d,]*)\.(\d+)\b",
                  lambda m: f"{_int_to_words(int(m.group(1).replace(',', '')))} point {_digits(m.group(2))}", text)
    text = re.sub(r"\b(\d{3}0)s\b", lambda m: _plural(_year_words(int(m.group(1)))), text)
    # Before 1900 a four-digit number is a year only in a year's context — "in 1499",
    # "the year 1066", "1066 AD", "Jacobs, 1894" — and a count otherwise ("1499 boats").
    text = re.sub(_EARLY_YEAR, lambda m: m.group(1) + _year_words(int(m.group(2))), text)
    text = re.sub(_ERA_YEAR, lambda m: _year_words(int(m.group(1))), text)
    text = re.sub(r"\b(\d{4})\b",
                  lambda m: _year_words(int(m.group(1)))
                  if 1900 <= int(m.group(1)) <= 2099 else _int_to_words(int(m.group(1))), text)
    text = re.sub(r"\b(\d[\d,]*)\b",
                  lambda m: _int_to_words(int(m.group(1).replace(",", ""))), text)
    return text
