"""Unit tests for Tier 1 Lovelace card validation and sandboxing."""

from __future__ import annotations

import copy
import json
from typing import Any
from unittest.mock import MagicMock

import pytest

from custom_components.genie_dashboard.const import (
    DEFAULT_LAYOUT,
    MAX_CARDS,
    MAX_NESTING_DEPTH,
)
from custom_components.genie_dashboard.validator import (
    BANNED_CARD_TYPES,
    CardValidationResult,
    DashboardValidationResult,
    sanitize_card,
    validate_card,
    validate_cards,
    validate_dashboard,
)


def _configure_states(mock_hass: MagicMock, known_entities: set[str]) -> MagicMock:
    """Configure mock_hass.states.get to return a state object for known entities."""
    mock_hass.states.get.side_effect = (
        lambda entity_id: MagicMock(entity_id=entity_id)
        if entity_id in known_entities
        else None
    )
    return mock_hass


def _all_strings(value: Any) -> list[str]:
    """Recursively collect every string value inside a JSON-like structure."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        out: list[str] = []
        for k, v in value.items():
            out.append(str(k))
            out.extend(_all_strings(v))
        return out
    if isinstance(value, list):
        out = []
        for item in value:
            out.extend(_all_strings(item))
        return out
    return []


class TestValidCards:
    """Tests for valid core and custom Lovelace cards."""

    @pytest.mark.parametrize(
        ("card", "known_entities"),
        [
            (
                {
                    "type": "entities",
                    "title": "Living Room Lights",
                    "entities": [
                        "light.living_room",
                        {"entity": "light.floor_lamp", "name": "Floor Lamp"},
                    ],
                },
                {"light.living_room", "light.floor_lamp"},
            ),
            (
                {
                    "type": "thermostat",
                    "entity": "climate.living_room",
                    "name": "Living Room Climate",
                },
                {"climate.living_room"},
            ),
            (
                {
                    "type": "light",
                    "entity": "light.bedroom",
                },
                {"light.bedroom"},
            ),
            (
                {
                    "type": "custom:area-card",
                    "area": "kitchen",
                    "navigation_path": "/lovelace/kitchen",
                },
                set(),
            ),
            (
                {
                    "type": "custom:kiosk-satellite-card",
                    "entity": "assist_satellite.kitchen",
                    "image": "data:image/png;base64,iVBORw0KGgo=",
                },
                {"assist_satellite.kitchen"},
            ),
            (
                {
                    "type": "custom:mushroom-light-card",
                    "entity": "light.desk",
                    "show_brightness_control": True,
                    "tap_action": {
                        "action": "navigate",
                        "navigation_path": "/genie-office",
                    },
                },
                {"light.desk"},
            ),
        ],
    )
    def test_valid_core_and_custom_cards(
        self,
        mock_hass: MagicMock,
        card: dict[str, Any],
        known_entities: set[str],
    ) -> None:
        _configure_states(mock_hass, known_entities)
        result = validate_card(mock_hass, card)

        assert isinstance(result, CardValidationResult)
        assert result.valid is True
        assert result.card == card
        assert result.errors == []
        assert result.warnings == []


class TestStructuralValidation:
    """Tests for structural, type, and JSON-serializability validation."""

    @pytest.mark.parametrize("bad_card", [None, "entities", 42, ["entities"], True])
    def test_rejects_non_dict_card(
        self, mock_hass: MagicMock, bad_card: Any
    ) -> None:
        result = validate_card(mock_hass, bad_card)
        assert result.valid is False
        assert result.card is None
        assert result.errors

    @pytest.mark.parametrize(
        "bad_card",
        [
            {"title": "Missing type"},
            {"type": ""},
            {"type": "   "},
            {"type": None},
            {"type": 123},
            {"type": ["entities"]},
        ],
    )
    def test_rejects_missing_empty_or_non_string_type(
        self, mock_hass: MagicMock, bad_card: dict[str, Any]
    ) -> None:
        result = validate_card(mock_hass, bad_card)
        assert result.valid is False
        assert result.card is None
        assert any("type" in err.lower() for err in result.errors)

    @pytest.mark.parametrize(
        "bad_card",
        [
            {"type": "entities", "entities": {"light.a"}},  # set
            {"type": "entities", "fn": lambda x: x},  # function
            {"type": "entities", "obj": object()},  # arbitrary object
            {"type": "entities", "val": float("nan")},  # NaN not valid JSON
            {"type": "entities", "val": float("inf")},  # Inf not valid JSON
        ],
    )
    def test_rejects_non_json_serializable_card(
        self, mock_hass: MagicMock, bad_card: dict[str, Any]
    ) -> None:
        result = validate_card(mock_hass, bad_card)
        assert result.valid is False
        assert result.card is None
        assert any("json" in err.lower() for err in result.errors)


class TestBannedCardTypes:
    """Tests for banned script/HTML card types at top-level and nested levels."""

    @pytest.mark.parametrize("banned_type", sorted(BANNED_CARD_TYPES))
    def test_rejects_all_banned_top_level_types(
        self, mock_hass: MagicMock, banned_type: str
    ) -> None:
        _configure_states(mock_hass, set())
        result = validate_card(mock_hass, {"type": banned_type})
        assert result.valid is False
        assert result.card is None
        assert any("banned" in err.lower() for err in result.errors)

    def test_banned_card_type_case_insensitive(self, mock_hass: MagicMock) -> None:
        _configure_states(mock_hass, set())
        result = validate_card(mock_hass, {"type": "CUSTOM:HTML-TEMPLATE-CARD"})
        assert result.valid is False
        assert any("banned" in err.lower() for err in result.errors)

    def test_rejects_banned_card_nested_in_vertical_stack(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, {"light.kitchen"})
        card = {
            "type": "vertical-stack",
            "cards": [
                {"type": "light", "entity": "light.kitchen"},
                {
                    "type": "horizontal-stack",
                    "cards": [
                        {"type": "custom:config-template-card", "entities": []},
                    ],
                },
            ],
        }
        result = validate_card(mock_hass, card)
        assert result.valid is False
        assert any("custom:config-template-card" in err for err in result.errors)

    def test_rejects_banned_card_nested_in_conditional_and_elements(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, set())
        conditional_card = {
            "type": "conditional",
            "conditions": [],
            "card": {"type": "custom:js-card"},
        }
        assert validate_card(mock_hass, conditional_card).valid is False

        picture_elements = {
            "type": "picture-elements",
            "image": "/local/floorplan.png",
            "elements": [{"type": "html", "content": "<b>hi</b>"}],
        }
        assert validate_card(mock_hass, picture_elements).valid is False


class TestSanitization:
    """Tests for recursive key, URL scheme, and script payload sanitization."""

    def test_does_not_mutate_input_card(self) -> None:
        original = {
            "type": "entities",
            "onclick": "alert(1)",
            "nested": {
                "innerHTML": "<b>bad</b>",
                "url_path": "javascript:alert(1)",
            },
        }
        snapshot = copy.deepcopy(original)
        sanitized = sanitize_card(original)

        assert original == snapshot
        assert "onclick" not in sanitized
        assert "innerHTML" not in sanitized["nested"]
        assert "url_path" not in sanitized["nested"]

    def test_strips_unsafe_keys_recursively_and_keeps_benign_on_keys(self) -> None:
        warnings: list[str] = []
        card = {
            "type": "entities",
            "__proto__": {"polluted": True},
            "constructor": "bad",
            "prototype": "bad",
            "onclick": "alert(1)",
            "ONERROR": "alert(2)",
            "OnLoad": "alert(3)",
            "onmouseover": "alert(4)",
            "onfocus": "alert(5)",
            "innerHTML": "<div>bad</div>",
            "outerHTML": "<div>bad</div>",
            "srcdoc": "<p>bad</p>",
            "dangerouslySetInnerHTML": {"__html": "bad"},
            "eval": "1+1",
            # Benign English keys starting with "on" must survive
            "online": True,
            "only": "fans",
            "once": False,
            "onset": "2026-01-01",
            "nested": {
                "__proto__": {},
                "onclick": "x()",
                "innerHTML": "x",
                "safe_key": "ok",
            },
        }
        sanitized = sanitize_card(card, warnings=warnings)

        for forbidden in (
            "__proto__",
            "constructor",
            "prototype",
            "onclick",
            "ONERROR",
            "OnLoad",
            "onmouseover",
            "onfocus",
            "innerHTML",
            "outerHTML",
            "srcdoc",
            "dangerouslySetInnerHTML",
            "eval",
        ):
            assert forbidden not in sanitized

        assert sanitized["online"] is True
        assert sanitized["only"] == "fans"
        assert sanitized["once"] is False
        assert sanitized["onset"] == "2026-01-01"
        assert sanitized["nested"] == {"safe_key": "ok"}
        assert len(warnings) >= 15

    def test_strips_unsafe_url_schemes_including_obfuscated_and_nested(self) -> None:
        warnings: list[str] = []
        card = {
            "type": "button",
            "url_path": "javascript:alert(1)",
            "navigation_path": "  \t\x00JaVaScRiPt:void(0)",
            "href": "VbScRiPt:msgbox(1)",
            "src": "   data:text/html,<script>alert(1)</script>",
            "image": "data:text/html;base64,PHNjcmlwdD4=",
            "safe_url": "https://example.com/dashboard",
            "safe_image": "data:image/png;base64,iVBORw0KGgo=",
            "tap_action": {
                "action": "url",
                "url_path": "  javascript:steal()",
            },
            "hold_action": {
                "action": "url",
                "url": "\x01vbscript:run()",
            },
            "double_tap_action": {
                "action": "url",
                "url": "DATA:TEXT/HTML,<h1>hi</h1>",
            },
            "links": [
                "https://home-assistant.io",
                "javascript:alert(1)",
                "  data:text/html,evil",
                {"url": "vbscript:bad", "label": "Keep Label"},
            ],
        }
        sanitized = sanitize_card(card, warnings=warnings)

        for dropped in ("url_path", "navigation_path", "href", "src", "image"):
            assert dropped not in sanitized

        assert sanitized["safe_url"] == "https://example.com/dashboard"
        assert sanitized["safe_image"] == "data:image/png;base64,iVBORw0KGgo="
        assert sanitized["tap_action"] == {"action": "url"}
        assert sanitized["hold_action"] == {"action": "url"}
        assert sanitized["double_tap_action"] == {"action": "url"}
        assert sanitized["links"] == [
            "https://home-assistant.io",
            {"label": "Keep Label"},
        ]
        assert warnings

        # Guarantee invariant across all strings
        joined = json.dumps(sanitized).lower()
        for token in ("<script", "javascript:", "vbscript:", "data:text/html"):
            assert token not in joined

    def test_strips_script_tags_and_eval_and_new_function(self) -> None:
        warnings: list[str] = []
        card = {
            "type": "markdown",
            "title": "Hello <script>alert(1)</script> World",
            "pure_script": "<SCRIPT type='text/javascript'>evil()</SCRIPT>",
            "raw_script": "prefix <script src='x.js'>",
            "nested_evasion": "a <scr<script>ipt>alert(1)</script> b",
            "eval_payload": "result: eval('alert(1)')",
            "func_payload": "new Function('return 1')()",
            "embedded_scheme": "Click javascript:alert(1) or vbscript:x or data:text/html,y",
        }
        sanitized = sanitize_card(card, warnings=warnings)

        assert "pure_script" not in sanitized
        assert "Hello" in sanitized["title"]
        assert "World" in sanitized["title"]
        assert warnings

        for text in _all_strings(sanitized):
            lowered = text.lower()
            assert "<script" not in lowered
            assert "javascript:" not in lowered
            assert "vbscript:" not in lowered
            assert "data:text/html" not in lowered
            assert "eval(" not in lowered
            assert "new function(" not in lowered


class TestEntityValidation:
    """Tests for entity ID validation against hass.states."""

    def test_known_entities_produce_no_warnings(self, mock_hass: MagicMock) -> None:
        _configure_states(
            mock_hass, {"light.living_room", "sensor.temp", "climate.home"}
        )
        card = {
            "type": "vertical-stack",
            "cards": [
                {
                    "type": "entities",
                    "entities": [
                        "light.living_room",
                        {"entity": "sensor.temp", "name": "Temp"},
                        {"type": "divider"},
                    ],
                },
                {"type": "thermostat", "entity": "climate.home"},
            ],
        }
        result = validate_card(mock_hass, card)
        assert result.valid is True
        assert result.warnings == []

    def test_missing_entities_produce_warnings_without_rejecting(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, {"light.kitchen"})
        card = {
            "type": "vertical-stack",
            "cards": [
                {
                    "type": "entities",
                    "entities": [
                        "light.kitchen",
                        "light.hallucinated",
                        {"entity": "sensor.missing_temp"},
                    ],
                },
                {
                    "type": "conditional",
                    "conditions": [],
                    "card": {"type": "light", "entity": "light.ghost"},
                },
                {
                    "type": "picture-elements",
                    "image": "/local/plan.png",
                    "elements": [
                        {"type": "state-icon", "entity": "switch.phantom"},
                    ],
                },
            ],
        }
        result = validate_card(mock_hass, card)
        assert result.valid is True
        assert result.card is not None
        assert (
            "Entity 'light.hallucinated' not found in Home Assistant states"
            in result.warnings
        )
        assert (
            "Entity 'sensor.missing_temp' not found in Home Assistant states"
            in result.warnings
        )
        assert (
            "Entity 'light.ghost' not found in Home Assistant states"
            in result.warnings
        )
        assert (
            "Entity 'switch.phantom' not found in Home Assistant states"
            in result.warnings
        )
        assert not any("light.kitchen" in w for w in result.warnings)


class TestNestingDepthAndBatch:
    """Tests for MAX_NESTING_DEPTH and validate_cards."""

    def test_rejects_card_exceeding_max_nesting_depth(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, set())
        # Build a dict nested MAX_NESTING_DEPTH + 1 levels deep
        nested: dict[str, Any] = {"leaf": "ok"}
        for _ in range(MAX_NESTING_DEPTH):
            nested = {"child": nested}
        card: dict[str, Any] = {"type": "entities", "deep": nested}

        result = validate_card(mock_hass, card)
        assert result.valid is False
        assert any("nesting depth" in err.lower() for err in result.errors)

    def test_accepts_card_at_exact_max_nesting_depth(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, set())
        # Depth 1 (card) -> 2 -> ... -> MAX_NESTING_DEPTH
        node: dict[str, Any] = {"leaf": "ok"}
        for _ in range(MAX_NESTING_DEPTH - 2):
            node = {"child": node}
        card: dict[str, Any] = {"type": "entities", "nested": node}

        result = validate_card(mock_hass, card)
        assert result.valid is True

    def test_validate_cards_returns_per_card_results(
        self, mock_hass: MagicMock
    ) -> None:
        _configure_states(mock_hass, {"light.a"})
        results = validate_cards(
            mock_hass,
            [
                {"type": "light", "entity": "light.a"},
                {"type": ""},
                {"type": "custom:html-card"},
            ],
        )
        assert len(results) == 3
        assert results[0].valid is True
        assert results[1].valid is False
        assert results[2].valid is False


class TestValidateDashboard:
    """Tests for atomic full-dashboard validation."""

    def test_rejects_non_list_cards(self, mock_hass: MagicMock) -> None:
        result = validate_dashboard(mock_hass, {"type": "entities"})
        assert isinstance(result, DashboardValidationResult)
        assert result.valid is False
        assert result.cards == []
        assert any("list" in err.lower() for err in result.errors)

    def test_rejects_more_than_max_cards(self, mock_hass: MagicMock) -> None:
        _configure_states(mock_hass, set())
        too_many = [{"type": "markdown", "content": f"Card {i}"} for i in range(MAX_CARDS + 1)]
        result = validate_dashboard(mock_hass, too_many)
        assert result.valid is False
        assert result.cards == []
        assert any(str(MAX_CARDS) in err for err in result.errors)

    def test_accepts_exact_max_cards(self, mock_hass: MagicMock) -> None:
        _configure_states(mock_hass, set())
        cards = [{"type": "markdown", "content": f"Card {i}"} for i in range(MAX_CARDS)]
        result = validate_dashboard(mock_hass, cards)
        assert result.valid is True
        assert len(result.cards) == MAX_CARDS
        assert result.layout == DEFAULT_LAYOUT

    def test_atomic_failure_when_one_card_invalid(self, mock_hass: MagicMock) -> None:
        _configure_states(mock_hass, {"light.a"})
        cards = [
            {"type": "light", "entity": "light.a"},
            {"type": "custom:html-template-card", "content": "<b>bad</b>"},
            {"type": "markdown", "content": "Valid card"},
        ]
        result = validate_dashboard(mock_hass, cards)
        assert result.valid is False
        assert result.cards == []
        assert len(result.errors) == 1
        assert "Card 1" in result.errors[0]

    def test_layout_validation_valid_and_invalid(self, mock_hass: MagicMock) -> None:
        _configure_states(mock_hass, {"light.a"})
        cards = [{"type": "light", "entity": "light.a"}]

        # Default layout when None
        res_default = validate_dashboard(mock_hass, cards, None)
        assert res_default.valid is True
        assert res_default.layout == {"type": "masonry"}

        # Valid grid layout with columns and max_columns
        res_grid = validate_dashboard(
            mock_hass,
            cards,
            {"type": "grid", "columns": 2, "max_columns": 4},
        )
        assert res_grid.valid is True
        assert res_grid.layout == {"type": "grid", "columns": 2, "max_columns": 4}

        # Valid masonry layout
        res_masonry = validate_dashboard(mock_hass, cards, {"type": "masonry"})
        assert res_masonry.valid is True
        assert res_masonry.layout == {"type": "masonry"}

        # Invalid layout type
        res_bad_type = validate_dashboard(mock_hass, cards, {"type": "freeform"})
        assert res_bad_type.valid is False
        assert res_bad_type.cards == []
        assert any("layout" in err.lower() for err in res_bad_type.errors)

        # Invalid non-dict layout
        res_non_dict = validate_dashboard(mock_hass, cards, "grid")  # type: ignore[arg-type]
        assert res_non_dict.valid is False
        assert res_non_dict.cards == []

        # Invalid columns (zero, negative, bool, string)
        for bad_cols in (0, -1, True, "2"):
            res_bad_cols = validate_dashboard(
                mock_hass,
                cards,
                {"type": "grid", "columns": bad_cols},
            )
            assert res_bad_cols.valid is False
            assert res_bad_cols.cards == []

        # Invalid max_columns
        res_bad_max = validate_dashboard(
            mock_hass,
            cards,
            {"type": "grid", "max_columns": 0},
        )
        assert res_bad_max.valid is False
        assert res_bad_max.cards == []
