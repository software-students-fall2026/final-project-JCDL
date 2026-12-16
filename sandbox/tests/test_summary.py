"""Tests for the last page and the text it copies out."""

import json

from walk import summary
from walk.decisions import DEFAULTS, with_values

CHANGED = with_values(DEFAULTS, f_lo=5, wf2=8, dd1=4, k_mid=67, tg2=70)


def test_nothing_changed_says_so_everywhere():
    found = summary.summary(DEFAULTS, [])
    assert not found["changes"]
    assert found["copy"]["lines"] == summary.NOTHING
    assert found["copy"]["block"] == summary.NOTHING
    assert "Step 8: Rewards (not decided)" in found["copy"]["notes"]


def test_changes_name_the_field_its_place_and_both_values():
    found = {change["k"]: change for change in summary.changes(CHANGED)}
    assert set(found) == {"f_lo", "wf2", "dd1", "k_mid", "tg2"}
    assert found["wf2"]["label"] == "Whispering Woods, Checkpoint 2: fatigue"
    assert found["dd1"]["label"] == "Sunscorch Desert, Checkpoint 1: damage"
    assert (found["wf2"]["was"], found["wf2"]["now"]) == ("4", "8")
    assert found["k_mid"]["path"] == "expeditions.odds.death_curve.midpoint"


def test_config_lines_use_the_configs_own_units_and_skip_non_config_choices():
    lines = summary.config_lines(CHANGED).splitlines()
    assert "expeditions.odds.death_curve.midpoint: 0.95 -> 0.67" in lines
    assert "expeditions.biomes.whispering_woods.checkpoints[1].fatigue: 4 -> 8" in lines
    assert len(lines) == 4 + 3
    assert not any("tg2" in line or "target" in line for line in lines)


def test_the_config_block_is_json_shaped_like_the_config():
    block = summary.config_block(CHANGED)
    found = json.loads(block[: block.index("\n\nLists")])
    assert found["expeditions"]["odds"]["death_curve"] == {"midpoint": 0.67}
    woods = found["expeditions"]["biomes"]["whispering_woods"]["checkpoints"]
    assert woods == {"1": {"fatigue": 8}}
    assert found["blobs"]["founder_base_ranges"]["health"] == {"0": 5}


def test_notes_list_changed_numbers_and_all_lists_every_number():
    notes = summary.notes(CHANGED, ["founders"])
    assert "Step 1: Founders (decided)" in notes
    assert "  Lowest a founder stat can be: 5 (engine: 8)" in notes
    assert "Highest a founder stat can be" not in notes
    everything = summary.notes(CHANGED, ["founders"], everything=True)
    assert "  Highest a founder stat can be: 12  [" in everything
    assert everything.count("\n  ") == len(DEFAULTS)


def test_the_result_compares_your_numbers_with_the_engines():
    text = summary.result(with_values(DEFAULTS, wd2=1, wd3=1))
    assert text.startswith("With these decisions")
    assert "With the engine's numbers today: 80%, 61% and 45%." in text
