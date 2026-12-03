"""Unit tests for Genie Dashboard config flow, options flow, and integration lifecycle."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

import custom_components.genie_dashboard as genie_dashboard
from custom_components.genie_dashboard.config_flow import (
    GenieDashboardConfigFlow,
    GenieDashboardOptionsFlow,
    is_valid_url_path,
    slugify_url_path,
)
from custom_components.genie_dashboard.const import (
    CONF_DEFAULT_AGENT_ID,
    CONF_ICON,
    CONF_TITLE,
    CONF_URL_PATH,
    DATA_ENTRIES,
    DATA_STATIC_REGISTERED,
    DATA_WS_REGISTERED,
    DEFAULT_ICON,
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_MODULE_URL,
    PANEL_STATIC_URL_PATH,
    RESERVED_URL_PATHS,
    GenieEntryRuntime,
)


def _make_entry(
    entry_id: str = "entry-1",
    *,
    title: str = "Living Room",
    icon: str = DEFAULT_ICON,
    url_path: str = "living-room",
    default_agent_id: str | None = None,
    options: dict[str, Any] | None = None,
) -> MagicMock:
    """Create a lightweight ConfigEntry mock."""
    entry = MagicMock(name=f"ConfigEntry({entry_id})")
    entry.entry_id = entry_id
    entry.title = title
    entry.data = {
        CONF_TITLE: title,
        CONF_ICON: icon,
        CONF_URL_PATH: url_path,
        CONF_DEFAULT_AGENT_ID: default_agent_id,
    }
    entry.options = dict(options or {})
    entry.update_listeners = []

    def _add_update_listener(listener: Any) -> Any:
        entry.update_listeners.append(listener)

        def _unsub() -> None:
            if listener in entry.update_listeners:
                entry.update_listeners.remove(listener)

        return _unsub

    entry.add_update_listener = MagicMock(side_effect=_add_update_listener)
    entry.async_on_unload = MagicMock()
    return entry


# ---------------------------------------------------------------------------
# Slug helper tests
# ---------------------------------------------------------------------------


class TestUrlPathHelpers:
    """Tests for slugify_url_path and is_valid_url_path."""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("Living Room", "living-room"),
            ("  My   Kitchen!!  ", "my-kitchen"),
            ("Genie_Dashboard 2", "genie_dashboard-2"),
            ("---Hello---World___", "hello-world"),
            ("UPPER-CASE", "upper-case"),
            ("a/b/c?x=1", "a-b-c-x-1"),
            ("!!!", ""),
            ("", ""),
        ],
    )
    def test_slugify_url_path(self, raw: str, expected: str) -> None:
        assert slugify_url_path(raw) == expected

    @pytest.mark.parametrize(
        "slug",
        [
            "genie-living-room",
            "kitchen",
            "room_1",
            "a",
            "0-dashboard",
            "my_genie-2",
        ],
    )
    def test_is_valid_url_path_accepts_valid_slugs(self, slug: str) -> None:
        assert is_valid_url_path(slug) is True

    @pytest.mark.parametrize(
        "slug",
        [
            "",
            "-starts-with-hyphen",
            "_starts-with-underscore",
            "HasUppercase",
            "has spaces",
            "has/slash",
            "has.dot",
            "special!char",
        ],
    )
    def test_is_valid_url_path_rejects_invalid_slugs(self, slug: str) -> None:
        assert is_valid_url_path(slug) is False

    @pytest.mark.parametrize("reserved", sorted(RESERVED_URL_PATHS))
    def test_is_valid_url_path_rejects_reserved_paths(self, reserved: str) -> None:
        assert is_valid_url_path(reserved) is False


# ---------------------------------------------------------------------------
# ConfigFlow tests
# ---------------------------------------------------------------------------


class TestGenieDashboardConfigFlow:
    """Tests for GenieDashboardConfigFlow."""

    async def test_step_user_shows_form_when_input_is_none(self) -> None:
        flow = GenieDashboardConfigFlow()
        result = await flow.async_step_user(None)

        assert result["type"] == "form"
        assert result["step_id"] == "user"
        assert result["errors"] == {}
        assert result["data_schema"] is not None

    async def test_step_user_creates_entry_with_explicit_values(self) -> None:
        flow = GenieDashboardConfigFlow()
        set_unique_id = AsyncMock()
        abort_if_configured = MagicMock()
        flow.async_set_unique_id = set_unique_id  # type: ignore[method-assign]
        flow._abort_if_unique_id_configured = abort_if_configured  # type: ignore[method-assign]

        result = await flow.async_step_user(
            {
                CONF_TITLE: "  Living Room  ",
                CONF_ICON: "mdi:sofa",
                CONF_URL_PATH: "  Genie-Living-Room ",
                CONF_DEFAULT_AGENT_ID: "conversation.openai",
            }
        )

        assert result["type"] == "create_entry"
        assert result["title"] == "Living Room"
        assert result["data"] == {
            CONF_TITLE: "Living Room",
            CONF_ICON: "mdi:sofa",
            CONF_URL_PATH: "genie-living-room",
            CONF_DEFAULT_AGENT_ID: "conversation.openai",
        }
        set_unique_id.assert_awaited_once_with("genie-living-room")
        abort_if_configured.assert_called_once()

    async def test_step_user_auto_derives_url_path_and_default_icon(self) -> None:
        flow = GenieDashboardConfigFlow()
        result = await flow.async_step_user(
            {
                CONF_TITLE: "Main Floor Overview!",
                CONF_ICON: "",
                CONF_URL_PATH: "",
                CONF_DEFAULT_AGENT_ID: "   ",
            }
        )

        assert result["type"] == "create_entry"
        assert result["title"] == "Main Floor Overview!"
        assert result["data"] == {
            CONF_TITLE: "Main Floor Overview!",
            CONF_ICON: DEFAULT_ICON,
            CONF_URL_PATH: "main-floor-overview",
            CONF_DEFAULT_AGENT_ID: None,
        }

    async def test_step_user_omitted_optional_fields(self) -> None:
        flow = GenieDashboardConfigFlow()
        result = await flow.async_step_user({CONF_TITLE: "Office"})

        assert result["type"] == "create_entry"
        assert result["data"] == {
            CONF_TITLE: "Office",
            CONF_ICON: DEFAULT_ICON,
            CONF_URL_PATH: "office",
            CONF_DEFAULT_AGENT_ID: None,
        }

    @pytest.mark.parametrize("bad_path", ["bad path!", "config", "lovelace", "-leading"])
    async def test_step_user_rejects_invalid_or_reserved_url_path(
        self, bad_path: str
    ) -> None:
        flow = GenieDashboardConfigFlow()
        result = await flow.async_step_user(
            {
                CONF_TITLE: "Test",
                CONF_URL_PATH: bad_path,
            }
        )

        assert result["type"] == "form"
        assert result["step_id"] == "user"
        assert result["errors"] == {CONF_URL_PATH: "invalid_url_path"}

    async def test_step_user_rejects_duplicate_url_path(self) -> None:
        flow = GenieDashboardConfigFlow()
        existing = SimpleNamespace(data={CONF_URL_PATH: "living-room"})
        flow._async_current_entries = MagicMock(return_value=[existing])  # type: ignore[method-assign]

        result = await flow.async_step_user(
            {
                CONF_TITLE: "Living Room",
                CONF_URL_PATH: "living-room",
            }
        )

        assert result["type"] == "form"
        assert result["step_id"] == "user"
        assert result["errors"] == {CONF_URL_PATH: "url_path_exists"}

    def test_async_get_options_flow_returns_options_flow(self) -> None:
        entry = _make_entry()
        options_flow = GenieDashboardConfigFlow.async_get_options_flow(entry)
        assert isinstance(options_flow, GenieDashboardOptionsFlow)


# ---------------------------------------------------------------------------
# OptionsFlow tests
# ---------------------------------------------------------------------------


class TestGenieDashboardOptionsFlow:
    """Tests for GenieDashboardOptionsFlow."""

    async def test_step_init_shows_form_with_effective_values(self) -> None:
        entry = _make_entry(
            title="Living Room",
            icon="mdi:sofa",
            default_agent_id="conversation.home_assistant",
            options={CONF_TITLE: "Family Room"},
        )
        flow = GenieDashboardOptionsFlow(entry)

        result = await flow.async_step_init(None)

        assert result["type"] == "form"
        assert result["step_id"] == "init"
        assert result["errors"] == {}
        schema = result["data_schema"]
        if isinstance(schema, dict):
            assert schema[CONF_TITLE]["default"] == "Family Room"
            assert schema[CONF_ICON]["default"] == "mdi:sofa"
            assert schema[CONF_DEFAULT_AGENT_ID]["default"] == "conversation.home_assistant"

    async def test_step_init_updates_options(self) -> None:
        entry = _make_entry(title="Living Room", icon="mdi:sofa")
        flow = GenieDashboardOptionsFlow(entry)

        result = await flow.async_step_init(
            {
                CONF_TITLE: "  Media Room ",
                CONF_ICON: "mdi:television",
                CONF_DEFAULT_AGENT_ID: "conversation.claude",
            }
        )

        assert result["type"] == "create_entry"
        assert result["title"] == ""
        assert result["data"] == {
            CONF_TITLE: "Media Room",
            CONF_ICON: "mdi:television",
            CONF_DEFAULT_AGENT_ID: "conversation.claude",
        }

    async def test_step_init_normalizes_blank_icon_and_agent_id(self) -> None:
        entry = _make_entry(
            title="Office",
            icon="mdi:desk",
            default_agent_id="conversation.old",
        )
        flow = GenieDashboardOptionsFlow(entry)

        result = await flow.async_step_init(
            {
                CONF_TITLE: "Office",
                CONF_ICON: "  ",
                CONF_DEFAULT_AGENT_ID: "",
            }
        )

        assert result["type"] == "create_entry"
        assert result["data"] == {
            CONF_TITLE: "Office",
            CONF_ICON: DEFAULT_ICON,
            CONF_DEFAULT_AGENT_ID: None,
        }


# ---------------------------------------------------------------------------
# Integration lifecycle tests (__init__.py)
# ---------------------------------------------------------------------------


class TestIntegrationLifecycle:
    """Tests for async_setup, async_setup_entry, update listener, and async_unload_entry."""

    @pytest.fixture
    def lifecycle_env(
        self, mock_hass: MagicMock, monkeypatch: pytest.MonkeyPatch
    ) -> dict[str, Any]:
        """Patch frontend, websocket_api, and DashboardStore for isolated lifecycle tests."""
        mock_hass.http = MagicMock(name="http")
        mock_hass.http.async_register_static_paths = AsyncMock()

        mock_frontend = MagicMock(name="frontend")
        mock_frontend.async_register_built_in_panel = MagicMock()
        mock_frontend.async_remove_panel = MagicMock()
        monkeypatch.setattr(genie_dashboard, "frontend", mock_frontend)

        mock_ws_register = MagicMock(name="async_register_websocket_commands")
        monkeypatch.setattr(
            genie_dashboard.websocket_api,
            "async_register_websocket_commands",
            mock_ws_register,
        )

        created_stores: list[MagicMock] = []

        def _store_factory(hass: Any, entry_id: str) -> MagicMock:
            store = MagicMock(name=f"DashboardStore({entry_id})")
            store.hass = hass
            store.entry_id = entry_id
            store.async_load = AsyncMock()
            created_stores.append(store)
            return store

        monkeypatch.setattr(genie_dashboard, "DashboardStore", _store_factory)

        return {
            "hass": mock_hass,
            "frontend": mock_frontend,
            "ws_register": mock_ws_register,
            "stores": created_stores,
        }

    async def test_async_setup_is_idempotent(
        self, lifecycle_env: dict[str, Any]
    ) -> None:
        hass = lifecycle_env["hass"]
        ws_register = lifecycle_env["ws_register"]

        assert await genie_dashboard.async_setup(hass, {}) is True
        assert await genie_dashboard.async_setup(hass, {}) is True

        assert hass.data[DOMAIN][DATA_STATIC_REGISTERED] is True
        assert hass.data[DOMAIN][DATA_WS_REGISTERED] is True
        hass.http.async_register_static_paths.assert_awaited_once()
        ws_register.assert_called_once_with(hass)

        static_configs = hass.http.async_register_static_paths.call_args.args[0]
        assert len(static_configs) == 1
        entry_cfg = static_configs[0]
        if isinstance(entry_cfg, dict):
            assert entry_cfg["url_path"] == PANEL_STATIC_URL_PATH
            assert entry_cfg["path"].endswith("www")
        else:
            assert entry_cfg.url_path == PANEL_STATIC_URL_PATH
            assert entry_cfg.path.endswith("www")

    async def test_async_setup_entry_registers_panel_and_runtime(
        self, lifecycle_env: dict[str, Any]
    ) -> None:
        hass = lifecycle_env["hass"]
        mock_frontend = lifecycle_env["frontend"]
        ws_register = lifecycle_env["ws_register"]
        stores = lifecycle_env["stores"]

        entry1 = _make_entry(
            "entry-1",
            title="Living Room",
            icon="mdi:sofa",
            url_path="genie-living-room",
        )
        entry2 = _make_entry(
            "entry-2",
            title="Kitchen",
            icon="mdi:silverware-fork-knife",
            url_path="genie-kitchen",
        )

        assert await genie_dashboard.async_setup_entry(hass, entry1) is True
        assert await genie_dashboard.async_setup_entry(hass, entry2) is True

        # One-time registrations happen only once across multiple entries
        hass.http.async_register_static_paths.assert_awaited_once()
        ws_register.assert_called_once_with(hass)

        # Each entry gets its own loaded store and runtime
        assert len(stores) == 2
        stores[0].async_load.assert_awaited_once()
        stores[1].async_load.assert_awaited_once()

        entries_map = hass.data[DOMAIN][DATA_ENTRIES]
        assert set(entries_map.keys()) == {"entry-1", "entry-2"}
        assert isinstance(entries_map["entry-1"], GenieEntryRuntime)
        assert entries_map["entry-1"].store is stores[0]
        assert entries_map["entry-2"].store is stores[1]

        # Panel registered with exact _panel_custom contract
        assert mock_frontend.async_register_built_in_panel.call_count == 2
        first_call = mock_frontend.async_register_built_in_panel.call_args_list[0]
        assert first_call.args == (hass,)
        assert first_call.kwargs == {
            "component_name": "custom",
            "sidebar_title": "Living Room",
            "sidebar_icon": "mdi:sofa",
            "frontend_url_path": "genie-living-room",
            "config": {
                "_panel_custom": {
                    "name": PANEL_COMPONENT_NAME,
                    "module_url": PANEL_MODULE_URL,
                    "embed_iframe": False,
                },
                "entry_id": "entry-1",
                "title": "Living Room",
            },
            "require_admin": False,
        }

        # Update listener attached
        entry1.add_update_listener.assert_called_once()
        entry1.async_on_unload.assert_called_once()

    async def test_options_update_listener_reregisters_panel(
        self, lifecycle_env: dict[str, Any]
    ) -> None:
        hass = lifecycle_env["hass"]
        mock_frontend = lifecycle_env["frontend"]

        entry = _make_entry(
            "entry-1",
            title="Living Room",
            icon="mdi:sofa",
            url_path="genie-living-room",
        )
        await genie_dashboard.async_setup_entry(hass, entry)
        mock_frontend.async_register_built_in_panel.reset_mock()

        # Simulate options update
        entry.options = {
            CONF_TITLE: "Family Room",
            CONF_ICON: "mdi:home-heart",
        }
        listener = entry.update_listeners[0]
        await listener(hass, entry)

        mock_frontend.async_remove_panel.assert_called_once_with(
            hass, "genie-living-room"
        )
        mock_frontend.async_register_built_in_panel.assert_called_once_with(
            hass,
            component_name="custom",
            sidebar_title="Family Room",
            sidebar_icon="mdi:home-heart",
            frontend_url_path="genie-living-room",
            config={
                "_panel_custom": {
                    "name": PANEL_COMPONENT_NAME,
                    "module_url": PANEL_MODULE_URL,
                    "embed_iframe": False,
                },
                "entry_id": "entry-1",
                "title": "Family Room",
            },
            require_admin=False,
        )

    async def test_async_unload_entry_removes_panel_and_cleans_runtime(
        self, lifecycle_env: dict[str, Any]
    ) -> None:
        hass = lifecycle_env["hass"]
        mock_frontend = lifecycle_env["frontend"]

        entry = _make_entry(
            "entry-1",
            title="Living Room",
            url_path="genie-living-room",
        )
        await genie_dashboard.async_setup_entry(hass, entry)

        runtime: GenieEntryRuntime = hass.data[DOMAIN][DATA_ENTRIES]["entry-1"]
        subscriber = MagicMock()
        runtime.subscribers.add(subscriber)
        assert len(runtime.subscribers) == 1

        assert await genie_dashboard.async_unload_entry(hass, entry) is True

        mock_frontend.async_remove_panel.assert_called_once_with(
            hass, "genie-living-room"
        )
        assert "entry-1" not in hass.data[DOMAIN][DATA_ENTRIES]
        assert len(runtime.subscribers) == 0

    async def test_async_setup_handles_missing_http_gracefully(
        self, lifecycle_env: dict[str, Any]
    ) -> None:
        hass = lifecycle_env["hass"]
        hass.http = None

        assert await genie_dashboard.async_setup(hass, {}) is True
        assert hass.data[DOMAIN][DATA_STATIC_REGISTERED] is False
        assert hass.data[DOMAIN][DATA_WS_REGISTERED] is True
