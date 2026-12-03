"""WebSocket API commands for the Genie Dashboard frontend panel.

Registers the 7 Genie Dashboard WebSocket commands:
- ``genie_dashboard/get``
- ``genie_dashboard/subscribe``
- ``genie_dashboard/prompt``
- ``genie_dashboard/suggest``
- ``genie_dashboard/undo``
- ``genie_dashboard/redo``
- ``genie_dashboard/list_agents``
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from .const import (
    DATA_ENTRIES,
    DATA_ORCHESTRATOR,
    DOMAIN,
    ERR_AGENT_ERROR,
    ERR_BUSY,
    ERR_INVALID_PROMPT,
    ERR_NOT_FOUND,
    ERR_NOTHING_TO_REDO,
    ERR_NOTHING_TO_UNDO,
    EVENT_CARDS_REPLACED,
    EVENT_DONE,
    EVENT_ERROR,
    WS_GET,
    WS_LIST_AGENTS,
    WS_PROMPT,
    WS_REDO,
    WS_SUBSCRIBE,
    WS_SUGGEST,
    WS_UNDO,
    GenieEntryRuntime,
)
from .storage import NothingToRedoError, NothingToUndoError

if TYPE_CHECKING:
    from homeassistant.components.websocket_api import ActiveConnection
    from homeassistant.core import HomeAssistant

try:
    import voluptuous as vol
except ImportError:  # pragma: no cover - allows importing without voluptuous installed
    vol = None  # type: ignore[assignment]

try:
    from homeassistant.components import websocket_api as ha_websocket_api
except ImportError:  # pragma: no cover - allows importing without HA installed
    ha_websocket_api = None  # type: ignore[assignment]

BUILTIN_AGENT_ID = "conversation.home_assistant"
BUILTIN_AGENT_NAME = "Home Assistant"


def _websocket_command(
    schema_builder: Callable[[Any], dict[Any, Any]],
) -> Callable[[Any], Any]:
    """Apply ``ha_websocket_api.websocket_command`` when HA & voluptuous are installed."""
    if ha_websocket_api is not None and vol is not None:
        return ha_websocket_api.websocket_command(schema_builder(vol))
    return lambda func: func


def _async_response(func: Any) -> Any:
    """Apply ``ha_websocket_api.async_response`` when HA is installed."""
    if ha_websocket_api is not None:
        return ha_websocket_api.async_response(func)
    return func


def _get_orchestrator(hass: Any) -> Any:
    """Return the cached ``GenieAgentOrchestrator`` for ``hass``, creating it if needed."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    orchestrator = domain_data.get(DATA_ORCHESTRATOR)
    if orchestrator is None:
        from .agent import GenieAgentOrchestrator

        orchestrator = GenieAgentOrchestrator(hass)
        domain_data[DATA_ORCHESTRATOR] = orchestrator
    return orchestrator


def _get_runtime(hass: Any, entry_id: str) -> GenieEntryRuntime | None:
    """Look up the ``GenieEntryRuntime`` for ``entry_id``."""
    return hass.data.get(DOMAIN, {}).get(DATA_ENTRIES, {}).get(entry_id)


def _make_event_message(msg_id: Any, event: dict[str, Any]) -> dict[str, Any]:
    """Format a WebSocket event message using HA's helper or a plain dict fallback."""
    if ha_websocket_api is not None and hasattr(ha_websocket_api, "event_message"):
        return ha_websocket_api.event_message(msg_id, event)
    return {"id": msg_id, "type": "event", "event": event}


def _get_agent_error_type() -> type[BaseException] | None:
    """Return ``GenieAgentError`` from ``.agent`` if defined."""
    from . import agent as agent_module

    err_cls = getattr(agent_module, "GenieAgentError", None)
    if isinstance(err_cls, type) and issubclass(err_cls, BaseException):
        return err_cls
    return None


def _broadcast_revision_change(
    runtime: GenieEntryRuntime,
    state: dict[str, Any],
) -> None:
    """Broadcast ``cards_replaced`` followed by ``done`` after an undo/redo step."""
    runtime.broadcast(
        {
            "type": EVENT_CARDS_REPLACED,
            "cards": state["cards"],
            "layout": state["layout"],
            "revision_index": state["revision_index"],
            "revision_count": state["revision_count"],
            "can_undo": state["can_undo"],
            "can_redo": state["can_redo"],
        }
    )
    runtime.broadcast(
        {
            "type": EVENT_DONE,
            "state": state,
            "assistant_message": state["last_assistant_message"] or "",
        }
    )


