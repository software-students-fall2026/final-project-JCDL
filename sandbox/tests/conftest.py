"""Shared test model for the sandbox tests."""

import copy

import pytest

MODEL = {
    "name": "Test model",
    "inputs": {"gap": {"label": "Gap", "value": 0.0, "min": -5, "max": 5}},
    "steps": [
        {
            "id": "death",
            "kind": "chance",
            "outcome": "died",
            "input": "gap",
            "formula": "step",
            "params": {"threshold": 0, "below": 1.0, "above": 0.0},
            "notes": "first idea",
        },
        {
            "id": "result",
            "kind": "choice",
            "outcomes": {
                "grew": {
                    "input": "gap",
                    "formula": "linear",
                    "params": {"slope": 0, "intercept": 0},
                },
                "other": {
                    "input": "gap",
                    "formula": "linear",
                    "params": {"slope": 0, "intercept": 0},
                },
            },
        },
        {
            "id": "growth",
            "kind": "amount",
            "when": ["grew"],
            "formula": "uniform",
            "params": {"low": 1, "high": 2},
        },
    ],
}


@pytest.fixture
def example():
    """A fresh copy of the test model.

    Death is certain when gap is below 0 and never happens from 0 up. A
    survivor grows or not with even odds, and growth is between 1 and 2.
    """
    return copy.deepcopy(MODEL)
