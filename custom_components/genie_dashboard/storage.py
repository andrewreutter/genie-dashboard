"""Persistent revisioned dashboard storage for Genie Dashboard.

Each config entry persists its revision history to
``.storage/genie_dashboard.<entry_id>`` using Home Assistant's ``Store`` helper
(with a JSON-file / in-memory fallback when Home Assistant is not installed).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any
import uuid

from .const import DEFAULT_LAYOUT, MAX_REVISIONS, STORAGE_KEY_PREFIX, STORAGE_VERSION

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


class NothingToUndoError(Exception):
    """Raised when undo is requested while already at the empty state."""


class NothingToRedoError(Exception):
    """Raised when redo is requested while already at the latest revision."""


def _utc_now_iso() -> str:
    """Return the current UTC timestamp formatted as ISO-8601 ending in ``Z``."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class _FallbackStore:
    """Minimal async Store fallback used when ``homeassistant`` is unavailable.

    Persists JSON to ``<config_dir>/.storage/<key>`` if ``hass.config.path``
    returns a real filesystem path; otherwise stores deep-copied data in memory.
    """

    def __init__(self, hass: Any, version: int, key: str) -> None:
        self.hass = hass
        self.version = version
        self.key = key
        self._memory: dict[str, Any] | None = None
        self._path: Path | None = self._resolve_path(hass, key)

    @staticmethod
    def _resolve_path(hass: Any, key: str) -> Path | None:
        config = getattr(hass, "config", None)
        path_fn = getattr(config, "path", None)
        if not callable(path_fn):
            return None
        try:
            candidate = path_fn(".storage", key)
        except Exception:
            return None
        if isinstance(candidate, (str, os.PathLike)):
            return Path(candidate)
        return None

    async def async_load(self) -> dict[str, Any] | None:
        """Load persisted data from disk or memory."""
        if self._path is not None:
            if not self._path.exists():
                return None
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and "data" in raw and "version" in raw:
                return copy.deepcopy(raw["data"])
            return copy.deepcopy(raw)
        return copy.deepcopy(self._memory)

    async def async_save(self, data: dict[str, Any]) -> None:
        """Persist data to disk or memory."""
        payload = copy.deepcopy(data)
        if self._path is not None:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            envelope = {
                "version": self.version,
                "key": self.key,
                "data": payload,
            }
            self._path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")
            return
        self._memory = payload


def _create_store(hass: Any, entry_id: str) -> Any:
    """Create a Home Assistant ``Store`` or fall back to ``_FallbackStore``."""
    key = f"{STORAGE_KEY_PREFIX}.{entry_id}"
    try:
        from homeassistant.helpers.storage import Store
    except ImportError:
        return _FallbackStore(hass, version=STORAGE_VERSION, key=key)
    return Store(hass, version=STORAGE_VERSION, key=key)


