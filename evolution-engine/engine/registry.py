"""The one place where features plug into the engine.

A feature never edits the loop. It registers itself here instead:

- an action handler, for one action type (data contract, `actions`), and
- a tick step, which runs for every active world each time its clock moves.

    from engine.registry import action_handler, tick_step

    @action_handler("give_love")
    def give_love(ctx):
        ...

    @tick_step(order=20)
    def fade_love(step):
        ...

The feature's module is then named once in engine/features.py, so the engine
imports it at start-up. Steps run lowest `order` first. Leave gaps between
numbers (10, 20, 30) so a later step can slot in between.
"""

from typing import Callable, NamedTuple


class Step(NamedTuple):
    """A tick step: when it runs, its name for logs, and the function."""

    order: int
    name: str
    run: Callable


class Registry:
    """The action handlers and tick steps the engine knows about."""

    def __init__(self):
        self.handlers = {}
        self._steps = []

    def action_handler(self, action_type):
        """Register a function as the handler for one action type."""

        def register(function):
            if action_type in self.handlers:
                raise ValueError(f"{action_type} already has a handler")
            self.handlers[action_type] = function
            return function

        return register

    def tick_step(self, order):
        """Register a function to run for every active world on each step."""

        def register(function):
            self._steps.append(Step(order, function.__name__, function))
            return function

        return register

    def steps(self):
        """The tick steps, in the order they run."""
        return sorted(self._steps, key=lambda step: (step.order, step.name))


# The registry the running engine uses. Tests build their own.
REGISTRY = Registry()
action_handler = REGISTRY.action_handler
tick_step = REGISTRY.tick_step
