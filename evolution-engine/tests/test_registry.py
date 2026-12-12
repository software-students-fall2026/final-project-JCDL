"""Tests for how features register action handlers and tick steps."""

import pytest

from engine.features import load_features
from engine.registry import Registry


def test_a_handler_is_found_by_its_action_type():
    """A handler is found by its action type."""
    registry = Registry()

    @registry.action_handler("give_love")
    def give_love(_ctx):
        return "loved"

    assert registry.handlers["give_love"] is give_love


def test_two_handlers_for_one_type_are_refused():
    """Two handlers for one type are refused."""
    registry = Registry()
    registry.action_handler("give_love")(lambda ctx: None)
    with pytest.raises(ValueError):
        registry.action_handler("give_love")(lambda ctx: None)


def test_steps_run_lowest_order_first_whatever_the_order_they_were_added():
    """Steps run lowest order first whatever the order they were added."""
    registry = Registry()

    @registry.tick_step(order=30)
    def third(_step):
        pass

    @registry.tick_step(order=10)
    def first(_step):
        pass

    @registry.tick_step(order=20)
    def second(_step):
        pass

    assert [step.run for step in registry.steps()] == [first, second, third]


def test_load_features_imports_each_module_named(monkeypatch):
    """Load features imports each module named."""
    imported = []
    monkeypatch.setattr("importlib.import_module", imported.append)
    load_features(("engine.one", "engine.two"))
    assert imported == ["engine.one", "engine.two"]
