"""Shared test setup for the evolution engine."""

import mongomock
import pytest


@pytest.fixture
def db():
    """Give every test its own empty fake database."""
    return mongomock.MongoClient().blob_evolution
