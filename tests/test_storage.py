"""Unit tests for custom_components.genie_dashboard.storage."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock
import uuid

import pytest

from custom_components.genie_dashboard.const import DEFAULT_LAYOUT, MAX_REVISIONS
from custom_components.genie_dashboard.storage import (
    DashboardRevision,
    DashboardState,
    DashboardStore,
    NothingToRedoError,
    NothingToUndoError,
)


class InMemoryStore:
    """Minimal async store test double that records saves."""

    def __init__(self, initial_data: dict[str, Any] | None = None) -> None:
        self.data: dict[str, Any] | None = copy.deepcopy(initial_data)
        self.load_calls: int = 0
        self.save_calls: int = 0

    async def async_load(self) -> dict[str, Any] | None:
        self.load_calls += 1
        return copy.deepcopy(self.data)

    async def async_save(self, data: dict[str, Any]) -> None:
        self.save_calls += 1
        self.data = copy.deepcopy(data)


def test_dashboard_revision_defaults_and_roundtrip() -> None:
    """DashboardRevision auto-generates UUID4 id, UTC Z timestamp, and default layout."""
    rev = DashboardRevision(
        id="",
        cards=[{"type": "entities", "entities": ["light.living_room"]}],
        layout={},
        prompt="Show living room lights",
        agent_id="conversation.home_assistant",
        assistant_message="Added lights card.",
        timestamp="",
    )

    parsed_uuid = uuid.UUID(rev.id)
    assert parsed_uuid.version == 4
    assert rev.timestamp.endswith("Z")
    assert rev.layout == DEFAULT_LAYOUT

    serialized = rev.to_dict()
    assert serialized == {
        "id": rev.id,
        "cards": [{"type": "entities", "entities": ["light.living_room"]}],
        "layout": {"type": "masonry"},
        "prompt": "Show living room lights",
        "agent_id": "conversation.home_assistant",
        "assistant_message": "Added lights card.",
        "timestamp": rev.timestamp,
    }

    restored = DashboardRevision.from_dict(serialized)
    assert restored == rev

    # Mutating serialized dict does not affect revision
    serialized["cards"][0]["entities"].append("light.kitchen")
    assert rev.cards[0]["entities"] == ["light.living_room"]


@pytest.mark.asyncio
async def test_initial_empty_state(mock_hass: Any) -> None:
    """Loading an empty store initializes current_index=-1 with default empty values."""
    backend = InMemoryStore(initial_data=None)
    store = DashboardStore(mock_hass, "entry_empty", store=backend)

    state = await store.async_load()

    assert isinstance(state, DashboardState)
    assert state.entry_id == "entry_empty"
    assert state.current_index == -1
    assert state.revisions == []
    assert state.revision_count == 0
    assert state.active_revision is None
    assert state.cards == []
    assert state.layout == {"type": "masonry"}
    assert state.can_undo is False
    assert state.can_redo is False
    assert state.last_assistant_message is None
    assert state.to_storage_dict() == {
        "entry_id": "entry_empty",
        "current_index": -1,
        "revisions": [],
    }


@pytest.mark.asyncio
async def test_async_push_revision_persists_and_isolates_copies(mock_hass: Any) -> None:
    """Pushing a revision persists via async_save and deep-copies cards/layout."""
    backend = InMemoryStore()
    backend.async_save = AsyncMock(wraps=backend.async_save)  # type: ignore[method-assign]
    store = DashboardStore(mock_hass, "entry_1", store=backend)

    cards_input = [{"type": "thermostat", "entity": "climate.living_room"}]
    layout_input = {"type": "grid", "columns": 2, "max_columns": 4}

    state = await store.async_push_revision(
        cards_input,
        layout_input,
        prompt="Add thermostat",
        agent_id="conversation.home_assistant",
        assistant_message="Added thermostat card.",
    )

    assert backend.async_save.await_count == 1
    assert state.current_index == 0
    assert state.revision_count == 1
    assert state.can_undo is True
    assert state.can_redo is False
    assert state.cards == [{"type": "thermostat", "entity": "climate.living_room"}]
    assert state.layout == {"type": "grid", "columns": 2, "max_columns": 4}
    assert state.last_assistant_message == "Added thermostat card."

    # Mutate original inputs and returned snapshot properties; stored state must remain intact
    cards_input[0]["entity"] = "climate.mutated"
    layout_input["columns"] = 99
    returned_cards = state.cards
    returned_cards.append({"type": "markdown", "content": "mutated"})
    returned_layout = state.layout
    returned_layout["type"] = "mutated"

    fresh = store.get_snapshot()
    assert fresh.cards == [{"type": "thermostat", "entity": "climate.living_room"}]
    assert fresh.layout == {"type": "grid", "columns": 2, "max_columns": 4}


@pytest.mark.asyncio
async def test_undo_to_empty_state_and_nothing_to_undo_error(mock_hass: Any) -> None:
    """Undo steps back to -1 (empty state) and raises NothingToUndoError thereafter."""
    backend = InMemoryStore()
    store = DashboardStore(mock_hass, "entry_undo", store=backend)

    await store.async_push_revision(
        [{"type": "entities", "title": "First"}],
        {"type": "grid", "columns": 2},
        assistant_message="First revision",
    )
    await store.async_push_revision(
        [{"type": "entities", "title": "Second"}],
        {"type": "grid", "columns": 3},
        assistant_message="Second revision",
    )
    assert backend.save_calls == 2

    state_after_first_undo = await store.async_undo()
    assert backend.save_calls == 3
    assert state_after_first_undo.current_index == 0
    assert state_after_first_undo.cards == [{"type": "entities", "title": "First"}]
    assert state_after_first_undo.layout == {"type": "grid", "columns": 2}
    assert state_after_first_undo.last_assistant_message == "First revision"
    assert state_after_first_undo.can_undo is True
    assert state_after_first_undo.can_redo is True

    state_empty = await store.async_undo()
    assert backend.save_calls == 4
    assert state_empty.current_index == -1
    assert state_empty.active_revision is None
    assert state_empty.cards == []
    assert state_empty.layout == {"type": "masonry"}
    assert state_empty.last_assistant_message is None
    assert state_empty.can_undo is False
    assert state_empty.can_redo is True

    with pytest.raises(NothingToUndoError):
        store.undo()

    with pytest.raises(NothingToUndoError):
        await store.async_undo()

    # Failed undo should not trigger an extra save
    assert backend.save_calls == 4


@pytest.mark.asyncio
async def test_redo_back_up_and_nothing_to_redo_error(mock_hass: Any) -> None:
    """Redo advances through history and raises NothingToRedoError at the tip."""
    backend = InMemoryStore()
    store = DashboardStore(mock_hass, "entry_redo", store=backend)

    # Empty store cannot redo
    with pytest.raises(NothingToRedoError):
        store.redo()

    await store.async_push_revision([{"type": "markdown", "content": "v1"}], assistant_message="v1")
    await store.async_push_revision([{"type": "markdown", "content": "v2"}], assistant_message="v2")

    # Already at tip
    with pytest.raises(NothingToRedoError):
        await store.async_redo()

    await store.async_undo()
    await store.async_undo()
    assert store.get_snapshot().current_index == -1

    s1 = await store.async_redo()
    assert s1.current_index == 0
    assert s1.cards == [{"type": "markdown", "content": "v1"}]
    assert s1.can_undo is True
    assert s1.can_redo is True

    s2 = await store.async_redo()
    assert s2.current_index == 1
    assert s2.cards == [{"type": "markdown", "content": "v2"}]
    assert s2.can_undo is True
    assert s2.can_redo is False

    with pytest.raises(NothingToRedoError):
        await store.async_redo()


def test_push_after_undo_truncates_redo_tail(mock_hass: Any) -> None:
    """Pushing a revision while undone discards the forward redo branch."""
    store = DashboardStore(mock_hass, "entry_branch", store=InMemoryStore())

    for idx in range(3):
        store.push_revision(
            DashboardRevision(
                id=f"rev-{idx}",
                cards=[{"type": "markdown", "content": f"v{idx}"}],
                layout={"type": "masonry"},
                prompt=f"prompt {idx}",
            )
        )

    # Undo back to rev-0 (current_index == 0)
    store.undo()
    store.undo()
    mid = store.get_snapshot()
    assert mid.current_index == 0
    assert mid.can_redo is True

    # Push a new revision -> rev-1 and rev-2 should be truncated
    branched = store.push_revision(
        DashboardRevision(
            id="rev-new",
            cards=[{"type": "markdown", "content": "branched"}],
            layout={"type": "grid", "columns": 2},
            prompt="branch",
        )
    )
    assert [r.id for r in branched.revisions] == ["rev-0", "rev-new"]
    assert branched.current_index == 1
    assert branched.can_undo is True
    assert branched.can_redo is False

    # Undo all the way to -1 and push -> replaces entire history
    store.undo()
    store.undo()
    assert store.get_snapshot().current_index == -1

    fresh = store.push_revision(
        DashboardRevision(
            id="rev-fresh",
            cards=[{"type": "entities", "entities": []}],
            layout={"type": "masonry"},
        )
    )
    assert [r.id for r in fresh.revisions] == ["rev-fresh"]
    assert fresh.current_index == 0
    assert fresh.can_undo is True
    assert fresh.can_redo is False


def test_fifo_eviction_above_max_revisions(mock_hass: Any) -> None:
    """Pushing more than MAX_REVISIONS (50) evicts oldest revisions FIFO."""
    store = DashboardStore(mock_hass, "entry_fifo", store=InMemoryStore())

    total = MAX_REVISIONS + 15  # 65 revisions
    for idx in range(total):
        state = store.push_revision(
            DashboardRevision(
                id=f"rev-{idx}",
                cards=[{"type": "markdown", "content": f"rev {idx}"}],
                layout={"type": "masonry"},
                prompt=f"prompt {idx}",
            )
        )

    assert MAX_REVISIONS == 50
    assert state.revision_count == 50
    assert state.current_index == 49
    assert state.revisions[0].id == "rev-15"
    assert state.revisions[-1].id == f"rev-{total - 1}"
    assert state.can_undo is True
    assert state.can_redo is False


@pytest.mark.asyncio
async def test_reload_persisted_state_roundtrip(mock_hass: Any) -> None:
    """State saved by one DashboardStore instance reloads identically in another."""
    backend = InMemoryStore()
    writer = DashboardStore(mock_hass, "entry_persist", store=backend)

    rev0 = DashboardRevision(
        id="550e8400-e29b-41d4-a716-446655440000",
        cards=[{"type": "entities", "title": "Living Room Lights", "entities": ["light.living_room"]}],
        layout={"type": "grid", "columns": 2, "max_columns": 4},
        prompt="Show living room lights",
        agent_id="conversation.home_assistant",
        assistant_message="Added a Living Room Lights card.",
        timestamp="2026-12-03T06:59:00Z",
    )
    rev1 = DashboardRevision(
        id="660e8400-e29b-41d4-a716-446655440001",
        cards=[
            {"type": "entities", "title": "Living Room Lights", "entities": ["light.living_room"]},
            {"type": "thermostat", "entity": "climate.living_room"},
        ],
        layout={"type": "grid", "columns": 3, "max_columns": 4},
        prompt="Add thermostat",
        agent_id=None,
        assistant_message="Added a thermostat card.",
        timestamp="2026-12-03T07:00:00Z",
    )

    await writer.async_push_revision(revision=rev0)
    await writer.async_push_revision(revision=rev1)
    await writer.async_undo()  # persist pointer at index 0

    reader = DashboardStore(mock_hass, "entry_persist", store=backend)
    loaded = await reader.async_get_state()

    assert backend.load_calls == 1
    assert loaded.entry_id == "entry_persist"
    assert loaded.current_index == 0
    assert loaded.revision_count == 2
    assert loaded.can_undo is True
    assert loaded.can_redo is True
    assert loaded.revisions == [rev0, rev1]
    assert loaded.cards == rev0.cards
    assert loaded.layout == rev0.layout
    assert loaded.last_assistant_message == "Added a Living Room Lights card."

    # Subsequent async_get_state uses cached state without hitting storage again
    cached = await reader.async_get_state()
    assert backend.load_calls == 1
    assert cached.current_index == 0


@pytest.mark.asyncio
async def test_async_load_clamps_out_of_range_current_index(mock_hass: Any) -> None:
    """Out-of-range persisted current_index values are clamped safely on load."""
    rev = DashboardRevision(id="r0", cards=[{"type": "markdown", "content": "hi"}]).to_dict()

    # Too high
    high_store = DashboardStore(
        mock_hass,
        "entry_high",
        store=InMemoryStore({"entry_id": "entry_high", "current_index": 99, "revisions": [rev]}),
    )
    high_state = await high_store.async_load()
    assert high_state.current_index == 0
    assert high_state.can_undo is True
    assert high_state.can_redo is False

    # Too low
    low_store = DashboardStore(
        mock_hass,
        "entry_low",
        store=InMemoryStore({"entry_id": "entry_low", "current_index": -5, "revisions": [rev]}),
    )
    low_state = await low_store.async_load()
    assert low_state.current_index == -1
    assert low_state.can_undo is False
    assert low_state.can_redo is True

    # Non-negative index with empty revisions
    empty_store = DashboardStore(
        mock_hass,
        "entry_empty_bad",
        store=InMemoryStore({"entry_id": "entry_empty_bad", "current_index": 3, "revisions": []}),
    )
    empty_state = await empty_store.async_load()
    assert empty_state.current_index == -1


@pytest.mark.asyncio
async def test_fallback_json_file_persistence(tmp_path: Any) -> None:
    """Fallback store persists to .storage/genie_dashboard.<entry_id> when hass.config.path is real."""
    fake_hass = SimpleNamespace(
        config=SimpleNamespace(path=lambda *parts: str(tmp_path.joinpath(*parts)))
    )

    store1 = DashboardStore(fake_hass, "abc123")
    await store1.async_push_revision(
        [{"type": "entities", "entities": ["light.kitchen"]}],
        {"type": "masonry"},
        prompt="Kitchen lights",
        assistant_message="Added kitchen lights.",
    )

    storage_file = tmp_path / ".storage" / "genie_dashboard.abc123"
    assert storage_file.exists()

    store2 = DashboardStore(fake_hass, "abc123")
    loaded = await store2.async_load()
    assert loaded.current_index == 0
    assert loaded.cards == [{"type": "entities", "entities": ["light.kitchen"]}]
    assert loaded.last_assistant_message == "Added kitchen lights."


@pytest.mark.asyncio
async def test_last_agent_id_persistence_and_undo_survival(mock_hass: Any) -> None:
    """last_agent_id persists across saves, survives undo to empty, and falls back to revision history."""
    backend = InMemoryStore()
    store = DashboardStore(mock_hass, "entry_agent", store=backend)

    # Pushing a revision records last_agent_id
    state = await store.async_push_revision(
        [{"type": "entities", "entities": ["light.kitchen"]}],
        {"type": "masonry"},
        prompt="Show kitchen",
        agent_id="conversation.google_ai_conversation",
        assistant_message="Done.",
    )
    assert state.last_agent_id == "conversation.google_ai_conversation"
    assert backend.data is not None
    assert backend.data["last_agent_id"] == "conversation.google_ai_conversation"

    # Undo to empty state preserves last_agent_id
    undone = await store.async_undo()
    assert undone.current_index == -1
    assert undone.last_agent_id == "conversation.google_ai_conversation"

    # Non-mutating update via async_set_last_agent_id persists new agent
    updated = await store.async_set_last_agent_id("conversation.qwen")
    assert updated.last_agent_id == "conversation.qwen"

    # Reloading from storage restores last_agent_id
    reloaded_store = DashboardStore(mock_hass, "entry_agent", store=backend)
    reloaded = await reloaded_store.async_load()
    assert reloaded.last_agent_id == "conversation.qwen"

    # Legacy storage without top-level last_agent_id falls back to latest revision's agent_id
    legacy_backend = InMemoryStore(
        {
            "entry_id": "entry_legacy",
            "current_index": 0,
            "revisions": [
                DashboardRevision(
                    cards=[],
                    agent_id="conversation.jev",
                    assistant_message="Hi",
                ).to_dict()
            ],
        }
    )
    legacy_store = DashboardStore(mock_hass, "entry_legacy", store=legacy_backend)
    legacy_state = await legacy_store.async_load()
    assert legacy_state.last_agent_id == "conversation.jev"
