"""Unit tests for the Genie Dashboard WebSocket API commands."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.genie_dashboard import agent as agent_module
from custom_components.genie_dashboard import websocket_api
from custom_components.genie_dashboard.const import (
    CONF_DEFAULT_AGENT_ID,
    CONF_ICON,
    CONF_TITLE,
    CONF_URL_PATH,
    DATA_ENTRIES,
    DATA_ORCHESTRATOR,
    DEFAULT_ICON,
    DEFAULT_LAYOUT,
    DOMAIN,
    ERR_AGENT_ERROR,
    ERR_BUSY,
    ERR_INVALID_PROMPT,
    ERR_NOT_FOUND,
    ERR_NOTHING_TO_REDO,
    ERR_NOTHING_TO_UNDO,
    ERR_VALIDATION_FAILED,
    EVENT_CARD_ADDED,
    EVENT_CARDS_REPLACED,
    EVENT_DONE,
    EVENT_ERROR,
    EVENT_STATUS,
    WS_GET,
    WS_LIST_AGENTS,
    WS_PROMPT,
    WS_REDO,
    WS_SUBSCRIBE,
    WS_SUGGEST,
    WS_UNDO,
    GenieEntryRuntime,
)
from custom_components.genie_dashboard.storage import DashboardStore


class FakeConnection:
    """Lightweight mock of Home Assistant's WebSocket ActiveConnection."""

    def __init__(self) -> None:
        self.results: list[tuple[Any, Any]] = []
        self.errors: list[tuple[Any, str, str]] = []
        self.messages: list[dict[str, Any]] = []
        self.subscriptions: dict[Any, Any] = {}

    def send_result(self, msg_id: Any, result: Any = None) -> None:
        self.results.append((msg_id, result))

    def send_error(self, msg_id: Any, code: str, message: str) -> None:
        self.errors.append((msg_id, code, message))

    def send_message(self, message: dict[str, Any]) -> None:
        self.messages.append(message)


@dataclass
class FakePromptResult:
    """Minimal PromptResult matching the shared agent.py contract."""

    assistant_message: str
    mutated: bool
    state: dict[str, Any]


def _make_agent_error_classes(monkeypatch: pytest.MonkeyPatch):
    """Return real or stubbed GenieAgentError hierarchy on agent_module."""
    base_cls = getattr(agent_module, "GenieAgentError", None)
    if base_cls is None:

        class _StubGenieAgentError(Exception):
            code: str = ERR_AGENT_ERROR

            def __init__(self, message: str, *, code: str | None = None) -> None:
                super().__init__(message)
                if code is not None:
                    self.code = code

        class _StubValidationFailedError(_StubGenieAgentError):
            code = ERR_VALIDATION_FAILED

        class _StubAgentExecutionError(_StubGenieAgentError):
            code = ERR_AGENT_ERROR

        monkeypatch.setattr(
            agent_module, "GenieAgentError", _StubGenieAgentError, raising=False
        )
        return (
            _StubGenieAgentError,
            _StubValidationFailedError,
            _StubAgentExecutionError,
        )

    validation_cls = getattr(agent_module, "ValidationFailedError", None)
    if validation_cls is None:

        class _ValidationErr(base_cls):  # type: ignore[misc, valid-type]
            code = ERR_VALIDATION_FAILED

        validation_cls = _ValidationErr

    exec_cls = getattr(agent_module, "AgentExecutionError", None)
    if exec_cls is None:

        class _ExecErr(base_cls):  # type: ignore[misc, valid-type]
            code = ERR_AGENT_ERROR

        exec_cls = _ExecErr

    return base_cls, validation_cls, exec_cls


async def _setup_entry(
    mock_hass: MagicMock,
    entry_id: str = "entry-1",
    *,
    title: str = "Living Room",
    icon: str = DEFAULT_ICON,
    url_path: str = "genie-living-room",
    default_agent_id: str | None = None,
) -> GenieEntryRuntime:
    """Register a GenieEntryRuntime backed by an in-memory DashboardStore."""
    entry = SimpleNamespace(
        entry_id=entry_id,
        title=title,
        data={
            CONF_TITLE: title,
            CONF_ICON: icon,
            CONF_URL_PATH: url_path,
            CONF_DEFAULT_AGENT_ID: default_agent_id,
        },
        options={},
    )
    mock_hass.config = SimpleNamespace(path=None)
    store = DashboardStore(mock_hass, entry_id)
    await store.async_load()
    runtime = GenieEntryRuntime(entry=entry, store=store)
    domain_data = mock_hass.data.setdefault(DOMAIN, {})
    domain_data.setdefault(DATA_ENTRIES, {})[entry_id] = runtime
    return runtime