@dataclass(slots=True)
class DashboardRevision:
    """A single immutable snapshot of a Genie Dashboard layout and card set."""

    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    cards: list[dict[str, Any]] = field(default_factory=list)
    layout: dict[str, Any] = field(default_factory=lambda: copy.deepcopy(DEFAULT_LAYOUT))
    prompt: str = ""
    agent_id: str | None = None
    assistant_message: str = ""
    timestamp: str = field(default_factory=_utc_now_iso)

    def __post_init__(self) -> None:
        if not self.id:
            self.id = str(uuid.uuid4())
        if not self.timestamp:
            self.timestamp = _utc_now_iso()
        if not self.layout:
            self.layout = copy.deepcopy(DEFAULT_LAYOUT)
        if self.cards is None:
            self.cards = []
        if self.prompt is None:
            self.prompt = ""
        if self.assistant_message is None:
            self.assistant_message = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize this revision to a JSON-compatible dictionary."""
        return {
            "id": self.id,
            "cards": copy.deepcopy(self.cards),
            "layout": copy.deepcopy(self.layout),
            "prompt": self.prompt,
            "agent_id": self.agent_id,
            "assistant_message": self.assistant_message,
            "timestamp": self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DashboardRevision:
        """Deserialize a ``DashboardRevision`` from a persisted dictionary."""
        raw_cards = data.get("cards")
        cards = copy.deepcopy(raw_cards) if isinstance(raw_cards, list) else []
        raw_layout = data.get("layout")
        layout = (
            copy.deepcopy(raw_layout)
            if isinstance(raw_layout, dict) and raw_layout
            else copy.deepcopy(DEFAULT_LAYOUT)
        )
        raw_prompt = data.get("prompt")
        raw_message = data.get("assistant_message")
        raw_id = data.get("id")
        raw_timestamp = data.get("timestamp")
        return cls(
            id=str(raw_id) if raw_id else "",
            cards=cards,
            layout=layout,
            prompt=str(raw_prompt) if raw_prompt is not None else "",
            agent_id=data.get("agent_id"),
            assistant_message=str(raw_message) if raw_message is not None else "",
            timestamp=str(raw_timestamp) if raw_timestamp else "",
        )


@dataclass(slots=True)
class DashboardState:
    """Serialized state snapshot returned to clients and persisted on disk."""

    entry_id: str
    current_index: int = -1
    revisions: list[DashboardRevision] = field(default_factory=list)
    can_undo: bool = False
    can_redo: bool = False
    last_agent_id: str | None = None

    @property
    def active_revision(self) -> DashboardRevision | None:
        """Return the currently active revision, or ``None`` when empty."""
        if 0 <= self.current_index < len(self.revisions):
            return self.revisions[self.current_index]
        return None

    @property
    def cards(self) -> list[dict[str, Any]]:
        """Return a deep copy of the active revision's cards, or ``[]`` when empty."""
        rev = self.active_revision
        return copy.deepcopy(rev.cards) if rev is not None else []

    @property
    def layout(self) -> dict[str, Any]:
        """Return a deep copy of the active revision's layout, or the default masonry layout."""
        rev = self.active_revision
        return copy.deepcopy(rev.layout) if rev is not None else copy.deepcopy(DEFAULT_LAYOUT)

    @property
    def last_assistant_message(self) -> str | None:
        """Return the active revision's assistant message, or ``None`` when empty."""
        rev = self.active_revision
        if rev is None or not rev.assistant_message:
            return None
        return rev.assistant_message

    @property
    def revision_count(self) -> int:
        """Return the total number of retained revisions."""
        return len(self.revisions)

    def to_storage_dict(self) -> dict[str, Any]:
        """Return the Version 1 persistent storage dictionary."""
        payload: dict[str, Any] = {
            "entry_id": self.entry_id,
            "current_index": self.current_index,
            "revisions": [rev.to_dict() for rev in self.revisions],
        }
        if self.last_agent_id is not None:
            payload["last_agent_id"] = self.last_agent_id
        return payload


