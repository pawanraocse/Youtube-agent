"""D-5: the objective packaging and script rules, known-bad and known-good."""

import pytest

from studio.checks.packaging import check_opening, check_packaging, check_script_length
from studio.core.config import Format

GOOD = {"titles": ["How Switzerland kept its gold through two wars",
                   "The quiet deal that saved a neutral bank system"],
        "thumbnail_concept": "host + vault", "thumbnail_text": "Nobody checked", "promise": "p"}


def test_good_packaging_passes():
    assert check_packaging(GOOD) == []


@pytest.mark.parametrize("over, check, says", [
    ({"titles": ["x" * 101]}, "title", "limit is 100"),
    ({"titles": ["y" * 61, "z" * 70]}, "title", "fits 60"),
    ({"titles": ["THE GOLD THAT VANISHED"]}, "title", "all-caps"),
    ({"thumbnail_text": None}, "thumbnail_text", "missing"),
    ({"thumbnail_text": "four words is many"}, "thumbnail_text", "limit is 3"),
    ({"thumbnail_text": "Swiss GOLD"}, "thumbnail_text", "repeats the lead title (gold)"),
])
def test_bad_packaging_is_named(over, check, says):
    found = check_packaging(GOOD | over)
    assert any(f.check == check and says in f.detail for f in found), found


def test_filler_words_do_not_count_as_repeats():
    assert check_packaging(GOOD | {"thumbnail_text": "How the"}) == []


def test_a_filler_opening_is_refused_and_a_cold_open_passes():
    assert check_opening([{"text": "Welcome back to the channel!"}, {"text": "Today, gold."}])
    assert check_opening([{"text": "In 1940 the vault was empty."}, {"text": "Nobody knew."}]) == []
    assert check_opening([{"text": "a"}, {"text": "b"}, {"text": "subscribe now"}]) == []  # close, not open


def test_script_length_follows_the_format_band():
    fmt = Format.load("data-explainer")          # 6-8 minutes
    chunk = lambda n: [{"text": " ".join(["word"] * n)}]  # noqa: E731
    assert check_script_length(chunk(1050), fmt) == []
    assert "about 2.0 min" in str(check_script_length(chunk(300), fmt)[0])
    assert check_script_length(chunk(1500), fmt)        # 10 min is over 8 + 15 %


def test_hype_words_warn_and_do_not_block():
    found = check_packaging(GOOD | {"titles": ["The secret deal that saved a neutral bank",
                                               "An INSANE gold run"],
                                    "thumbnail_text": "Epic vault"})
    hype = [f for f in found if f.check == "hype"]
    assert [f.detail.split(" uses ")[0] for f in hype] == ["title 0", "title 1", "thumbnail_text"]
    assert all(f.warn for f in hype) and "(warning)" in str(hype[0])
    assert check_packaging(GOOD | {"titles": ["How secretaries kept the epicentre running"]}) == []
