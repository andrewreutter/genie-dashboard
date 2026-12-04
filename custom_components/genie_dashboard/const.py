"""Constants and shared runtime types for the Genie Dashboard integration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any, Callable

DOMAIN = "genie_dashboard"

# Storage
STORAGE_VERSION = 1
STORAGE_KEY_PREFIX = "genie_dashboard"
MAX_REVISIONS = 50

# Validation bounds
MAX_CARDS = 100
MAX_NESTING_DEPTH = 10
DEFAULT_LAYOUT: dict[str, Any] = {"type": "masonry"}

# Frontend panel & static assets
PANEL_COMPONENT_NAME = "genie-dashboard-panel"
PANEL_STATIC_URL_PATH = "/genie_dashboard_static"
PANEL_BUNDLE_FILENAME = "genie-dashboard-panel.js"
PANEL_MODULE_URL = f"{PANEL_STATIC_URL_PATH}/{PANEL_BUNDLE_FILENAME}"

# Config entry / options keys
CONF_TITLE = "title"
CONF_ICON = "icon"
CONF_URL_PATH = "url_path"
CONF_DEFAULT_AGENT_ID = "default_agent_id"

DEFAULT_ICON = "mdi:magic-staff"

# Reserved Home Assistant frontend URL paths that cannot be used as dashboard slugs
RESERVED_URL_PATHS: frozenset[str] = frozenset(
    {
        "api",
        "auth",
        "calendar",
        "config",
        "developer-tools",
        "energy",
        "genie_dashboard_static",
        "hacs",
        "history",
        "local",
        "logbook",
        "lovelace",
        "map",
        "media-browser",
        "profile",
        "static",
        "todo",
    }
)

# hass.data[DOMAIN] registry keys
DATA_ENTRIES = "entries"
DATA_STATIC_REGISTERED = "static_registered"
DATA_WS_REGISTERED = "ws_registered"
DATA_ORCHESTRATOR = "orchestrator"
DATA_CARD_CATALOG = "frontend_card_catalog"

# WebSocket API commands
WS_GET = "genie_dashboard/get"
WS_SUBSCRIBE = "genie_dashboard/subscribe"
WS_PROMPT = "genie_dashboard/prompt"
WS_SUGGEST = "genie_dashboard/suggest"
WS_UNDO = "genie_dashboard/undo"
WS_REDO = "genie_dashboard/redo"
WS_LIST_AGENTS = "genie_dashboard/list_agents"
WS_SYNC_CARD_CATALOG = "genie_dashboard/sync_card_catalog"

# Standard WebSocket error codes
ERR_NOT_FOUND = "not_found"
ERR_BUSY = "busy"
ERR_INVALID_PROMPT = "invalid_prompt"
ERR_VALIDATION_FAILED = "validation_failed"
ERR_AGENT_ERROR = "agent_error"
ERR_NOTHING_TO_UNDO = "nothing_to_undo"
ERR_NOTHING_TO_REDO = "nothing_to_redo"

# Live streaming event types
EVENT_STATUS = "status"
EVENT_MESSAGE = "message"
EVENT_CARD_ADDED = "card_added"
EVENT_CARD_UPDATED = "card_updated"
EVENT_CARDS_REPLACED = "cards_replaced"
EVENT_DONE = "done"
EVENT_ERROR = "error"


def get_entry_config(entry: Any) -> dict[str, Any]:
    """Return effective config for a ConfigEntry (options merged over data)."""
    data = dict(getattr(entry, "data", {}) or {})
    options = dict(getattr(entry, "options", {}) or {})
    merged = {**data, **{k: v for k, v in options.items() if v is not None or k == CONF_DEFAULT_AGENT_ID}}
    return merged


@dataclass
class GenieEntryRuntime:
    """Per-ConfigEntry runtime state stored under ``hass.data[DOMAIN][DATA_ENTRIES]``."""

    entry: Any
    store: Any
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    subscribers: set[Callable[[dict[str, Any]], None]] = field(default_factory=set)

    @property
    def is_busy(self) -> bool:
        """Return True while a prompt or suggest operation holds the entry lock."""
        return self.lock.locked()

    def broadcast(self, event: dict[str, Any]) -> None:
        """Broadcast a streaming event to all active subscribers."""
        for callback in list(self.subscribers):
            try:
                callback(event)
            except Exception:
                # Never let a broken subscriber break execution or sibling subscribers.
                self.subscribers.discard(callback)

    def build_dashboard_state(self, *, busy_override: bool | None = None) -> dict[str, Any]:
        """Build the serialized ``DashboardState`` payload defined in docs/ARCHITECTURE.md."""
        cfg = get_entry_config(self.entry)
        snapshot = self.store.get_snapshot()
        return {
            "entry_id": self.entry.entry_id,
            "title": cfg.get(CONF_TITLE, getattr(self.entry, "title", "Genie Dashboard")),
            "icon": cfg.get(CONF_ICON, DEFAULT_ICON),
            "url_path": cfg.get(CONF_URL_PATH, ""),
            "cards": snapshot.cards,
            "layout": snapshot.layout,
            "revision_index": snapshot.current_index,
            "revision_count": len(snapshot.revisions),
            "can_undo": snapshot.can_undo,
            "can_redo": snapshot.can_redo,
            "busy": self.is_busy if busy_override is None else busy_override,
            "last_assistant_message": snapshot.last_assistant_message,
            "default_agent_id": getattr(snapshot, "last_agent_id", None)
            or cfg.get(CONF_DEFAULT_AGENT_ID),
        }