class DashboardStore:
    """Manages revisioned dashboard state in ``.storage/genie_dashboard.<entry_id>``.

    Enforces ``MAX_REVISIONS`` history retention and supports undo/redo pointer
    navigation over ``DashboardRevision`` entries.
    """

    def __init__(
        self,
        hass: HomeAssistant | Any,
        entry_id: str,
        *,
        store: Any | None = None,
    ) -> None:
        """Initialize the store for a single dashboard config entry."""
        self.hass = hass
        self.entry_id = entry_id
        self._store = store if store is not None else _create_store(hass, entry_id)
        self._revisions: list[DashboardRevision] = []
        self._current_index: int = -1
        self._last_agent_id: str | None = None
        self._loaded: bool = False

    async def async_load(self) -> DashboardState:
        """Load persisted state from ``.storage/genie_dashboard.<entry_id>``."""
        data = await self._store.async_load()
        if not isinstance(data, dict):
            self._revisions = []
            self._current_index = -1
            self._last_agent_id = None
            self._loaded = True
            return self.get_snapshot()

        raw_revisions = data.get("revisions")
        revisions: list[DashboardRevision] = []
        if isinstance(raw_revisions, list):
            for item in raw_revisions:
                if isinstance(item, dict):
                    revisions.append(DashboardRevision.from_dict(item))

        raw_index = data.get("current_index", -1)
        if not isinstance(raw_index, int) or isinstance(raw_index, bool):
            raw_index = len(revisions) - 1 if revisions else -1

        if len(revisions) > MAX_REVISIONS:
            evicted = len(revisions) - MAX_REVISIONS
            revisions = revisions[-MAX_REVISIONS:]
            raw_index -= evicted

        if not revisions:
            current_index = -1
        else:
            current_index = max(-1, min(raw_index, len(revisions) - 1))

        raw_last_agent = data.get("last_agent_id")
        last_agent_id: str | None = (
            raw_last_agent.strip()
            if isinstance(raw_last_agent, str) and raw_last_agent.strip()
            else None
        )
        if last_agent_id is None:
            for rev in reversed(revisions):
                if isinstance(rev.agent_id, str) and rev.agent_id.strip():
                    last_agent_id = rev.agent_id.strip()
                    break

        self._revisions = revisions
        self._current_index = current_index
        self._last_agent_id = last_agent_id
        self._loaded = True
        return self.get_snapshot()

    async def async_save(self) -> None:
        """Persist the current dashboard state to storage."""
        await self._store.async_save(self.get_snapshot().to_storage_dict())

    async def async_get_state(self) -> DashboardState:
        """Return the current state snapshot, loading from storage on first access."""
        if not self._loaded:
            return await self.async_load()
        return self.get_snapshot()

    def get_snapshot(self) -> DashboardState:
        """Return the current ``DashboardState`` snapshot."""
        revisions_copy = [copy.deepcopy(rev) for rev in self._revisions]
        return DashboardState(
            entry_id=self.entry_id,
            current_index=self._current_index,
            revisions=revisions_copy,
            can_undo=self._current_index >= 0,
            can_redo=self._current_index < len(self._revisions) - 1,
            last_agent_id=self._last_agent_id,
        )

    def set_last_agent_id(self, agent_id: str | None) -> bool:
        """Update the remembered last-used agent ID. Returns True if changed."""
        normalized = (
            agent_id.strip()
            if isinstance(agent_id, str) and agent_id.strip()
            else None
        )
        if normalized is None or normalized == self._last_agent_id:
            return False
        self._last_agent_id = normalized
        return True

    async def async_set_last_agent_id(self, agent_id: str | None) -> DashboardState:
        """Remember the last-used agent ID and persist if it changed."""
        if self.set_last_agent_id(agent_id):
            await self.async_save()
        return self.get_snapshot()

    def push_revision(self, revision: DashboardRevision) -> DashboardState:
        """Append a new revision, truncating any redo branch and capping history."""
        if self._current_index < len(self._revisions) - 1:
            self._revisions = self._revisions[: self._current_index + 1]

        self._revisions.append(copy.deepcopy(revision))

        if len(self._revisions) > MAX_REVISIONS:
            self._revisions = self._revisions[-MAX_REVISIONS:]

        self._current_index = len(self._revisions) - 1
        if isinstance(revision.agent_id, str) and revision.agent_id.strip():
            self._last_agent_id = revision.agent_id.strip()
        return self.get_snapshot()

    async def async_push_revision(
        self,
        cards: list[dict[str, Any]] | None = None,
        layout: dict[str, Any] | None = None,
        *,
        prompt: str = "",
        agent_id: str | None = None,
        assistant_message: str = "",
        revision: DashboardRevision | None = None,
    ) -> DashboardState:
        """Create (if needed), push, and persist a new revision."""
        if revision is None:
            revision = DashboardRevision(
                cards=copy.deepcopy(cards) if cards is not None else [],
                layout=(
                    copy.deepcopy(layout)
                    if layout is not None
                    else copy.deepcopy(DEFAULT_LAYOUT)
                ),
                prompt=prompt,
                agent_id=agent_id,
                assistant_message=assistant_message,
            )
        snapshot = self.push_revision(revision)
        await self.async_save()
        return snapshot

    def undo(self) -> DashboardState:
        """Move the active revision pointer backward by one step if possible."""
        if self._current_index < 0:
            raise NothingToUndoError("Cannot undo: dashboard is already at the empty state.")
        self._current_index -= 1
        return self.get_snapshot()

    async def async_undo(self) -> DashboardState:
        """Undo one revision and persist the updated pointer."""
        snapshot = self.undo()
        await self.async_save()
        return snapshot

    def redo(self) -> DashboardState:
        """Move the active revision pointer forward by one step if possible."""
        if self._current_index >= len(self._revisions) - 1:
            raise NothingToRedoError("Cannot redo: already at the latest revision.")
        self._current_index += 1
        return self.get_snapshot()

    async def async_redo(self) -> DashboardState:
        """Redo one revision and persist the updated pointer."""
        snapshot = self.redo()
        await self.async_save()
        return snapshot
