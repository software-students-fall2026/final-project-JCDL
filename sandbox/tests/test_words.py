"""Tests for how numbers are written on the page."""

from walk import words


def test_pct_rounds_half_up():
    assert words.pct(0.333) == "33%"
    assert words.pct(0.125) == "13%"
    assert words.pct(1) == "100%"


def test_one_drops_a_trailing_zero():
    assert words.one(10) == "10"
    assert words.one(6.44) == "6.4"
    assert words.one(0.25) == "0.3"


def test_pct1_keeps_a_decimal_only_under_ten_percent():
    assert words.pct1(0.021) == "2.1%"
    assert words.pct1(0.28) == "28%"


def test_shown_handles_numbers_and_words():
    assert words.shown(0.5) == "0.5"
    assert words.shown(12.0) == "12"
    assert words.shown(1.23456) == "1.23"
    assert words.shown("bell") == "bell"


def test_duration_picks_the_largest_unit_that_reads_well():
    assert words.duration(7 * words.DAY) == "7 days"
    assert words.duration(34 * words.HOUR) == "34 hours"
    assert words.duration(600) == "10 minutes"
    assert words.duration(90) == "90 seconds"
