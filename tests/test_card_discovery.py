"""Unit tests for custom and HACS Lovelace card discovery."""

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest

from custom_components.genie_dashboard.card_discovery import (
    SOURCE_HASS_HACS,
    SOURCE_HASS_LOVELACE,
    SOURCE_STORAGE_HACS,
    SOURCE_STORAGE_LOVELACE,
    DiscoveredCard,
    async_discover_custom_cards,
    format_discovered_cards_for_prompt,
)


def _make_hass(
    tmp_path: Path,
    *,
    data: dict[str, Any] | None = None,
    use_executor: bool = False,
) -> SimpleNamespace:
    """Create a lightweight Home Assistant double backed by ``tmp_path``."""
    config = SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts)))
    hass = SimpleNamespace(data=data if data is not None else {}, config=config)
    if use_executor:

        async def _async_add_executor_job(func: Any, *args: Any) -> Any:
            return func(*args)

        hass.async_add_executor_job = _async_add_executor_job
    return hass


def _write_storage(tmp_path: Path, filename: str, content: Any) -> Path:
    """Write a JSON payload (or raw string) to ``tmp_path/.storage/<filename>``."""
    storage_dir = tmp_path / ".storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    target = storage_dir / filename
    if isinstance(content, str):
        target.write_text(content, encoding="utf-8")
    else:
        target.write_text(json.dumps(content), encoding="utf-8")
    return target


async def test_missing_storage_and_empty_hass_data_returns_empty(tmp_path: Path) -> None:
    """Returns [] gracefully when no storage files exist and hass.data is empty."""
    hass = _make_hass(tmp_path)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    assert cards == []


async def test_default_mock_hass_returns_empty(mock_hass: MagicMock) -> None:
    """Handles an unconfigured MagicMock hass without raising or producing fake cards."""
    cards = await async_discover_custom_cards(mock_hass)  # type: ignore[arg-type]
    assert cards == []


async def test_corrupt_storage_json_handled_gracefully(tmp_path: Path) -> None:
    """Corrupt JSON in .storage files does not crash discovery."""
    _write_storage(tmp_path, "lovelace_resources", "{not valid json!!!")
    _write_storage(tmp_path, "hacs.repositories", "[broken json")

    hass = _make_hass(tmp_path, use_executor=True)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    assert cards == []


async def test_discover_from_storage_lovelace_resources(tmp_path: Path) -> None:
    """Discovers known custom cards and generic fallback cards from lovelace_resources."""
    _write_storage(
        tmp_path,
        "lovelace_resources",
        {
            "version": 1,
            "minor_version": 1,
            "key": "lovelace_resources",
            "data": {
                "items": [
                    {
                        "id": "1",
                        "type": "module",
                        "url": "/hacsfiles/area-card/area-card.js?hacstag=111",
                    },
                    {
                        "id": "2",
                        "type": "module",
                        "url": "/hacsfiles/kiosk-satellite-card/kiosk-satellite-card.js",
                    },
                    {
                        "id": "3",
                        "type": "module",
                        "url": "/hacsfiles/lovelace-mushroom/mushroom.js",
                    },
                    {
                        "id": "4",
                        "type": "module",
                        "url": "/hacsfiles/mini-graph-card/mini-graph-card-bundle.js?v=0.12",
                    },
                    {
                        "id": "5",
                        "type": "module",
                        "url": "/hacsfiles/clock-weather-card/clock-weather-card.js",
                    },
                    {
                        "id": "6",
                        "type": "module",
                        "url": "/local/my-widget-card.js?v=2",
                    },
                    {
                        "id": "7",
                        "type": "module",
                        "url": "/local/custom-gauge-bundle.min.js?cache=9",
                    },
                    {
                        "id": "8",
                        "type": "css",
                        "url": "/local/theme-overrides.css",
                    },
                ]
            },
        },
    )

    hass = _make_hass(tmp_path, use_executor=True)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]

    by_type = {card.card_type: card for card in cards}

    assert "custom:area-card" in by_type
    assert by_type["custom:area-card"].priority == 100
    assert by_type["custom:area-card"].source == SOURCE_STORAGE_LOVELACE
    assert by_type["custom:area-card"].resource_url == "/hacsfiles/area-card/area-card.js?hacstag=111"

    assert "custom:kiosk-satellite-card" in by_type
    assert by_type["custom:kiosk-satellite-card"].priority == 100

    for mushroom_type in (
        "custom:mushroom-entity-card",
        "custom:mushroom-light-card",
        "custom:mushroom-climate-card",
        "custom:mushroom-media-player-card",
        "custom:mushroom-chips-card",
    ):
        assert mushroom_type in by_type
        assert by_type[mushroom_type].priority == 85

    assert "custom:mini-graph-card" in by_type
    assert by_type["custom:mini-graph-card"].priority == 80

    # clock-weather-card should not also match generic weather-card
    assert "custom:clock-weather-card" in by_type
    assert by_type["custom:clock-weather-card"].priority == 70
    assert "custom:weather-card" not in by_type

    # Generic fallback cards with .js/.min/-bundle/query stripped
    assert "custom:my-widget-card" in by_type
    assert by_type["custom:my-widget-card"].priority == 50
    assert by_type["custom:my-widget-card"].name == "My Widget Card"

    assert "custom:custom-gauge" in by_type
    assert by_type["custom:custom-gauge"].priority == 50

    # CSS resources must be ignored
    assert "custom:theme-overrides" not in by_type