def _discover_agents(hass: Any) -> list[dict[str, Any]]:
    """Discover available Home Assistant conversation agents."""
    agents_by_id: dict[str, dict[str, Any]] = {}
    default_agent_id: str | None = None

    # 1. Inspect Home Assistant's conversation component when available.
    try:
        from homeassistant.components import conversation as ha_conversation
    except ImportError:
        ha_conversation = None

    if ha_conversation is not None:
        try:
            get_info = getattr(ha_conversation, "async_get_agent_info", None)
            if callable(get_info):
                info = get_info(hass)
                info_id = getattr(info, "id", None)
                info_name = getattr(info, "name", None)
                if isinstance(info_id, str) and info_id:
                    default_agent_id = info_id
                    agents_by_id[info_id] = {
                        "agent_id": info_id,
                        "name": str(info_name) if info_name else info_id,
                        "is_default": False,
                    }
        except Exception:
            pass

        try:
            get_manager = getattr(ha_conversation, "get_agent_manager", None)
            if callable(get_manager):
                manager = get_manager(hass)
                if manager is not None:
                    mgr_default = getattr(manager, "default_agent", None)
                    if isinstance(mgr_default, str) and mgr_default:
                        default_agent_id = mgr_default
                    get_agents = getattr(manager, "async_get_agent_info", None)
                    if callable(get_agents):
                        infos = get_agents()
                        if isinstance(infos, (list, tuple, set)):
                            for info in infos:
                                info_id = getattr(info, "id", None)
                                info_name = getattr(info, "name", None)
                                if isinstance(info_id, str) and info_id:
                                    agents_by_id.setdefault(
                                        info_id,
                                        {
                                            "agent_id": info_id,
                                            "name": str(info_name) if info_name else info_id,
                                            "is_default": False,
                                        },
                                    )
        except Exception:
            pass

    # 2. Inspect conversation.* entities from hass.states.
    states_registry = getattr(hass, "states", None)
    async_all = getattr(states_registry, "async_all", None)
    if callable(async_all):
        raw_states: Any = []
        try:
            raw_states = async_all("conversation")
        except TypeError:
            try:
                raw_states = async_all()
            except Exception:
                raw_states = []
        except Exception:
            raw_states = []

        if raw_states is not None:
            for state in raw_states:
                entity_id = getattr(state, "entity_id", None)
                if not isinstance(entity_id, str) or not entity_id.startswith("conversation."):
                    continue
                attrs = getattr(state, "attributes", None)
                friendly_name = (
                    attrs.get("friendly_name")
                    if isinstance(attrs, dict)
                    else None
                )
                name = str(friendly_name) if friendly_name else entity_id
                if entity_id not in agents_by_id:
                    agents_by_id[entity_id] = {
                        "agent_id": entity_id,
                        "name": name,
                        "is_default": False,
                    }
                elif friendly_name and agents_by_id[entity_id]["name"] == entity_id:
                    agents_by_id[entity_id]["name"] = name

    # 3. Always ensure a fallback built-in agent is available if none were found.
    if not agents_by_id:
        agents_by_id[BUILTIN_AGENT_ID] = {
            "agent_id": BUILTIN_AGENT_ID,
            "name": BUILTIN_AGENT_NAME,
            "is_default": True,
        }
        default_agent_id = BUILTIN_AGENT_ID

    if default_agent_id is None or default_agent_id not in agents_by_id:
        if BUILTIN_AGENT_ID in agents_by_id:
            default_agent_id = BUILTIN_AGENT_ID
        else:
            default_agent_id = next(iter(agents_by_id))

    result: list[dict[str, Any]] = []
    for agent_id, agent_info in agents_by_id.items():
        result.append(
            {
                "agent_id": agent_id,
                "name": agent_info["name"],
                "is_default": agent_id == default_agent_id,
            }
        )
    return result


