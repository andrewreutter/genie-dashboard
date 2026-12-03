"""Shared pytest fixtures and lightweight Home Assistant mocks."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest


@pytest.fixture
def mock_hass() -> MagicMock:
    """Return a minimal mock Home Assistant instance for unit tests."""
    hass = MagicMock(name="hass")
    hass.data: dict[str, Any] = {}
    hass.states = MagicMock(name="states")
    return hass
