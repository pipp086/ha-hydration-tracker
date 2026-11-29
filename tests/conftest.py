"""Fixtures for Hydration Tracker tests."""

import pytest


@pytest.fixture(autouse=True)
def _fake_frontend(hass):
    """Pretend frontend/http are loaded (no hass_frontend package in the test env)."""
    hass.config.components.update({"frontend", "http"})
    yield
