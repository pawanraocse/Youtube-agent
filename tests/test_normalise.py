"""T-8 spoken-form normaliser (REQ-018 / US-011).

The acceptance oracle: no digit glyph survives in narration, and recurring names
and mixed-alphanumeric identifiers are left untouched. Each pair below is one
(written, spoken) fact; the digit-free assertion at the end is the independent check.
"""

import pytest

from studio.text.normalise import to_spoken

CASES = [
    # money
    ("It cost $3,000,000 to build.", "It cost three million dollars to build."),
    ("A toll of $1.", "A toll of one dollar."),
    ("Revenue was $31.5 per GPU hour.", "Revenue was thirty-one point five dollars per GPU hour."),
    # percent
    ("About 40% of trade passes through.", "About forty percent of trade passes through."),
    # large plain integers with grouping commas
    ("Each transit uses 197,000 cubic metres.", "Each transit uses one hundred ninety-seven thousand cubic metres."),
    ("It sits 82 feet above sea level.", "It sits eighty-two feet above sea level."),
    ("There were 0 delays.", "There were zero delays."),
    # decimals (bare)
    ("The ratio is 2.5 to one.", "The ratio is two point five to one."),
    ("It rose to 1,234.5 today.", "It rose to one thousand two hundred thirty-four point five today."),
    # years
    ("The canal opened in 1914.", "The canal opened in nineteen fourteen."),
    ("By 2025 the fee rose.", "By twenty twenty-five the fee rose."),
    ("It began in 2007.", "It began in two thousand seven."),
    # ordinals
    ("The 1st lock opens.", "The first lock opens."),
    ("Its 3rd stage is deepest.", "Its third stage is deepest."),
    # untouched: names, mixed-alnum identifiers, plain text
    ("Gatun Lake feeds it.", "Gatun Lake feeds it."),
    ("Episode trade-atlas-EP01 begins.", "Episode trade-atlas-EP01 begins."),
    ("Nothing to change here.", "Nothing to change here."),
    # sentence-final period is not a decimal
    ("They lost 5.", "They lost five."),
]


@pytest.mark.parametrize("written,spoken", CASES)
def test_spoken_form(written, spoken):
    assert to_spoken(written) == spoken


def test_no_digit_glyph_survives_narration():
    # Every case whose written form carries a digit must emit none. The mixed-alnum
    # identifier EP01 is metadata, never narration, so it is excluded here.
    narration = [w for w, _ in CASES if "EP01" not in w]
    out = " ".join(to_spoken(w) for w in narration)
    assert not any(ch.isdigit() for ch in out), out


def test_empty_string_is_unchanged():
    assert to_spoken("") == ""


def test_non_english_passes_through_untouched():
    # Only English is normalised today (LLD §2.1); other languages are returned as-is
    # rather than mangled by English number rules.
    assert to_spoken("40% in 2025", lang="hi") == "40% in 2025"


def test_absurdly_large_number_does_not_raise_and_leaves_no_glyph():
    # Beyond a trillion has no scale word; the contract is "never raises" and no digit
    # may survive. Read digit by digit rather than crash.
    out = to_spoken("A count of 9999999999999999 items.")
    assert not any(ch.isdigit() for ch in out), out


def test_pure_no_studio_imports():
    # A leaf module: it may not import from the rest of the package (import direction).
    import studio.text.normalise as m
    src = open(m.__file__).read()
    assert "from studio" not in src and "import studio" not in src


@pytest.mark.parametrize("written, spoken", [
    ("In the year 1499, it rose.", "In the year fourteen ninety-nine, it rose."),
    ("In 1066, the", "In ten sixty-six, the"),
    ("by 1066 AD", "by ten sixty-six AD"),
    ("Jacobs, 1894", "Jacobs, eighteen ninety-four"),
    ("Townsend's 1867 translation", "Townsend's eighteen sixty-seven translation"),
    ("the year 1805", "the year eighteen oh five"),
    ("the 1890s", "the eighteen nineties"),
    ("the 1990s", "the nineteen nineties"),
    # Counts and identifiers stay counts: the product-explainer case.
    ("1499 boats", "one thousand four hundred ninety-nine boats"),
    ("Section 1499 says", "Section one thousand four hundred ninety-nine says"),
    ("We sold 1,499 units", "We sold one thousand four hundred ninety-nine units"),
])
def test_years_before_1900_read_as_years_only_in_a_years_context(written, spoken):
    """Found by `studio audition`: 'In the year 1499' was read as a count."""
    assert to_spoken(written) == spoken