def async_register_websocket_commands(hass: HomeAssistant) -> None:
    """Register all Genie Dashboard WebSocket API commands on ``hass``."""
    if ha_websocket_api is None:
        return
    for handler in (
        ws_get,
        ws_subscribe,
        ws_prompt,
        ws_suggest,
        ws_undo,
        ws_redo,
        ws_list_agents,
    ):
        ha_websocket_api.async_register_command(hass, handler)


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_GET,
        v.Required("entry_id"): str,
    }
)
@_async_response
async def ws_get(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/get`` to return the current dashboard state."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    connection.send_result(msg_id, runtime.build_dashboard_state())


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_SUBSCRIBE,
        v.Required("entry_id"): str,
    }
)
@_async_response
async def ws_subscribe(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/subscribe`` for live dashboard build events."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    def _on_event(event: dict[str, Any]) -> None:
        connection.send_message(_make_event_message(msg_id, event))

    runtime.subscribers.add(_on_event)

    def _unsubscribe() -> None:
        runtime.subscribers.discard(_on_event)

    connection.subscriptions[msg_id] = _unsubscribe
    connection.send_result(msg_id)


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_PROMPT,
        v.Required("entry_id"): str,
        v.Required("prompt"): str,
        v.Optional("agent_id"): v.Any(None, str),
    }
)
@_async_response
async def ws_prompt(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/prompt`` to invoke the agent orchestrator."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    prompt = msg.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip():
        connection.send_error(
            msg_id,
            ERR_INVALID_PROMPT,
            "Prompt must be a non-empty string.",
        )
        return

    if runtime.lock.locked():
        connection.send_error(
            msg_id,
            ERR_BUSY,
            "Another prompt operation is currently executing for this dashboard.",
        )
        return

    agent_id = msg.get("agent_id")
    orchestrator = _get_orchestrator(hass)

    try:
        async with runtime.lock:
            result = await orchestrator.async_run_prompt(
                entry_id,
                prompt,
                agent_id=agent_id,
                emit_event=runtime.broadcast,
            )
    except Exception as exc:
        agent_error_cls = _get_agent_error_type()
        if agent_error_cls is not None and isinstance(exc, agent_error_cls):
            code = getattr(exc, "code", ERR_AGENT_ERROR)
            connection.send_error(msg_id, code, str(exc))
            return

        runtime.broadcast(
            {
                "type": EVENT_ERROR,
                "code": ERR_AGENT_ERROR,
                "message": str(exc),
            }
        )
        connection.send_error(msg_id, ERR_AGENT_ERROR, str(exc))
        return

    connection.send_result(
        msg_id,
        {
            "assistant_message": result.assistant_message,
            "mutated": result.mutated,
            "state": result.state,
        },
    )


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_SUGGEST,
        v.Required("entry_id"): str,
        v.Optional("agent_id"): v.Any(None, str),
    }
)
@_async_response
async def ws_suggest(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/suggest`` to return a contextual prompt suggestion."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    agent_id = msg.get("agent_id")
    orchestrator = _get_orchestrator(hass)

    try:
        suggestion = await orchestrator.async_suggest(
            entry_id,
            agent_id=agent_id,
        )
    except Exception as exc:
        agent_error_cls = _get_agent_error_type()
        if agent_error_cls is not None and isinstance(exc, agent_error_cls):
            code = getattr(exc, "code", ERR_AGENT_ERROR)
            connection.send_error(msg_id, code, str(exc))
            return

        connection.send_error(msg_id, ERR_AGENT_ERROR, str(exc))
        return

    connection.send_result(msg_id, {"suggestion": suggestion})


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_UNDO,
        v.Required("entry_id"): str,
    }
)
@_async_response
async def ws_undo(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/undo`` to step back one revision."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    if runtime.lock.locked():
        connection.send_error(
            msg_id,
            ERR_BUSY,
            "Cannot undo while a prompt operation is executing.",
        )
        return

    try:
        await runtime.store.async_undo()
    except NothingToUndoError as exc:
        connection.send_error(msg_id, ERR_NOTHING_TO_UNDO, str(exc))
        return

    state = runtime.build_dashboard_state(busy_override=False)
    _broadcast_revision_change(runtime, state)
    connection.send_result(msg_id, {"state": state})


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_REDO,
        v.Required("entry_id"): str,
    }
)
@_async_response
async def ws_redo(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/redo`` to step forward one revision."""
    msg_id = msg["id"]
    entry_id = msg.get("entry_id")
    runtime = _get_runtime(hass, entry_id) if isinstance(entry_id, str) else None
    if runtime is None:
        connection.send_error(
            msg_id,
            ERR_NOT_FOUND,
            f"Genie Dashboard entry '{entry_id}' not found.",
        )
        return

    if runtime.lock.locked():
        connection.send_error(
            msg_id,
            ERR_BUSY,
            "Cannot redo while a prompt operation is executing.",
        )
        return

    try:
        await runtime.store.async_redo()
    except NothingToRedoError as exc:
        connection.send_error(msg_id, ERR_NOTHING_TO_REDO, str(exc))
        return

    state = runtime.build_dashboard_state(busy_override=False)
    _broadcast_revision_change(runtime, state)
    connection.send_result(msg_id, {"state": state})


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_LIST_AGENTS,
    }
)
@_async_response
async def ws_list_agents(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Handle ``genie_dashboard/list_agents`` to list available conversation agents."""
    agents = _discover_agents(hass)
    connection.send_result(msg["id"], {"agents": agents})