async def test_discover_from_storage_hacs_repositories_dict_and_filtering(tmp_path: Path) -> None:
    """Includes installed plugin/lovelace repos and ignores uninstalled or integration repos."""
    _write_storage(
        tmp_path,
        "hacs.repositories",
        {
            "version": "6",
            "minor_version": 1,
            "key": "hacs.repositories",
            "data": {
                "101": {
                    "category": "plugin",
                    "full_name": "kalkih/mini-media-player",
                    "file_name": "mini-media-player-bundle.js",
                    "installed": True,
                    "description": "Minimalistic media card for Home Assistant Lovelace UI",
                },
                "102": {
                    "category": "lovelace",
                    "full_name": "owner/kiosk-satellite-card",
                    "file_name": "kiosk-satellite-card.js",
                    "installed": True,
                },
                "103": {
                    "category": "plugin",
                    "full_name": "someone/uninstalled-card",
                    "file_name": "uninstalled-card.js",
                    "installed": False,
                },
                "104": {
                    "category": "integration",
                    "full_name": "someone/bar-card",
                    "installed": True,
                },
                "105": {
                    "category": "plugin",
                    "full_name": "someone/solar-flow-card",
                    "name": "Solar Flow Card",
                    "file_name": "solar-flow-card.js",
                    "installed": True,
                    "description": "Displays live solar production flows.",
                },
            },
        },
    )

    hass = _make_hass(tmp_path)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    by_type = {card.card_type: card for card in cards}

    assert set(by_type) == {
        "custom:kiosk-satellite-card",
        "custom:mini-media-player",
        "custom:solar-flow-card",
    }
    assert by_type["custom:mini-media-player"].priority == 80
    assert by_type["custom:mini-media-player"].source == SOURCE_STORAGE_HACS
    assert (
        by_type["custom:mini-media-player"].resource_url
        == "/hacsfiles/mini-media-player/mini-media-player-bundle.js"
    )
    assert by_type["custom:solar-flow-card"].priority == 50
    assert by_type["custom:solar-flow-card"].description == "Displays live solar production flows."


async def test_discover_from_storage_hacs_repositories_list_format(tmp_path: Path) -> None:
    """Supports list-style hacs.repositories storage payloads."""
    _write_storage(
        tmp_path,
        "hacs.repositories",
        {
            "data": [
                {
                    "category": "plugin",
                    "full_name": "RomRider/apexcharts-card",
                    "installed": True,
                },
                {
                    "category": "plugin",
                    "full_name": "Clooos/Bubble-Card",
                    "installed": True,
                },
            ]
        },
    )

    hass = _make_hass(tmp_path)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    assert [c.card_type for c in cards] == ["custom:apexcharts-card", "custom:bubble-card"]
    assert all(c.priority == 75 for c in cards)


