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
    DATA_CARD_CATALOG,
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
    WS_SYNC_CARD_CATALOG,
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
BUILTIN_AGENT_IDS: frozenset[str] = frozenset({BUILTIN_AGENT_ID, "homeassistant"})
AI_TASK_FEATURE_GENERATE_DATA = 1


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


def _get_entity_config_entry_map(hass: Any) -> tuple[dict[str, str], set[str]]:
    """Return ``(entity_id -> config_entry_id, config_entry_ids with conversation entities)``."""
    entity_to_entry: dict[str, str] = {}
    conversation_entry_ids: set[str] = set()
    try:
        from homeassistant.helpers import entity_registry as er

        registry = er.async_get(hass)
    except Exception:
        registry = None

    entities = getattr(registry, "entities", None)
    if entities is None:
        return entity_to_entry, conversation_entry_ids

    entries_iter = entities.values() if callable(getattr(entities, "values", None)) else entities
    try:
        for reg_entry in entries_iter:
            entity_id = getattr(reg_entry, "entity_id", None)
            config_entry_id = getattr(reg_entry, "config_entry_id", None)
            if not isinstance(entity_id, str) or not isinstance(config_entry_id, str) or not config_entry_id:
                continue
            if entity_id.startswith(("conversation.", "ai_task.")):
                entity_to_entry[entity_id] = config_entry_id
                if entity_id.startswith("conversation.") and entity_id not in BUILTIN_AGENT_IDS:
                    conversation_entry_ids.add(config_entry_id)
    except Exception:
        pass

    return entity_to_entry, conversation_entry_ids


def _get_states_for_domain(hass: Any, domain: str) -> list[Any]:
    """Return state objects matching ``domain`` from ``hass.states``."""
    states_registry = getattr(hass, "states", None)
    async_all = getattr(states_registry, "async_all", None)
    if not callable(async_all):
        return []

    raw_states: Any = []
    try:
        raw_states = async_all(domain)
    except TypeError:
        try:
            raw_states = async_all()
        except Exception:
            return []
    except Exception:
        return []

    if not raw_states:
        return []

    prefix = f"{domain}."
    return [
        state
        for state in raw_states
        if isinstance(getattr(state, "entity_id", None), str)
        and state.entity_id.startswith(prefix)
    ]


def _get_preferred_pipeline_agent_id(hass: Any) -> str | None:
    """Return the conversation engine ID of HA's preferred Assist pipeline if available."""
    try:
        from homeassistant.components import assist_pipeline

        get_pipeline = getattr(assist_pipeline, "async_get_pipeline", None)
        if callable(get_pipeline):
            pipeline = get_pipeline(hass)
            engine = getattr(pipeline, "conversation_engine", None)
            if isinstance(engine, str) and engine:
                return engine
    except Exception:
        pass
    return None


