"""The Genie Dashboard integration for Home Assistant.

See ``docs/ARCHITECTURE.md`` for the full component and data-flow design.
"""

from __future__ import annotations

import inspect
from pathlib import Path
from typing import TYPE_CHECKING, Any

from . import websocket_api
from .const import (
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
    GenieEntryRuntime,
    get_entry_config,
)
from .storage import DashboardStore

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

try:
    from homeassistant.components import frontend
except ImportError:  # pragma: no cover - allows importing without HA installed
    frontend = None  # type: ignore[assignment]

try:
    from homeassistant.components.http import StaticPathConfig
except ImportError:  # pragma: no cover - allows importing without HA installed
    StaticPathConfig = None  # type: ignore[assignment]


def _ensure_domain_data(hass: Any) -> dict[str, Any]:
    """Ensure ``hass.data[DOMAIN]`` exists with all expected registry keys."""
    domain_data = hass.data.setdefault(
        DOMAIN,
        {
            DATA_ENTRIES: {},
            DATA_STATIC_REGISTERED: False,
            DATA_WS_REGISTERED: False,
        },
    )
    domain_data.setdefault(DATA_ENTRIES, {})
    domain_data.setdefault(DATA_STATIC_REGISTERED, False)
    domain_data.setdefault(DATA_WS_REGISTERED, False)
    return domain_data


async def _async_register_static_path(hass: Any) -> None:
    """Register the static asset directory for the frontend panel bundle once."""
    domain_data = _ensure_domain_data(hass)
    if domain_data.get(DATA_STATIC_REGISTERED):
        return

    http = getattr(hass, "http", None)
    if http is None or not hasattr(http, "async_register_static_paths"):
        return

    www_dir = str(Path(__file__).parent / "www")
    if StaticPathConfig is not None:
        static_entry: Any = StaticPathConfig(
            PANEL_STATIC_URL_PATH, www_dir, cache_headers=False
        )
    else:
        static_entry = {
            "url_path": PANEL_STATIC_URL_PATH,
            "path": www_dir,
            "cache_headers": False,
        }

    result = http.async_register_static_paths([static_entry])
    if inspect.isawaitable(result):
        await result

    domain_data[DATA_STATIC_REGISTERED] = True


def _register_ws_commands(hass: Any) -> None:
    """Register all Genie Dashboard WebSocket commands once per HA runtime."""
    domain_data = _ensure_domain_data(hass)
    if domain_data.get(DATA_WS_REGISTERED):
        return

    websocket_api.async_register_websocket_commands(hass)
    domain_data[DATA_WS_REGISTERED] = True


def _register_panel(hass: Any, entry: Any, *, update: bool = False) -> None:
    """Register the Genie Dashboard custom sidebar panel for ``entry``."""
    if frontend is None:
        return

    cfg = get_entry_config(entry)
    title = cfg.get(CONF_TITLE) or getattr(entry, "title", "Genie Dashboard")
    icon = cfg.get(CONF_ICON) or DEFAULT_ICON
    url_path = cfg.get(CONF_URL_PATH, "")

    kwargs: dict[str, Any] = {
        "component_name": "custom",
        "sidebar_title": title,
        "sidebar_icon": icon,
        "frontend_url_path": url_path,
        "config": {
            "_panel_custom": {
                "name": PANEL_COMPONENT_NAME,
                "module_url": PANEL_MODULE_URL,
                "embed_iframe": False,
            },
            "entry_id": entry.entry_id,
            "title": title,
        },
        "require_admin": False,
    }
    if update:
        kwargs["update"] = True

    frontend.async_register_built_in_panel(hass, **kwargs)


async def _async_update_listener(hass: Any, entry: Any) -> None:
    """Re-register the sidebar panel when config entry options change."""
    cfg = get_entry_config(entry)
    url_path = cfg.get(CONF_URL_PATH, "")
    if frontend is not None and url_path:
        frontend.async_remove_panel(hass, url_path)
    _register_panel(hass, entry)


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Set up the Genie Dashboard integration.

    Per ``docs/ARCHITECTURE.md``, domain-level setup is responsible for:
    - Initializing ``hass.data[DOMAIN]`` registries (stores, subscribers, flags).
    - Registering the static asset path (``PANEL_STATIC_URL_PATH``) once so the
      Lit panel bundle (``PANEL_MODULE_URL``) is served by Home Assistant's HTTP
      component.
    - Registering all WebSocket API commands once via
      ``websocket_api.async_register_websocket_commands(hass)``.
    """
    _ensure_domain_data(hass)
    await _async_register_static_path(hass)
    _register_ws_commands(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a Genie Dashboard config entry.

    Per ``docs/ARCHITECTURE.md``, per-entry setup is responsible for:
    - Ensuring one-time static path and WebSocket command registration.
    - Instantiating and loading a per-entry ``DashboardStore`` backed by
      ``.storage/genie_dashboard.<entry_id>``.
    - Registering the sidebar panel via ``frontend.async_register_built_in_panel``
      using the configured ``title``, ``icon``, and ``url_path``.
    - Attaching an update listener so options changes refresh panel metadata.
    """
    domain_data = _ensure_domain_data(hass)
    await _async_register_static_path(hass)
    _register_ws_commands(hass)

    store = DashboardStore(hass, entry.entry_id)
    await store.async_load()

    runtime = GenieEntryRuntime(entry=entry, store=store)
    domain_data[DATA_ENTRIES][entry.entry_id] = runtime

    _register_panel(hass, entry)

    if hasattr(entry, "async_on_unload") and hasattr(entry, "add_update_listener"):
        entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Genie Dashboard config entry.

    Per ``docs/ARCHITECTURE.md``, per-entry teardown is responsible for:
    - Removing the sidebar panel via ``frontend.async_remove_panel``.
    - Cleaning up per-entry store references and active WebSocket subscriptions
      from ``hass.data[DOMAIN]``.
    """
    cfg = get_entry_config(entry)
    url_path = cfg.get(CONF_URL_PATH, "")
    if frontend is not None and url_path:
        frontend.async_remove_panel(hass, url_path)

    domain_data = _ensure_domain_data(hass)
    runtime: GenieEntryRuntime | None = domain_data[DATA_ENTRIES].pop(
        entry.entry_id, None
    )
    if runtime is not None:
        runtime.subscribers.clear()

    return True