async def test_discover_from_hass_data_lovelace_object_and_dict(tmp_path: Path) -> None:
    """Discovers resources from hass.data['lovelace'] in both object and dict forms."""
    # Object form with .resources.async_items() callable
    resources_obj = SimpleNamespace(
        async_items=lambda: [
            {"url": "/hacsfiles/button-card/button-card.js", "type": "module"},
            {"url": "/hacsfiles/lovelace-auto-entities/auto-entities.js", "type": "module"},
        ]
    )
    hass_obj = _make_hass(tmp_path, data={"lovelace": SimpleNamespace(resources=resources_obj)})
    cards_obj = await async_discover_custom_cards(hass_obj)  # type: ignore[arg-type]
    assert [c.card_type for c in cards_obj] == ["custom:auto-entities", "custom:button-card"]
    assert all(c.source == SOURCE_HASS_LOVELACE for c in cards_obj)

    # Dict form with hass.data["lovelace"]["resources"] as a list
    hass_dict = _make_hass(
        tmp_path,
        data={
            "lovelace": {
                "resources": [
                    {"url": "/hacsfiles/vacuum-card/vacuum-card.js", "type": "module"},
                    {"url": "/hacsfiles/bar-card/bar-card.js", "type": "module"},
                ]
            }
        },
    )
    cards_dict = await async_discover_custom_cards(hass_dict)  # type: ignore[arg-type]
    assert [c.card_type for c in cards_dict] == ["custom:vacuum-card", "custom:bar-card"]
    assert cards_dict[0].priority == 65
    assert cards_dict[1].priority == 60


async def test_discover_from_hass_data_hacs_runtime(tmp_path: Path) -> None:
    """Discovers installed plugin/lovelace repos from hass.data['hacs']."""
    repo_area = SimpleNamespace(
        data=SimpleNamespace(
            category="plugin",
            full_name="custom/area-card",
            file_name="area-card.js",
            installed=True,
        )
    )
    repo_integration = SimpleNamespace(
        category="integration",
        full_name="custom/some-integration",
        installed=True,
    )
    repo_uninstalled = SimpleNamespace(
        category="plugin",
        full_name="custom/weather-card",
        installed=False,
    )

    hacs_runtime = SimpleNamespace(
        repositories=SimpleNamespace(
            list_all=[repo_area, repo_integration, repo_uninstalled]
        )
    )
    hass = _make_hass(tmp_path, data={"hacs": hacs_runtime})
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]

    assert len(cards) == 1
    assert cards[0].card_type == "custom:area-card"
    assert cards[0].source == SOURCE_HASS_HACS
    assert cards[0].priority == 100


async def test_deduplication_merges_metadata_and_orders_by_priority(tmp_path: Path) -> None:
    """Deduplicates across sources, merges missing metadata, and sorts by priority then name."""
    # .storage/lovelace_resources has generic card with resource_url but no description,
    # plus area-card and kiosk-satellite-card.
    _write_storage(
        tmp_path,
        "lovelace_resources",
        {
            "data": {
                "items": [
                    {"url": "/local/alpha-card.js", "type": "module"},
                    {"url": "/hacsfiles/kiosk-satellite-card/kiosk-satellite-card.js"},
                    {"url": "/hacsfiles/area-card/area-card.js"},
                ]
            }
        },
    )
    # .storage/hacs.repositories also has alpha-card with description (no url),
    # plus area-card duplicate and mini-graph-card.
    _write_storage(
        tmp_path,
        "hacs.repositories",
        {
            "data": {
                "1": {
                    "category": "plugin",
                    "full_name": "dev/alpha-card",
                    "installed": True,
                    "description": "Custom alpha overview widget.",
                },
                "2": {
                    "category": "plugin",
                    "full_name": "dev/area-card",
                    "installed": True,
                },
                "3": {
                    "category": "plugin",
                    "full_name": "kalkih/mini-graph-card",
                    "installed": True,
                },
            }
        },
    )

    hass = _make_hass(tmp_path)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]

    assert [c.card_type for c in cards] == [
        "custom:area-card",
        "custom:kiosk-satellite-card",
        "custom:mini-graph-card",
        "custom:alpha-card",
    ]
    assert [c.priority for c in cards] == [100, 100, 80, 50]

    # Verify alpha-card merged both resource_url (from lovelace_resources) and description (from hacs)
    alpha = cards[-1]
    assert alpha.resource_url == "/local/alpha-card.js"
    assert alpha.description == "Custom alpha overview widget."


def test_format_discovered_cards_for_prompt_empty() -> None:
    """Formats a sensible fallback message when no custom cards are discovered."""
    output = format_discovered_cards_for_prompt([])
    assert "None discovered" in output
    assert "Lovelace" in output