# ---------------------------------------------------------------------------
# ws_get
# ---------------------------------------------------------------------------


async def test_ws_get_returns_dashboard_state(mock_hass: MagicMock) -> None:
    runtime = await _setup_entry(
        mock_hass,
        "entry-1",
        title="Kitchen",
        icon="mdi:silverware",
        url_path="genie-kitchen",
        default_agent_id="conversation.openai",
    )
    await runtime.store.async_push_revision(
        cards=[{"type": "entities", "entities": ["light.kitchen"]}],
        layout={"type": "grid", "columns": 2},
        prompt="Add kitchen lights",
        agent_id="conversation.openai",
        assistant_message="Added kitchen lights.",
    )
    conn = FakeConnection()

    await websocket_api.ws_get(
        mock_hass,
        conn,
        {"id": 1, "type": WS_GET, "entry_id": "entry-1"},
    )

    assert conn.errors == []
    assert len(conn.results) == 1
    msg_id, state = conn.results[0]
    assert msg_id == 1
    assert state == {
        "entry_id": "entry-1",
        "title": "Kitchen",
        "icon": "mdi:silverware",
        "url_path": "genie-kitchen",
        "cards": [{"type": "entities", "entities": ["light.kitchen"]}],
        "layout": {"type": "grid", "columns": 2},
        "revision_index": 0,
        "revision_count": 1,
        "can_undo": True,
        "can_redo": False,
        "busy": False,
        "last_assistant_message": "Added kitchen lights.",
        "default_agent_id": "conversation.openai",
    }


async def test_ws_get_not_found(mock_hass: MagicMock) -> None:
    conn = FakeConnection()

    await websocket_api.ws_get(
        mock_hass,
        conn,
        {"id": 2, "type": WS_GET, "entry_id": "missing"},
    )

    assert conn.results == []
    assert len(conn.errors) == 1
    assert conn.errors[0][0] == 2
    assert conn.errors[0][1] == ERR_NOT_FOUND


# ---------------------------------------------------------------------------
# ws_subscribe
# ---------------------------------------------------------------------------


async def test_ws_subscribe_receives_events_and_unsubscribes(
    mock_hass: MagicMock,
) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    conn = FakeConnection()

    await websocket_api.ws_subscribe(
        mock_hass,
        conn,
        {"id": 10, "type": WS_SUBSCRIBE, "entry_id": "entry-1"},
    )

    assert conn.errors == []
    assert conn.results == [(10, None)]
    assert 10 in conn.subscriptions
    assert len(runtime.subscribers) == 1

    event_payload = {"type": EVENT_STATUS, "message": "Thinking...", "busy": True}
    runtime.broadcast(event_payload)

    assert len(conn.messages) == 1
    assert conn.messages[0] == {
        "id": 10,
        "type": "event",
        "event": event_payload,
    }

    # Unsubscribe and verify no further messages are delivered
    conn.subscriptions[10]()
    assert len(runtime.subscribers) == 0

    runtime.broadcast({"type": EVENT_STATUS, "message": "Ignored", "busy": False})
    assert len(conn.messages) == 1


async def test_ws_subscribe_not_found(mock_hass: MagicMock) -> None:
    conn = FakeConnection()

    await websocket_api.ws_subscribe(
        mock_hass,
        conn,
        {"id": 11, "type": WS_SUBSCRIBE, "entry_id": "nope"},
    )

    assert conn.results == []
    assert conn.subscriptions == {}
    assert len(conn.errors) == 1
    assert conn.errors[0][:2] == (11, ERR_NOT_FOUND)


# ---------------------------------------------------------------------------
# ws_prompt
# ---------------------------------------------------------------------------