def _discover_agents(hass: Any) -> list[dict[str, Any]]:
    """Discover available Home Assistant LLM agents across all mechanisms, deduplicated.

    Discovery order and deduplication:
    1. Modern ``conversation.*`` entities (excluding HA's non-LLM built-in
       ``conversation.home_assistant`` intent parser).
    2. Legacy ``AgentManager`` agents whose IDs are not already covered by a
       ``conversation.*`` entity's ``config_entry_id`` (avoids listing raw
       config entry IDs alongside their entities).
    3. ``ai_task.*`` entities supporting ``GENERATE_DATA`` whose
       ``config_entry_id`` is not already covered by a ``conversation.*`` entity.
    4. Fallback to ``conversation.home_assistant`` only if no LLM agents exist.
    """
    agents_by_id: dict[str, dict[str, Any]] = {}
    entity_to_entry, covered_entry_ids = _get_entity_config_entry_map(hass)
    default_agent_id: str | None = _get_preferred_pipeline_agent_id(hass)

    # 1. Modern conversation.* entities (excluding built-in non-LLM intent matcher).
    for state in _get_states_for_domain(hass, "conversation"):
        entity_id = state.entity_id
        if entity_id in BUILTIN_AGENT_IDS:
            continue
        attrs = getattr(state, "attributes", None)
        friendly_name = (
            attrs.get("friendly_name")
            if isinstance(attrs, dict)
            else None
        )
        name = str(friendly_name) if friendly_name else entity_id
        agents_by_id[entity_id] = {
            "agent_id": entity_id,
            "name": name,
            "is_default": False,
        }
        entry_id = entity_to_entry.get(entity_id)
        if entry_id:
            covered_entry_ids.add(entry_id)

    # 2. Legacy conversation.AgentManager agents (skip config entries already
    #    represented by conversation.* entities and skip built-in HA intent parser).
    try:
        from homeassistant.components import conversation as ha_conversation
    except ImportError:
        ha_conversation = None

    if ha_conversation is not None:
        try:
            get_manager = getattr(ha_conversation, "get_agent_manager", None)
            if callable(get_manager):
                manager = get_manager(hass)
                if manager is not None:
                    mgr_default = getattr(manager, "default_agent", None)
                    if (
                        default_agent_id is None
                        and isinstance(mgr_default, str)
                        and mgr_default
                        and mgr_default not in BUILTIN_AGENT_IDS
                    ):
                        default_agent_id = mgr_default
                    get_agents = getattr(manager, "async_get_agent_info", None)
                    if callable(get_agents):
                        infos = get_agents()
                        if isinstance(infos, (list, tuple, set)):
                            for info in infos:
                                info_id = getattr(info, "id", None)
                                info_name = getattr(info, "name", None)
                                if not isinstance(info_id, str) or not info_id:
                                    continue
                                if info_id in BUILTIN_AGENT_IDS:
                                    continue
                                if info_id in agents_by_id or info_id in covered_entry_ids:
                                    continue
                                agents_by_id[info_id] = {
                                    "agent_id": info_id,
                                    "name": str(info_name) if info_name else info_id,
                                    "is_default": False,
                                }
                                covered_entry_ids.add(info_id)
        except Exception:
            pass

    # 3. ai_task.* entities whose integration is not already represented by a
    #    conversation agent.
    for state in _get_states_for_domain(hass, "ai_task"):
        entity_id = state.entity_id
        if entity_id in agents_by_id:
            continue
        entry_id = entity_to_entry.get(entity_id)
        if entry_id and entry_id in covered_entry_ids:
            continue
        attrs = getattr(state, "attributes", None)
        supported_features = (
            attrs.get("supported_features") if isinstance(attrs, dict) else None
        )
        if (
            isinstance(supported_features, int)
            and not isinstance(supported_features, bool)
            and (supported_features & AI_TASK_FEATURE_GENERATE_DATA) == 0
        ):
            continue
        friendly_name = (
            attrs.get("friendly_name")
            if isinstance(attrs, dict)
            else None
        )
        name = str(friendly_name) if friendly_name else entity_id
        agents_by_id[entity_id] = {
            "agent_id": entity_id,
            "name": name,
            "is_default": False,
        }

    # 4. Fallback to built-in Home Assistant agent only if no LLM agents exist.
    if not agents_by_id:
        agents_by_id[BUILTIN_AGENT_ID] = {
            "agent_id": BUILTIN_AGENT_ID,
            "name": BUILTIN_AGENT_NAME,
            "is_default": True,
        }
        default_agent_id = BUILTIN_AGENT_ID

    if default_agent_id is None or default_agent_id not in agents_by_id:
        default_agent_id = next(iter(agents_by_id))

    return [
        {
            "agent_id": agent_id,
            "name": agent_info["name"],
            "is_default": agent_id == default_agent_id,
        }
        for agent_id, agent_info in agents_by_id.items()
    ]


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
        ws_sync_card_catalog,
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


@_websocket_command(
    lambda v: {
        v.Required("type"): WS_SYNC_CARD_CATALOG,
        v.Required("cards"): list,
    }
)
@_async_response
async def ws_sync_card_catalog(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Store the live frontend custom card catalog refreshed on panel load."""
    raw_cards = msg.get("cards")
    cleaned: list[dict[str, Any]] = []
    if isinstance(raw_cards, list):
        for item in raw_cards[:150]:
            if not isinstance(item, dict):
                continue
            card_type = item.get("card_type")
            if not isinstance(card_type, str) or not card_type.strip():
                continue
            entry: dict[str, Any] = {"card_type": card_type.strip()}
            if isinstance(item.get("name"), str) and item["name"].strip():
                entry["name"] = item["name"].strip()[:120]
            if isinstance(item.get("description"), str) and item["description"].strip():
                entry["description"] = item["description"].strip()[:240]
            if isinstance(item.get("stub_config"), dict):
                entry["stub_config"] = item["stub_config"]
            if isinstance(item.get("form_keys"), list):
                keys = [
                    k.strip()
                    for k in item["form_keys"][:15]
                    if isinstance(k, str) and k.strip()
                ]
                if keys:
                    entry["form_keys"] = keys
            cleaned.append(entry)

    hass.data.setdefault(DOMAIN, {})[DATA_CARD_CATALOG] = cleaned
    connection.send_result(msg["id"], {"count": len(cleaned)})