def test_format_discovered_cards_for_prompt_populated() -> None:
    """Formats discovered cards instructing the agent to prefer installed custom/HACS cards."""
    cards = [
        DiscoveredCard(
            card_type="custom:area-card",
            name="Area Card",
            source=SOURCE_STORAGE_LOVELACE,
            resource_url="/hacsfiles/area-card/area-card.js",
            description="Rich area overview card with lights, climate, and sensors.",
            priority=100,
        ),
        DiscoveredCard(
            card_type="custom:my-widget-card",
            name="My Widget Card",
            source=SOURCE_STORAGE_LOVELACE,
            resource_url="/local/my-widget-card.js",
            description=None,
            priority=50,
        ),
    ]

    output = format_discovered_cards_for_prompt(cards)
    assert "PREFER" in output
    assert "`custom:area-card` (Area Card)" in output
    assert "Rich area overview card with lights, climate, and sensors." in output
    assert "`custom:my-widget-card` (My Widget Card)" in output


async def test_known_cards_include_config_hints_in_prompt(tmp_path: Path) -> None:
    """Known custom cards like kiosk-satellite-card and area-card expose config schema hints."""
    _write_storage(
        tmp_path,
        "lovelace_resources",
        {
            "data": {
                "items": [
                    {"type": "module", "url": "/local/community/kiosk-satellite-card/kiosk-satellite-card.js"},
                    {"type": "module", "url": "/local/community/area-card/area-card.js"},
                    {"type": "module", "url": "/local/community/Bubble-Card/bubble-card.js"},
                ]
            }
        },
    )

    hass = _make_hass(tmp_path)
    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    by_type = {c.card_type: c for c in cards}

    assert by_type["custom:kiosk-satellite-card"].config_hint is not None
    assert '"device"' in by_type["custom:kiosk-satellite-card"].config_hint
    assert by_type["custom:area-card"].config_hint is not None
    assert '"area"' in by_type["custom:area-card"].config_hint
    assert by_type["custom:bubble-card"].config_hint is not None
    assert "collapsible" in by_type["custom:bubble-card"].config_hint

    prompt = format_discovered_cards_for_prompt(cards)
    assert "ASSIST SATELLITE DEVICES" in prompt
    assert '"device": "<device_id>"' in prompt
    assert '"area": "<area_id>"' in prompt
    assert "NOT a container card" in prompt


async def test_programmatic_frontend_catalog_and_dashboard_examples(tmp_path: Path) -> None:
    """Discovers arbitrary custom card schemas from frontend catalog and existing dashboards."""
    _write_storage(
        tmp_path,
        "lovelace.wonderwood",
        {
            "version": 1,
            "data": {
                "config": {
                    "views": [
                        {
                            "title": "Home",
                            "cards": [
                                {
                                    "type": "custom:frigate-events-card",
                                    "frigate_client_id": "frigate",
                                    "event_count": 5,
                                    "instance_id": "ignore-me",
                                },
                                {
                                    "type": "custom:temperate-card",
                                    "entities": [{"entity": "climate.office"}],
                                },
                            ],
                        }
                    ]
                }
            },
        },
    )

    hass = _make_hass(
        tmp_path,
        data={
            "genie_dashboard": {
                "frontend_card_catalog": [
                    {
                        "card_type": "custom:mass-player-card",
                        "name": "Music Assistant Player Card",
                        "description": "Music Assistant player",
                        "stub_config": {
                            "type": "custom:mass-player-card",
                            "entities": ["media_player.mandoot"],
                        },
                        "form_keys": ["entities", "expressive"],
                    }
                ]
            }
        },
    )

    cards = await async_discover_custom_cards(hass)  # type: ignore[arg-type]
    by_type = {c.card_type: c for c in cards}

    assert "custom:mass-player-card" in by_type
    assert "media_player.mandoot" in (by_type["custom:mass-player-card"].config_hint or "")
    assert "Keys: entities, expressive" in (by_type["custom:mass-player-card"].config_hint or "")

    assert "custom:frigate-events-card" in by_type
    frigate_hint = by_type["custom:frigate-events-card"].config_hint or ""
    assert "Working example from existing dashboard" in frigate_hint
    assert '"frigate_client_id": "frigate"' in frigate_hint
    assert "instance_id" not in frigate_hint

    assert "custom:temperate-card" in by_type
    assert '"climate.office"' in (by_type["custom:temperate-card"].config_hint or "")