async def test_ws_prompt_happy_path_and_streaming(mock_hass: MagicMock) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    sub_conn = FakeConnection()
    await websocket_api.ws_subscribe(
        mock_hass,
        sub_conn,
        {"id": 20, "type": WS_SUBSCRIBE, "entry_id": "entry-1"},
    )

    expected_state = runtime.build_dashboard_state(busy_override=False)

    async def fake_run_prompt(
        entry_id: str,
        prompt: str,
        *,
        agent_id: str | None = None,
        emit_event: Any = None,
    ) -> FakePromptResult:
        assert entry_id == "entry-1"
        assert prompt == "Add a thermostat card"
        assert agent_id == "conversation.openai"
        assert runtime.lock.locked() is True
        if emit_event is not None:
            emit_event({"type": EVENT_STATUS, "message": "Working...", "busy": True})
            emit_event(
                {
                    "type": EVENT_CARD_ADDED,
                    "index": 0,
                    "card": {"type": "thermostat", "entity": "climate.living_room"},
                }
            )
            emit_event(
                {
                    "type": EVENT_DONE,
                    "state": expected_state,
                    "assistant_message": "Added thermostat.",
                }
            )
        return FakePromptResult(
            assistant_message="Added thermostat.",
            mutated=True,
            state=expected_state,
        )

    orchestrator = MagicMock()
    orchestrator.async_run_prompt = AsyncMock(side_effect=fake_run_prompt)
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn,
        {
            "id": 21,
            "type": WS_PROMPT,
            "entry_id": "entry-1",
            "prompt": "Add a thermostat card",
            "agent_id": "conversation.openai",
        },
    )

    assert runtime.lock.locked() is False
    assert conn.errors == []
    assert conn.results == [
        (
            21,
            {
                "assistant_message": "Added thermostat.",
                "mutated": True,
                "state": expected_state,
            },
        )
    ]
    assert [m["event"]["type"] for m in sub_conn.messages] == [
        EVENT_STATUS,
        EVENT_CARD_ADDED,
        EVENT_DONE,
    ]


async def test_ws_prompt_not_found(mock_hass: MagicMock) -> None:
    conn = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn,
        {"id": 22, "type": WS_PROMPT, "entry_id": "unknown", "prompt": "Hello"},
    )
    assert conn.results == []
    assert conn.errors[0][:2] == (22, ERR_NOT_FOUND)


@pytest.mark.parametrize("bad_prompt", ["", "   ", "\n\t  "])
async def test_ws_prompt_invalid_prompt(
    mock_hass: MagicMock, bad_prompt: str
) -> None:
    await _setup_entry(mock_hass, "entry-1")
    conn = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn,
        {"id": 23, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": bad_prompt},
    )
    assert conn.results == []
    assert conn.errors[0][:2] == (23, ERR_INVALID_PROMPT)


