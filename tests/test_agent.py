"""Unit tests for custom_components.genie_dashboard.agent."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.genie_dashboard.agent import (
    AgentExecutionError,
    EntryNotFoundError,
    GenieAgentError,
    GenieAgentOrchestrator,
    PromptResult,
    ValidationFailedError,
    extract_json_payload,
)
from custom_components.genie_dashboard.const import (
    CONF_DEFAULT_AGENT_ID,
    CONF_ICON,
    CONF_TITLE,
    CONF_URL_PATH,
    DATA_ENTRIES,
    DEFAULT_ICON,
    DOMAIN,
    ERR_AGENT_ERROR,
    ERR_NOT_FOUND,
    ERR_VALIDATION_FAILED,
    EVENT_CARD_ADDED,
    EVENT_CARD_UPDATED,
    EVENT_CARDS_REPLACED,
    EVENT_DONE,
    EVENT_ERROR,
    EVENT_MESSAGE,
    EVENT_STATUS,
    GenieEntryRuntime,
)
from custom_components.genie_dashboard.storage import DashboardStore


def _make_state(
    entity_id: str,
    state: str = "on",
    *,
    friendly_name: str | None = None,
    area_id: str | None = None,
) -> SimpleNamespace:
    attrs: dict[str, Any] = {"friendly_name": friendly_name or entity_id}
    if area_id is not None:
        attrs["area_id"] = area_id
    return SimpleNamespace(entity_id=entity_id, state=state, attributes=attrs)


def _make_conversation_response(speech: str) -> dict[str, Any]:
    return {"response": {"speech": {"plain": {"speech": speech}}}}


def _setup_hass_with_entry(
    *,
    entry_id: str = "entry-1",
    title: str = "Living Room",
    default_agent_id: str | None = None,
    states: list[SimpleNamespace] | None = None,
    areas: list[SimpleNamespace] | None = None,
    entity_registry: dict[str, SimpleNamespace] | None = None,
    device_registry: dict[str, SimpleNamespace] | None = None,
    lovelace_resources: list[dict[str, str]] | None = None,
    agent_response: Any = None,
) -> tuple[MagicMock, GenieEntryRuntime, DashboardStore]:
    """Create a lightweight mock Home Assistant runtime with a loaded dashboard entry."""
    hass = MagicMock(name="hass")
    hass.config = SimpleNamespace(language="en", path=None)
    hass.data = {}

    all_states = states if states is not None else [
        _make_state("light.living_room", "on", friendly_name="Living Room Light"),
        _make_state("climate.living_room", "heat", friendly_name="Living Room Thermostat"),
        _make_state("sensor.living_room_temp", "72", friendly_name="Living Room Temp"),
        _make_state(
            "assist_satellite.living_room_kiosk",
            "idle",
            friendly_name="Living Room Kiosk",
        ),
        _make_state("light.kitchen", "off", friendly_name="Kitchen Light", area_id="kitchen"),
    ]
    state_map = {s.entity_id: s for s in all_states}
    hass.states = MagicMock(name="states")
    hass.states.async_all = MagicMock(return_value=list(all_states))
    hass.states.get = MagicMock(side_effect=lambda eid: state_map.get(eid))

    if areas is not None:
        area_reg = SimpleNamespace(async_list_areas=lambda: list(areas))
        hass.data["area_registry"] = area_reg
    else:
        default_areas = [
            SimpleNamespace(id="living_room", name="Living Room"),
            SimpleNamespace(id="kitchen", name="Kitchen"),
        ]
        hass.data["area_registry"] = SimpleNamespace(
            async_list_areas=lambda: list(default_areas)
        )

    if entity_registry is not None:
        hass.data["entity_registry"] = SimpleNamespace(
            async_get=lambda eid: entity_registry.get(eid)
        )
    else:
        default_er = {
            "light.living_room": SimpleNamespace(area_id="living_room", device_id=None),
            "climate.living_room": SimpleNamespace(area_id=None, device_id="dev-thermostat"),
            "assist_satellite.living_room_kiosk": SimpleNamespace(
                area_id="living_room", device_id=None
            ),
            "sensor.living_room_temp": SimpleNamespace(area_id="living_room", device_id=None),
        }
        hass.data["entity_registry"] = SimpleNamespace(
            async_get=lambda eid: default_er.get(eid)
        )

    if device_registry is not None:
        hass.data["device_registry"] = SimpleNamespace(
            async_get=lambda did: device_registry.get(did)
        )
    else:
        default_dr = {
            "dev-thermostat": SimpleNamespace(area_id="living_room"),
        }
        hass.data["device_registry"] = SimpleNamespace(
            async_get=lambda did: default_dr.get(did)
        )

    if lovelace_resources is not None:
        hass.data["lovelace"] = {
            "resources": SimpleNamespace(async_items=lambda: list(lovelace_resources))
        }

    hass.services = MagicMock(name="services")
    if isinstance(agent_response, Exception):
        hass.services.async_call = AsyncMock(side_effect=agent_response)
    else:
        hass.services.async_call = AsyncMock(return_value=agent_response)

    entry = SimpleNamespace(
        entry_id=entry_id,
        title=title,
        data={
            CONF_TITLE: title,
            CONF_ICON: DEFAULT_ICON,
            CONF_URL_PATH: f"genie-{entry_id}",
            CONF_DEFAULT_AGENT_ID: default_agent_id,
        },
        options={},
    )
    store = DashboardStore(hass, entry_id)
    runtime = GenieEntryRuntime(entry=entry, store=store)
    hass.data[DOMAIN] = {DATA_ENTRIES: {entry_id: runtime}}

    return hass, runtime, store


# ---------------------------------------------------------------------------
# extract_json_payload tests
# ---------------------------------------------------------------------------


class TestExtractJsonPayload:
    """Tests for robust JSON extraction from conversation agent output."""

    def test_plain_json_object(self) -> None:
        raw = '{"assistant_message": "Added card", "operations": []}'
        assert extract_json_payload(raw) == {
            "assistant_message": "Added card",
            "operations": [],
        }

    def test_markdown_fenced_json(self) -> None:
        raw = (
            "Here is your update:\n"
            "```json\n"
            '{"assistant_message": "Done", "operations": [{"op": "add", "card": {"type": "tile"}}]}\n'
            "```\n"
        )
        result = extract_json_payload(raw)
        assert result["assistant_message"] == "Done"
        assert result["operations"][0]["op"] == "add"

    def test_plain_markdown_fence_without_language_tag(self) -> None:
        raw = '```\n{"assistant_message": "Ok", "operations": []}\n```'
        assert extract_json_payload(raw) == {"assistant_message": "Ok", "operations": []}

    def test_prose_wrapped_json_with_nested_braces(self) -> None:
        raw = (
            "Sure! Note {not valid json} here. Below is the structured response:\n"
            '{"assistant_message": "Added", "operations": [{"op": "add", '
            '"card": {"type": "entities", "tap_action": {"action": "more-info"}}}]} '
            "Hope this helps!"
        )
        result = extract_json_payload(raw)
        assert result["assistant_message"] == "Added"
        assert result["operations"][0]["card"]["tap_action"]["action"] == "more-info"

    @pytest.mark.parametrize("bad_input", ["", "   ", "Just plain text with no json", "[1, 2, 3]", "{broken"])
    def test_invalid_or_empty_raises_agent_execution_error(self, bad_input: str) -> None:
        with pytest.raises(AgentExecutionError) as exc_info:
            extract_json_payload(bad_input)
        assert exc_info.value.code == ERR_AGENT_ERROR


# ---------------------------------------------------------------------------
# Context gathering & custom/HACS card prompt injection
# ---------------------------------------------------------------------------


class TestContextGathering:
    """Tests for Home Assistant context gathering and custom card preference injection."""

    async def test_gather_context_groups_areas_domains_and_custom_cards(self) -> None:
        hass, _runtime, store = _setup_hass_with_entry(
            lovelace_resources=[
                {"url": "/hacsfiles/area-card/area-card.js", "type": "module"},
                {
                    "url": "/hacsfiles/kiosk-satellite-card/kiosk-satellite-card.js",
                    "type": "module",
                },
            ]
        )
        await store.async_push_revision(
            cards=[{"type": "tile", "entity": "light.living_room"}],
            prompt="Initial",
            assistant_message="Added tile.",
        )

        orchestrator = GenieAgentOrchestrator(hass)
        context = await orchestrator.async_gather_context("entry-1")

        assert len(context["areas"]) == 2
        assert {a["id"] for a in context["areas"]} == {"living_room", "kitchen"}

        # Device-registry fallback resolved climate.living_room -> Living Room
        living_room_ids = {e["entity_id"] for e in context["entities_by_area"]["Living Room"]}
        assert living_room_ids == {
            "light.living_room",
            "climate.living_room",
            "sensor.living_room_temp",
            "assist_satellite.living_room_kiosk",
        }
        # State attribute fallback resolved light.kitchen -> Kitchen
        kitchen_ids = {e["entity_id"] for e in context["entities_by_area"]["Kitchen"]}
        assert kitchen_ids == {"light.kitchen"}

        assert "assist_satellite" in context["entities_by_domain"]
        assert "light" in context["entities_by_domain"]
        assert "climate" in context["entities_by_domain"]
        assert "sensor" in context["entities_by_domain"]

        assert context["current_cards"] == [{"type": "tile", "entity": "light.living_room"}]

        discovered_types = {c.card_type for c in context["discovered_cards"]}
        assert "custom:area-card" in discovered_types
        assert "custom:kiosk-satellite-card" in discovered_types
        assert "custom:area-card" in context["discovered_cards_prompt"]
        assert "custom:kiosk-satellite-card" in context["discovered_cards_prompt"]

    async def test_custom_cards_and_preference_injected_into_agent_prompt(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Added area card.",
                "operations": [
                    {
                        "op": "add",
                        "card": {"type": "custom:area-card", "area": "living_room"},
                    }
                ],
            }
        )
        hass, _runtime, _store = _setup_hass_with_entry(
            lovelace_resources=[
                {"url": "/hacsfiles/area-card/area-card.js", "type": "module"},
                {
                    "url": "/hacsfiles/kiosk-satellite-card/kiosk-satellite-card.js",
                    "type": "module",
                },
            ],
            agent_response=_make_conversation_response(agent_json),
        )

        orchestrator = GenieAgentOrchestrator(hass)
        await orchestrator.async_run_prompt("entry-1", "Show the living room")

        call_args = hass.services.async_call.call_args
        sent_prompt: str = call_args.args[2]["text"]
        assert "custom:area-card" in sent_prompt
        assert "custom:kiosk-satellite-card" in sent_prompt
        assert "PREFER" in sent_prompt.upper()
        assert "assist_satellite.living_room_kiosk" in sent_prompt
        assert "Living Room" in sent_prompt


# ---------------------------------------------------------------------------
# async_run_prompt tests
# ---------------------------------------------------------------------------


class TestAsyncRunPrompt:
    """Tests for prompt execution, operations, streaming, validation, and errors."""

    async def test_add_operation_persists_and_emits_card_added(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Added a thermostat card.",
                "status_steps": ["Selecting thermostat card..."],
                "operations": [
                    {
                        "op": "add",
                        "card": {"type": "thermostat", "entity": "climate.living_room"},
                    }
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Add living room thermostat",
            emit_event=events.append,
        )

        assert isinstance(result, PromptResult)
        assert result.mutated is True
        assert result.assistant_message == "Added a thermostat card."
        assert result.cards == [{"type": "thermostat", "entity": "climate.living_room"}]
        assert result.revision is not None
        assert store.get_snapshot().revision_count == 1
        assert store.get_snapshot().current_index == 0

        event_types = [e["type"] for e in events]
        assert EVENT_STATUS in event_types
        assert any(
            e["type"] == EVENT_STATUS and e["message"] == "Selecting thermostat card..."
            for e in events
        )
        assert EVENT_MESSAGE in event_types
        assert EVENT_CARD_ADDED in event_types
        assert event_types[-1] == EVENT_DONE

        added_event = next(e for e in events if e["type"] == EVENT_CARD_ADDED)
        assert added_event["index"] == 0
        assert added_event["card"] == {"type": "thermostat", "entity": "climate.living_room"}

        done_event = events[-1]
        assert done_event["assistant_message"] == "Added a thermostat card."
        assert done_event["state"]["busy"] is False
        assert done_event["state"]["revision_count"] == 1

    async def test_update_operation_persists_and_emits_card_updated(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Renamed the light card.",
                "operations": [
                    {
                        "action": "update",
                        "index": 0,
                        "card": {
                            "type": "light",
                            "entity": "light.living_room",
                            "name": "Main Light",
                        },
                    }
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        await store.async_push_revision(
            cards=[{"type": "light", "entity": "light.living_room"}],
            prompt="Initial",
            assistant_message="Initial",
        )

        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)
        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Rename light card to Main Light",
            emit_event=events.append,
        )

        assert result.mutated is True
        assert result.cards[0]["name"] == "Main Light"
        assert store.get_snapshot().revision_count == 2

        updated_event = next(e for e in events if e["type"] == EVENT_CARD_UPDATED)
        assert updated_event["index"] == 0
        assert updated_event["card"]["name"] == "Main Light"
        assert events[-1]["type"] == EVENT_DONE

    async def test_remove_operation_emits_cards_replaced(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Removed the first card.",
                "operations": [{"op": "remove", "index": 0}],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        await store.async_push_revision(
            cards=[
                {"type": "light", "entity": "light.living_room"},
                {"type": "thermostat", "entity": "climate.living_room"},
            ],
            prompt="Initial",
            assistant_message="Initial",
        )

        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)
        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Remove the light card",
            emit_event=events.append,
        )

        assert result.mutated is True
        assert result.cards == [{"type": "thermostat", "entity": "climate.living_room"}]

        replaced = next(e for e in events if e["type"] == EVENT_CARDS_REPLACED)
        assert replaced["cards"] == [{"type": "thermostat", "entity": "climate.living_room"}]
        assert replaced["revision_index"] == 1
        assert replaced["revision_count"] == 2
        assert replaced["can_undo"] is True
        assert replaced["can_redo"] is False
        assert events[-1]["type"] == EVENT_DONE

    async def test_replace_and_set_layout_operations_emit_cards_replaced(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Rebuilt dashboard in a 3-column grid.",
                "operations": [
                    {
                        "type": "replace",
                        "cards": [
                            {"type": "entities", "entities": ["light.living_room"]},
                        ],
                    },
                    {
                        "op": "set_layout",
                        "layout": {"type": "grid", "columns": 3},
                    },
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Switch to a 3-column grid with living room lights",
            emit_event=events.append,
        )

        assert result.mutated is True
        assert result.layout == {"type": "grid", "columns": 3}
        assert store.get_snapshot().layout == {"type": "grid", "columns": 3}
        replaced = next(e for e in events if e["type"] == EVENT_CARDS_REPLACED)
        assert replaced["layout"] == {"type": "grid", "columns": 3}

    async def test_top_level_cards_fallback_without_operations(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Replaced cards directly.",
                "cards": [{"type": "tile", "entity": "light.living_room"}],
            }
        )
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1", "Show living room light", emit_event=events.append
        )
        assert result.mutated is True
        assert result.cards == [{"type": "tile", "entity": "light.living_room"}]
        assert any(e["type"] == EVENT_CARDS_REPLACED for e in events)

    async def test_message_only_qa_does_not_push_revision(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "The living room temperature is 72 degrees.",
                "operations": [],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1",
            "What is the living room temperature?",
            emit_event=events.append,
        )

        assert result.mutated is False
        assert result.revision is None
        assert result.assistant_message == "The living room temperature is 72 degrees."
        assert store.get_snapshot().revision_count == 0
        assert store.get_snapshot().current_index == -1

        event_types = [e["type"] for e in events]
        assert EVENT_MESSAGE in event_types
        assert EVENT_DONE in event_types
        assert EVENT_CARD_ADDED not in event_types
        assert EVENT_CARDS_REPLACED not in event_types

    async def test_validation_failure_banned_card_leaves_store_untouched(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Added HTML card.",
                "operations": [
                    {
                        "op": "add",
                        "card": {"type": "custom:html-card", "content": "<b>hi</b>"},
                    }
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(ValidationFailedError) as exc_info:
            await orchestrator.async_run_prompt(
                "entry-1",
                "Add raw HTML",
                emit_event=events.append,
            )

        assert exc_info.value.code == ERR_VALIDATION_FAILED
        assert exc_info.value.errors
        assert store.get_snapshot().revision_count == 0
        assert store.get_snapshot().cards == []

        error_events = [e for e in events if e["type"] == EVENT_ERROR]
        assert len(error_events) == 1
        assert error_events[0]["code"] == ERR_VALIDATION_FAILED
        assert not any(e["type"] == EVENT_DONE for e in events)

    async def test_validation_failure_invalid_update_index(self) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Updated card 5.",
                "operations": [
                    {"op": "update", "index": 5, "card": {"type": "tile"}}
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(ValidationFailedError) as exc_info:
            await orchestrator.async_run_prompt(
                "entry-1", "Update card 5", emit_event=events.append
            )

        assert exc_info.value.code == ERR_VALIDATION_FAILED
        assert store.get_snapshot().revision_count == 0
        assert any(
            e["type"] == EVENT_ERROR and e["code"] == ERR_VALIDATION_FAILED
            for e in events
        )

    async def test_sanitization_strips_unsafe_keys_and_urls_before_saving_and_emitting(
        self,
    ) -> None:
        agent_json = json.dumps(
            {
                "assistant_message": "Added interactive card.",
                "operations": [
                    {
                        "op": "add",
                        "card": {
                            "type": "tile",
                            "entity": "light.living_room",
                            "onclick": "alert(1)",
                            "__proto__": {"polluted": True},
                            "tap_action": {
                                "action": "url",
                                "url_path": "javascript:alert(1)",
                            },
                        },
                    }
                ],
            }
        )
        hass, _runtime, store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Add living room light tile",
            emit_event=events.append,
        )

        assert result.mutated is True
        saved_card = store.get_snapshot().cards[0]
        assert "onclick" not in saved_card
        assert "__proto__" not in saved_card
        assert "url_path" not in saved_card["tap_action"]

        added_event = next(e for e in events if e["type"] == EVENT_CARD_ADDED)
        assert "onclick" not in added_event["card"]
        assert "__proto__" not in added_event["card"]
        assert "url_path" not in added_event["card"]["tap_action"]
        assert result.warnings

    async def test_agent_service_exception_emits_error_and_raises(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=RuntimeError("LLM backend unavailable")
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(AgentExecutionError) as exc_info:
            await orchestrator.async_run_prompt(
                "entry-1", "Add lights", emit_event=events.append
            )

        assert exc_info.value.code == ERR_AGENT_ERROR
        assert any(
            e["type"] == EVENT_ERROR and e["code"] == ERR_AGENT_ERROR for e in events
        )

    async def test_agent_invalid_json_emits_error_and_raises(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=_make_conversation_response("Sorry, I cannot do that.")
        )
        events: list[dict[str, Any]] = []
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(AgentExecutionError) as exc_info:
            await orchestrator.async_run_prompt(
                "entry-1", "Add lights", emit_event=events.append
            )

        assert exc_info.value.code == ERR_AGENT_ERROR
        assert any(
            e["type"] == EVENT_ERROR and e["code"] == ERR_AGENT_ERROR for e in events
        )

    async def test_unknown_entry_id_raises_entry_not_found(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry()
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(EntryNotFoundError) as exc_info:
            await orchestrator.async_run_prompt("does-not-exist", "Hello")
        assert exc_info.value.code == ERR_NOT_FOUND
        assert isinstance(exc_info.value, GenieAgentError)

    async def test_default_agent_id_fallback_and_explicit_override(self) -> None:
        agent_json = json.dumps({"assistant_message": "Done.", "operations": []})
        hass, _runtime, _store = _setup_hass_with_entry(
            default_agent_id="conversation.openai_default",
            agent_response=_make_conversation_response(agent_json),
        )
        orchestrator = GenieAgentOrchestrator(hass)

        # Fallback to default_agent_id when agent_id is None.
        await orchestrator.async_run_prompt("entry-1", "Status?", emit_event=lambda _: None)
        first_data = hass.services.async_call.call_args.args[2]
        assert first_data["agent_id"] == "conversation.openai_default"

        # Explicit agent_id overrides default_agent_id and is remembered for subsequent calls.
        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Status?",
            agent_id="conversation.claude_override",
            emit_event=lambda _: None,
        )
        second_data = hass.services.async_call.call_args.args[2]
        assert second_data["agent_id"] == "conversation.claude_override"
        assert result.state["default_agent_id"] == "conversation.claude_override"

        # Subsequent call without explicit agent_id defaults to the last used agent.
        await orchestrator.async_run_prompt(
            "entry-1",
            "Another question?",
            emit_event=lambda _: None,
        )
        third_data = hass.services.async_call.call_args.args[2]
        assert third_data["agent_id"] == "conversation.claude_override"

    async def test_ai_task_agent_invokes_generate_data_service(self) -> None:
        agent_json = json.dumps({"assistant_message": "Answered via AI task.", "operations": []})
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response={"data": agent_json},
        )
        orchestrator = GenieAgentOrchestrator(hass)

        result = await orchestrator.async_run_prompt(
            "entry-1",
            "Summarize",
            agent_id="ai_task.anthropic_only",
            emit_event=lambda _: None,
        )

        assert result.assistant_message == "Answered via AI task."
        assert result.state["default_agent_id"] == "ai_task.anthropic_only"
        domain, service, service_data = hass.services.async_call.call_args.args[:3]
        assert domain == "ai_task"
        assert service == "generate_data"
        assert service_data["entity_id"] == "ai_task.anthropic_only"
        assert "Summarize" in service_data["instructions"]

    async def test_default_emit_broadcasts_to_runtime_subscribers(self) -> None:
        agent_json = json.dumps({"assistant_message": "Hi!", "operations": []})
        hass, runtime, _store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(agent_json)
        )
        received: list[dict[str, Any]] = []
        runtime.subscribers.add(received.append)

        orchestrator = GenieAgentOrchestrator(hass)
        await orchestrator.async_run_prompt("entry-1", "Say hi")

        assert any(e["type"] == EVENT_MESSAGE and e["text"] == "Hi!" for e in received)
        assert received[-1]["type"] == EVENT_DONE


# ---------------------------------------------------------------------------
# async_suggest tests
# ---------------------------------------------------------------------------


class TestAsyncSuggest:
    """Tests for contextual prompt suggestion generation."""

    async def test_suggest_from_plain_text_response(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(
                '- "Add a custom:kiosk-satellite-card for the Living Room Kiosk"\n'
            )
        )
        orchestrator = GenieAgentOrchestrator(hass)

        suggestion = await orchestrator.async_suggest("entry-1")
        assert suggestion == "Add a custom:kiosk-satellite-card for the Living Room Kiosk"

    async def test_suggest_from_json_response(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=_make_conversation_response(
                '```json\n{"suggestion": "Add a Kitchen area card with lighting controls"}\n```'
            )
        )
        orchestrator = GenieAgentOrchestrator(hass)

        suggestion = await orchestrator.async_suggest("entry-1")
        assert suggestion == "Add a Kitchen area card with lighting controls"

    async def test_suggest_injects_missing_entities_areas_and_custom_cards(self) -> None:
        hass, _runtime, store = _setup_hass_with_entry(
            lovelace_resources=[
                {"url": "/hacsfiles/area-card/area-card.js", "type": "module"},
                {
                    "url": "/hacsfiles/kiosk-satellite-card/kiosk-satellite-card.js",
                    "type": "module",
                },
            ],
            agent_response=_make_conversation_response(
                "Add a custom:area-card for the Kitchen"
            ),
        )
        await store.async_push_revision(
            cards=[{"type": "light", "entity": "light.living_room"}],
            prompt="Initial",
            assistant_message="Added living room light",
        )

        orchestrator = GenieAgentOrchestrator(hass)
        suggestion = await orchestrator.async_suggest("entry-1")
        assert suggestion == "Add a custom:area-card for the Kitchen"

        sent_prompt: str = hass.services.async_call.call_args.args[2]["text"]
        assert "custom:area-card" in sent_prompt
        assert "custom:kiosk-satellite-card" in sent_prompt
        assert "assist_satellite.living_room_kiosk" in sent_prompt
        assert "Kitchen" in sent_prompt

    async def test_suggest_missing_entry_raises_entry_not_found(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry()
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(EntryNotFoundError) as exc_info:
            await orchestrator.async_suggest("missing-entry")
        assert exc_info.value.code == ERR_NOT_FOUND

    async def test_suggest_agent_error_and_empty_response(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            agent_response=RuntimeError("timeout")
        )
        orchestrator = GenieAgentOrchestrator(hass)

        with pytest.raises(AgentExecutionError) as exc_info:
            await orchestrator.async_suggest("entry-1")
        assert exc_info.value.code == ERR_AGENT_ERROR

        hass2, _runtime2, _store2 = _setup_hass_with_entry(
            agent_response=_make_conversation_response("   ")
        )
        orchestrator2 = GenieAgentOrchestrator(hass2)
        with pytest.raises(AgentExecutionError) as exc_info2:
            await orchestrator2.async_suggest("entry-1")
        assert exc_info2.value.code == ERR_AGENT_ERROR

    async def test_prompt_includes_assist_satellite_device_ids(self) -> None:
        hass, _runtime, _store = _setup_hass_with_entry(
            entity_registry={
                "assist_satellite.living_room_kiosk": SimpleNamespace(
                    area_id=None, device_id="dev-kiosk-123"
                ),
            },
            device_registry={
                "dev-kiosk-123": SimpleNamespace(
                    area_id="living_room",
                    name="Living Room Satellite",
                    name_by_user="Mandoot",
                ),
            },
            lovelace_resources=[
                {
                    "url": "/local/community/kiosk-satellite-card/kiosk-satellite-card.js",
                    "type": "module",
                }
            ],
            agent_response=_make_conversation_response(
                json.dumps(
                    {
                        "assistant_message": "Added kiosk card.",
                        "operations": [
                            {
                                "op": "add",
                                "card": {
                                    "type": "custom:kiosk-satellite-card",
                                    "device": "dev-kiosk-123",
                                },
                            }
                        ],
                    }
                )
            ),
        )

        orchestrator = GenieAgentOrchestrator(hass)
        result = await orchestrator.async_run_prompt("entry-1", "Add kiosk card")
        assert result.mutated is True
        assert result.cards == [
            {"type": "custom:kiosk-satellite-card", "device": "dev-kiosk-123"}
        ]

        sent_prompt: str = hass.services.async_call.call_args.args[2]["text"]
        assert "ASSIST SATELLITE DEVICES:" in sent_prompt
        assert '"device_id": "dev-kiosk-123"' in sent_prompt
        assert '"device_name": "Mandoot"' in sent_prompt
        assert "device_id=dev-kiosk-123" in sent_prompt
        assert "LOVELACE CARD & LAYOUT REFERENCE" in sent_prompt
        assert "CHARACTER-FOR-CHARACTER" in sent_prompt
        assert '"type": "vertical-stack"' in sent_prompt