async def test_ws_prompt_busy_rejects_concurrent_request(
    mock_hass: MagicMock,
) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    started = asyncio.Event()
    release = asyncio.Event()
    expected_state = runtime.build_dashboard_state(busy_override=False)

    async def slow_prompt(*args: Any, **kwargs: Any) -> FakePromptResult:
        started.set()
        await release.wait()
        return FakePromptResult(
            assistant_message="Done",
            mutated=False,
            state=expected_state,
        )

    orchestrator = MagicMock()
    orchestrator.async_run_prompt = AsyncMock(side_effect=slow_prompt)
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn1 = FakeConnection()
    conn2 = FakeConnection()

    task1 = asyncio.create_task(
        websocket_api.ws_prompt(
            mock_hass,
            conn1,
            {"id": 30, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": "First"},
        )
    )
    await started.wait()

    await websocket_api.ws_prompt(
        mock_hass,
        conn2,
        {"id": 31, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": "Second"},
    )
    assert conn2.results == []
    assert conn2.errors[0][:2] == (31, ERR_BUSY)

    release.set()
    await task1
    assert conn1.errors == []
    assert len(conn1.results) == 1
    assert runtime.lock.locked() is False


async def test_ws_prompt_validation_failed_and_releases_lock(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    _, validation_err_cls, _ = _make_agent_error_classes(monkeypatch)

    orchestrator = MagicMock()
    orchestrator.async_run_prompt = AsyncMock(
        side_effect=validation_err_cls("Unsafe card rejected")
    )
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn,
        {"id": 32, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": "Bad card"},
    )

    assert runtime.lock.locked() is False
    assert conn.results == []
    assert conn.errors == [(32, ERR_VALIDATION_FAILED, "Unsafe card rejected")]


async def test_ws_prompt_agent_error_and_unexpected_exception_releases_lock(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    _, _, agent_exec_err_cls = _make_agent_error_classes(monkeypatch)

    sub_conn = FakeConnection()
    await websocket_api.ws_subscribe(
        mock_hass,
        sub_conn,
        {"id": 40, "type": WS_SUBSCRIBE, "entry_id": "entry-1"},
    )

    # 1. Explicit AgentExecutionError
    orchestrator = MagicMock()
    orchestrator.async_run_prompt = AsyncMock(
        side_effect=agent_exec_err_cls("Agent timed out")
    )
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn1 = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn1,
        {"id": 41, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": "Hello"},
    )
    assert runtime.lock.locked() is False
    assert conn1.errors == [(41, ERR_AGENT_ERROR, "Agent timed out")]

    # 2. Unexpected RuntimeError broadcasts EVENT_ERROR and releases lock
    orchestrator.async_run_prompt = AsyncMock(side_effect=RuntimeError("Boom"))
    conn2 = FakeConnection()
    await websocket_api.ws_prompt(
        mock_hass,
        conn2,
        {"id": 42, "type": WS_PROMPT, "entry_id": "entry-1", "prompt": "Hello"},
    )
    assert runtime.lock.locked() is False
    assert conn2.errors == [(42, ERR_AGENT_ERROR, "Boom")]
    assert len(sub_conn.messages) == 1
    assert sub_conn.messages[0]["event"] == {
        "type": EVENT_ERROR,
        "code": ERR_AGENT_ERROR,
        "message": "Boom",
    }


# ---------------------------------------------------------------------------
# ws_suggest
# ---------------------------------------------------------------------------


async def test_ws_suggest_happy_path(mock_hass: MagicMock) -> None:
    await _setup_entry(mock_hass, "entry-1")
    orchestrator = MagicMock()
    orchestrator.async_suggest = AsyncMock(
        return_value="Add an area card for the Kitchen"
    )
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn = FakeConnection()
    await websocket_api.ws_suggest(
        mock_hass,
        conn,
        {
            "id": 50,
            "type": WS_SUGGEST,
            "entry_id": "entry-1",
            "agent_id": "conversation.openai",
        },
    )

    orchestrator.async_suggest.assert_awaited_once_with(
        "entry-1", agent_id="conversation.openai"
    )
    assert conn.errors == []
    assert conn.results == [(50, {"suggestion": "Add an area card for the Kitchen"})]


async def test_ws_suggest_not_found(mock_hass: MagicMock) -> None:
    conn = FakeConnection()
    await websocket_api.ws_suggest(
        mock_hass,
        conn,
        {"id": 51, "type": WS_SUGGEST, "entry_id": "missing"},
    )
    assert conn.results == []
    assert conn.errors[0][:2] == (51, ERR_NOT_FOUND)


async def test_ws_suggest_agent_error(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _setup_entry(mock_hass, "entry-1")
    _, _, agent_exec_err_cls = _make_agent_error_classes(monkeypatch)

    orchestrator = MagicMock()
    orchestrator.async_suggest = AsyncMock(
        side_effect=agent_exec_err_cls("Provider unavailable")
    )
    mock_hass.data[DOMAIN][DATA_ORCHESTRATOR] = orchestrator

    conn = FakeConnection()
    await websocket_api.ws_suggest(
        mock_hass,
        conn,
        {"id": 52, "type": WS_SUGGEST, "entry_id": "entry-1"},
    )
    assert conn.results == []
    assert conn.errors == [(52, ERR_AGENT_ERROR, "Provider unavailable")]

    # Unexpected exception also maps to agent_error
    orchestrator.async_suggest = AsyncMock(side_effect=ValueError("Unexpected"))
    conn2 = FakeConnection()
    await websocket_api.ws_suggest(
        mock_hass,
        conn2,
        {"id": 53, "type": WS_SUGGEST, "entry_id": "entry-1"},
    )
    assert conn2.errors == [(53, ERR_AGENT_ERROR, "Unexpected")]


# ---------------------------------------------------------------------------
# ws_undo and ws_redo
# ---------------------------------------------------------------------------


async def test_ws_undo_and_redo_lifecycle_and_broadcasts(
    mock_hass: MagicMock,
) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    await runtime.store.async_push_revision(
        cards=[{"type": "entities", "entities": ["light.living_room"]}],
        layout={"type": "grid", "columns": 2},
        prompt="First card",
        assistant_message="Added first card.",
    )
    await runtime.store.async_push_revision(
        cards=[
            {"type": "entities", "entities": ["light.living_room"]},
            {"type": "thermostat", "entity": "climate.living_room"},
        ],
        layout={"type": "grid", "columns": 3},
        prompt="Second card",
        assistant_message="Added second card.",
    )

    sub_conn = FakeConnection()
    await websocket_api.ws_subscribe(
        mock_hass,
        sub_conn,
        {"id": 60, "type": WS_SUBSCRIBE, "entry_id": "entry-1"},
    )

    # Undo from revision 1 -> 0
    conn = FakeConnection()
    await websocket_api.ws_undo(
        mock_hass,
        conn,
        {"id": 61, "type": WS_UNDO, "entry_id": "entry-1"},
    )
    assert conn.errors == []
    state = conn.results[0][1]["state"]
    assert state["revision_index"] == 0
    assert state["revision_count"] == 2
    assert state["can_undo"] is True
    assert state["can_redo"] is True
    assert len(state["cards"]) == 1
    assert state["last_assistant_message"] == "Added first card."

    assert [m["event"]["type"] for m in sub_conn.messages] == [
        EVENT_CARDS_REPLACED,
        EVENT_DONE,
    ]
    assert sub_conn.messages[0]["event"] == {
        "type": EVENT_CARDS_REPLACED,
        "cards": state["cards"],
        "layout": state["layout"],
        "revision_index": 0,
        "revision_count": 2,
        "can_undo": True,
        "can_redo": True,
    }
    assert sub_conn.messages[1]["event"] == {
        "type": EVENT_DONE,
        "state": state,
        "assistant_message": "Added first card.",
    }

    # Undo from revision 0 -> -1 (empty state)
    sub_conn.messages.clear()
    conn_empty = FakeConnection()
    await websocket_api.ws_undo(
        mock_hass,
        conn_empty,
        {"id": 62, "type": WS_UNDO, "entry_id": "entry-1"},
    )
    empty_state = conn_empty.results[0][1]["state"]
    assert empty_state["revision_index"] == -1
    assert empty_state["cards"] == []
    assert empty_state["layout"] == DEFAULT_LAYOUT
    assert empty_state["can_undo"] is False
    assert empty_state["can_redo"] is True
    assert empty_state["last_assistant_message"] is None
    assert sub_conn.messages[1]["event"]["assistant_message"] == ""

    # Undo at -1 -> nothing_to_undo
    conn_err = FakeConnection()
    await websocket_api.ws_undo(
        mock_hass,
        conn_err,
        {"id": 63, "type": WS_UNDO, "entry_id": "entry-1"},
    )
    assert conn_err.results == []
    assert conn_err.errors[0][:2] == (63, ERR_NOTHING_TO_UNDO)

    # Redo from -1 -> 0
    sub_conn.messages.clear()
    conn_redo = FakeConnection()
    await websocket_api.ws_redo(
        mock_hass,
        conn_redo,
        {"id": 64, "type": WS_REDO, "entry_id": "entry-1"},
    )
    redo_state = conn_redo.results[0][1]["state"]
    assert redo_state["revision_index"] == 0
    assert len(redo_state["cards"]) == 1
    assert redo_state["can_undo"] is True
    assert redo_state["can_redo"] is True
    assert [m["event"]["type"] for m in sub_conn.messages] == [
        EVENT_CARDS_REPLACED,
        EVENT_DONE,
    ]

    # Redo from 0 -> 1, then redo at latest -> nothing_to_redo
    await websocket_api.ws_redo(
        mock_hass,
        FakeConnection(),
        {"id": 65, "type": WS_REDO, "entry_id": "entry-1"},
    )
    conn_redo_err = FakeConnection()
    await websocket_api.ws_redo(
        mock_hass,
        conn_redo_err,
        {"id": 66, "type": WS_REDO, "entry_id": "entry-1"},
    )
    assert conn_redo_err.results == []
    assert conn_redo_err.errors[0][:2] == (66, ERR_NOTHING_TO_REDO)

    # Verify persistence across a fresh store load
    persisted = await runtime.store._store.async_load()
    assert persisted is not None
    assert persisted["current_index"] == 1


async def test_ws_undo_redo_not_found_and_busy(mock_hass: MagicMock) -> None:
    runtime = await _setup_entry(mock_hass, "entry-1")
    await runtime.store.async_push_revision(
        cards=[{"type": "entities", "entities": ["light.a"]}],
        prompt="Add card",
    )

    # not_found
    conn_nf_undo = FakeConnection()
    await websocket_api.ws_undo(
        mock_hass,
        conn_nf_undo,
        {"id": 70, "type": WS_UNDO, "entry_id": "missing"},
    )
    assert conn_nf_undo.errors[0][:2] == (70, ERR_NOT_FOUND)

    conn_nf_redo = FakeConnection()
    await websocket_api.ws_redo(
        mock_hass,
        conn_nf_redo,
        {"id": 71, "type": WS_REDO, "entry_id": "missing"},
    )
    assert conn_nf_redo.errors[0][:2] == (71, ERR_NOT_FOUND)

    # busy while lock is held
    async with runtime.lock:
        conn_busy_undo = FakeConnection()
        await websocket_api.ws_undo(
            mock_hass,
            conn_busy_undo,
            {"id": 72, "type": WS_UNDO, "entry_id": "entry-1"},
        )
        assert conn_busy_undo.errors[0][:2] == (72, ERR_BUSY)

        conn_busy_redo = FakeConnection()
        await websocket_api.ws_redo(
            mock_hass,
            conn_busy_redo,
            {"id": 73, "type": WS_REDO, "entry_id": "entry-1"},
        )
        assert conn_busy_redo.errors[0][:2] == (73, ERR_BUSY)


# ---------------------------------------------------------------------------
# ws_list_agents
# ---------------------------------------------------------------------------


async def test_ws_list_agents_from_hass_states(mock_hass: MagicMock) -> None:
    """When real LLM conversation entities exist, exclude built-in non-LLM HA agent."""
    mock_hass.states.async_all.return_value = [
        SimpleNamespace(
            entity_id="light.living_room",
            attributes={"friendly_name": "Living Room Light"},
        ),
        SimpleNamespace(
            entity_id="conversation.openai",
            attributes={"friendly_name": "OpenAI Assistant"},
        ),
        SimpleNamespace(
            entity_id="conversation.home_assistant",
            attributes={"friendly_name": "Home Assistant"},
        ),
    ]
    conn = FakeConnection()

    await websocket_api.ws_list_agents(
        mock_hass,
        conn,
        {"id": 80, "type": WS_LIST_AGENTS},
    )

    assert conn.errors == []
    assert conn.results == [
        (
            80,
            {
                "agents": [
                    {
                        "agent_id": "conversation.openai",
                        "name": "OpenAI Assistant",
                        "is_default": True,
                    },
                ]
            },
        )
    ]


async def test_ws_list_agents_deduplicates_agent_manager_and_ai_task(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Deduplicate config-entry AgentManager IDs and ai_task entities sharing a config entry."""
    states = [
        SimpleNamespace(
            entity_id="conversation.home_assistant",
            attributes={"friendly_name": "Home Assistant"},
        ),
        SimpleNamespace(
            entity_id="conversation.jev",
            attributes={"friendly_name": "Jev"},
        ),
        SimpleNamespace(
            entity_id="conversation.ollama_conversation",
            attributes={"friendly_name": "Ollama Conversation"},
        ),
        SimpleNamespace(
            entity_id="conversation.qwen",
            attributes={"friendly_name": "Qwen"},
        ),
        SimpleNamespace(
            entity_id="conversation.google_ai_conversation",
            attributes={"friendly_name": "Google AI Conversation"},
        ),
        SimpleNamespace(
            entity_id="ai_task.jev",
            attributes={"friendly_name": "Jev", "supported_features": 11},
        ),
        SimpleNamespace(
            entity_id="ai_task.google_ai_task",
            attributes={"friendly_name": "Google AI Task", "supported_features": 7},
        ),
        SimpleNamespace(
            entity_id="ai_task.anthropic_only",
            attributes={"friendly_name": "Claude AI Task", "supported_features": 1},
        ),
        SimpleNamespace(
            entity_id="ai_task.image_only",
            attributes={"friendly_name": "Image Generator", "supported_features": 4},
        ),
    ]
    mock_hass.states.async_all.side_effect = lambda domain=None: (
        [s for s in states if s.entity_id.startswith(f"{domain}.")]
        if domain
        else states
    )

    monkeypatch.setattr(
        websocket_api,
        "_get_entity_config_entry_map",
        lambda _hass: (
            {
                "conversation.jev": "entry_jev",
                "conversation.ollama_conversation": "entry_ollama",
                "conversation.qwen": "entry_ollama",
                "conversation.google_ai_conversation": "entry_google",
                "ai_task.jev": "entry_jev",
                "ai_task.google_ai_task": "entry_google",
                "ai_task.anthropic_only": "entry_anthropic",
                "ai_task.image_only": "entry_image",
            },
            {"entry_jev", "entry_ollama", "entry_google"},
        ),
    )
    monkeypatch.setattr(
        websocket_api,
        "_get_preferred_pipeline_agent_id",
        lambda _hass: "conversation.jev",
    )

    fake_manager = SimpleNamespace(
        default_agent="conversation.home_assistant",
        async_get_agent_info=lambda: [
            SimpleNamespace(id="entry_jev", name="Jev"),
            SimpleNamespace(id="entry_ollama", name="http://host.docker.internal:11434"),
            SimpleNamespace(id="entry_google", name="Google Generative AI"),
            SimpleNamespace(id="homeassistant", name="Home Assistant"),
            SimpleNamespace(id="entry_legacy_custom", name="Legacy Custom LLM"),
        ],
    )
    fake_conversation_mod = SimpleNamespace(get_agent_manager=lambda _hass: fake_manager)
    import sys

    monkeypatch.setitem(sys.modules, "homeassistant.components.conversation", fake_conversation_mod)
    fake_components = SimpleNamespace(conversation=fake_conversation_mod)
    monkeypatch.setitem(sys.modules, "homeassistant.components", fake_components)

    conn = FakeConnection()
    await websocket_api.ws_list_agents(
        mock_hass,
        conn,
        {"id": 83, "type": WS_LIST_AGENTS},
    )

    assert conn.errors == []
    assert conn.results == [
        (
            83,
            {
                "agents": [
                    {
                        "agent_id": "conversation.jev",
                        "name": "Jev",
                        "is_default": True,
                    },
                    {
                        "agent_id": "conversation.ollama_conversation",
                        "name": "Ollama Conversation",
                        "is_default": False,
                    },
                    {
                        "agent_id": "conversation.qwen",
                        "name": "Qwen",
                        "is_default": False,
                    },
                    {
                        "agent_id": "conversation.google_ai_conversation",
                        "name": "Google AI Conversation",
                        "is_default": False,
                    },
                    {
                        "agent_id": "entry_legacy_custom",
                        "name": "Legacy Custom LLM",
                        "is_default": False,
                    },
                    {
                        "agent_id": "ai_task.anthropic_only",
                        "name": "Claude AI Task",
                        "is_default": False,
                    },
                ]
            },
        )
    ]


async def test_ws_list_agents_fallback_when_no_states(mock_hass: MagicMock) -> None:
    mock_hass.states.async_all.return_value = []
    conn = FakeConnection()

    await websocket_api.ws_list_agents(
        mock_hass,
        conn,
        {"id": 81, "type": WS_LIST_AGENTS},
    )

    assert conn.errors == []
    assert conn.results == [
        (
            81,
            {
                "agents": [
                    {
                        "agent_id": "conversation.home_assistant",
                        "name": "Home Assistant",
                        "is_default": True,
                    }
                ]
            },
        )
    ]


async def test_ws_list_agents_marks_first_default_without_builtin(
    mock_hass: MagicMock,
) -> None:
    mock_hass.states.async_all.return_value = [
        SimpleNamespace(
            entity_id="conversation.claude",
            attributes={"friendly_name": "Claude"},
        ),
        SimpleNamespace(
            entity_id="conversation.gemini",
            attributes={"friendly_name": "Gemini"},
        ),
    ]
    conn = FakeConnection()

    await websocket_api.ws_list_agents(
        mock_hass,
        conn,
        {"id": 82, "type": WS_LIST_AGENTS},
    )

    assert conn.results == [
        (
            82,
            {
                "agents": [
                    {
                        "agent_id": "conversation.claude",
                        "name": "Claude",
                        "is_default": True,
                    },
                    {
                        "agent_id": "conversation.gemini",
                        "name": "Gemini",
                        "is_default": False,
                    },
                ]
            },
        )
    ]


def test_get_entity_config_entry_map_handles_mapping_subclass(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HA's EntityRegistry.entities is a Mapping subclass, not a plain dict."""
    from collections.abc import Mapping
    import sys

    class FakeEntityRegistryItems(Mapping[str, Any]):
        def __init__(self, items: dict[str, Any]) -> None:
            self._items = items

        def __getitem__(self, key: str) -> Any:
            return self._items[key]

        def __iter__(self) -> Any:
            return iter(self._items)

        def __len__(self) -> int:
            return len(self._items)

    fake_registry = SimpleNamespace(
        entities=FakeEntityRegistryItems(
            {
                "conversation.jev": SimpleNamespace(
                    entity_id="conversation.jev",
                    config_entry_id="entry_jev",
                ),
                "ai_task.jev": SimpleNamespace(
                    entity_id="ai_task.jev",
                    config_entry_id="entry_jev",
                ),
            }
        )
    )
    fake_er = SimpleNamespace(async_get=lambda _hass: fake_registry)
    monkeypatch.setitem(sys.modules, "homeassistant.helpers.entity_registry", fake_er)
    monkeypatch.setitem(
        sys.modules,
        "homeassistant.helpers",
        SimpleNamespace(entity_registry=fake_er),
    )

    entity_to_entry, conv_entries = websocket_api._get_entity_config_entry_map(mock_hass)
    assert entity_to_entry == {
        "conversation.jev": "entry_jev",
        "ai_task.jev": "entry_jev",
    }
    assert conv_entries == {"entry_jev"}


# ---------------------------------------------------------------------------
# async_register_websocket_commands
# ---------------------------------------------------------------------------


def test_async_register_websocket_commands_registers_all_seven(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_ha_ws = MagicMock()
    monkeypatch.setattr(websocket_api, "ha_websocket_api", fake_ha_ws)

    websocket_api.async_register_websocket_commands(mock_hass)

    assert fake_ha_ws.async_register_command.call_count == 8
    registered_handlers = [
        call.args[1] for call in fake_ha_ws.async_register_command.call_args_list
    ]
    assert registered_handlers == [
        websocket_api.ws_get,
        websocket_api.ws_subscribe,
        websocket_api.ws_prompt,
        websocket_api.ws_suggest,
        websocket_api.ws_undo,
        websocket_api.ws_redo,
        websocket_api.ws_list_agents,
        websocket_api.ws_sync_card_catalog,
    ]


async def test_ws_sync_card_catalog_stores_cleaned_entries(mock_hass: MagicMock) -> None:
    conn = FakeConnection()
    await websocket_api.ws_sync_card_catalog(
        mock_hass,
        conn,
        {
            "id": 99,
            "type": "genie_dashboard/sync_card_catalog",
            "cards": [
                {
                    "card_type": "custom:color-fx-card",
                    "name": "Color FX",
                    "description": "Toggle Color FX",
                    "stub_config": {"type": "custom:color-fx-card", "entity": "switch.fx"},
                    "form_keys": ["entity", "  "],
                },
                {"card_type": ""},
                "not-a-dict",
            ],
        },
    )

    assert conn.errors == []
    assert conn.results == [(99, {"count": 1})]
    stored = mock_hass.data[DOMAIN]["frontend_card_catalog"]
    assert stored == [
        {
            "card_type": "custom:color-fx-card",
            "name": "Color FX",
            "description": "Toggle Color FX",
            "stub_config": {"type": "custom:color-fx-card", "entity": "switch.fx"},
            "form_keys": ["entity"],
        }
    ]


def test_async_register_websocket_commands_noops_without_ha(
    mock_hass: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(websocket_api, "ha_websocket_api", None)
    websocket_api.async_register_websocket_commands(mock_hass)
