"""Config and options flows for the Genie Dashboard integration."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

from .const import (
    CONF_DEFAULT_AGENT_ID,
    CONF_ICON,
    CONF_TITLE,
    CONF_URL_PATH,
    DEFAULT_ICON,
    DOMAIN,
    RESERVED_URL_PATHS,
    get_entry_config,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry, ConfigFlowResult

try:
    import voluptuous as vol
except ImportError:  # pragma: no cover - optional in lightweight unit test envs
    vol = None  # type: ignore[assignment]

try:
    from homeassistant.config_entries import ConfigFlow, OptionsFlow
except ImportError:  # pragma: no cover - allows importing without HA installed

    class ConfigFlow:  # type: ignore[no-redef]
        """Lightweight fallback base class when Home Assistant is not installed."""

        hass: Any = None
        _unique_id: str | None = None

        def __init_subclass__(cls, **kwargs: Any) -> None:
            super().__init_subclass__()

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            errors: dict[str, str] | None = None,
            description_placeholders: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            """Return a flow result dict representing a form step."""
            result: dict[str, Any] = {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
            }
            if description_placeholders is not None:
                result["description_placeholders"] = description_placeholders
            return result

        def async_create_entry(
            self,
            *,
            title: str,
            data: dict[str, Any],
            options: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            """Return a flow result dict representing entry creation."""
            result: dict[str, Any] = {
                "type": "create_entry",
                "title": title,
                "data": data,
            }
            if options is not None:
                result["options"] = options
            return result

        def _async_current_entries(self, include_ignore: bool | None = None) -> list[Any]:
            """Return existing config entries for this domain."""
            return []

        async def async_set_unique_id(
            self, unique_id: str | None = None, *, raise_on_progress: bool = True
        ) -> Any:
            """Set the unique ID for this config flow."""
            self._unique_id = unique_id
            return None

        def _abort_if_unique_id_configured(
            self,
            updates: dict[str, Any] | None = None,
            reload_on_update: bool = True,
        ) -> None:
            """No-op fallback when running outside Home Assistant."""

    class OptionsFlow:  # type: ignore[no-redef]
        """Lightweight fallback base class when Home Assistant is not installed."""

        hass: Any = None

        def async_show_form(
            self,
            *,
            step_id: str,
            data_schema: Any = None,
            errors: dict[str, str] | None = None,
            description_placeholders: dict[str, str] | None = None,
        ) -> dict[str, Any]:
            """Return a flow result dict representing a form step."""
            result: dict[str, Any] = {
                "type": "form",
                "step_id": step_id,
                "data_schema": data_schema,
                "errors": errors or {},
            }
            if description_placeholders is not None:
                result["description_placeholders"] = description_placeholders
            return result

        def async_create_entry(
            self,
            *,
            title: str,
            data: dict[str, Any],
        ) -> dict[str, Any]:
            """Return a flow result dict representing options creation."""
            return {
                "type": "create_entry",
                "title": title,
                "data": data,
            }


_URL_PATH_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


def slugify_url_path(value: str) -> str:
    """Convert an arbitrary string into a URL-safe dashboard slug."""
    slug = value.lower()
    slug = re.sub(r"[^a-z0-9_-]+", "-", slug)
    slug = re.sub(r"-{2,}", "-", slug)
    return slug.strip("-_")


def is_valid_url_path(slug: str) -> bool:
    """Return True iff ``slug`` is a valid, non-reserved dashboard URL path."""
    if not isinstance(slug, str) or not slug:
        return False
    if slug in RESERVED_URL_PATHS:
        return False
    return bool(_URL_PATH_PATTERN.match(slug))


def _normalize_optional_agent_id(value: Any) -> str | None:
    """Normalize an optional conversation agent ID (empty string -> None)."""
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def _build_user_schema(defaults: dict[str, Any] | None = None) -> Any:
    """Build the data schema for the user config flow step."""
    defaults = defaults or {}
    title_default = defaults.get(CONF_TITLE, "")
    icon_default = defaults.get(CONF_ICON, DEFAULT_ICON)
    url_path_default = defaults.get(CONF_URL_PATH, "")
    agent_default = defaults.get(CONF_DEFAULT_AGENT_ID) or ""

    if vol is not None:
        return vol.Schema(
            {
                vol.Required(CONF_TITLE, default=title_default): str,
                vol.Optional(CONF_ICON, default=icon_default): str,
                vol.Optional(CONF_URL_PATH, default=url_path_default): str,
                vol.Optional(CONF_DEFAULT_AGENT_ID, default=agent_default): str,
            }
        )

    return {
        CONF_TITLE: {"required": True, "default": title_default},
        CONF_ICON: {"required": False, "default": icon_default},
        CONF_URL_PATH: {"required": False, "default": url_path_default},
        CONF_DEFAULT_AGENT_ID: {"required": False, "default": agent_default},
    }


def _build_options_schema(defaults: dict[str, Any]) -> Any:
    """Build the data schema for the options flow init step."""
    title_default = defaults.get(CONF_TITLE, "")
    icon_default = defaults.get(CONF_ICON, DEFAULT_ICON)
    agent_default = defaults.get(CONF_DEFAULT_AGENT_ID) or ""

    if vol is not None:
        return vol.Schema(
            {
                vol.Required(CONF_TITLE, default=title_default): str,
                vol.Optional(CONF_ICON, default=icon_default): str,
                vol.Optional(CONF_DEFAULT_AGENT_ID, default=agent_default): str,
            }
        )

    return {
        CONF_TITLE: {"required": True, "default": title_default},
        CONF_ICON: {"required": False, "default": icon_default},
        CONF_DEFAULT_AGENT_ID: {"required": False, "default": agent_default},
    }


class GenieDashboardConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for creating a Genie Dashboard instance.

    Collects:
    - ``title``: Display title for the sidebar panel and config entry.
    - ``icon``: Material Design Icon (defaults to ``DEFAULT_ICON``).
    - ``url_path``: Unique URL slug for the sidebar panel.
    - ``default_agent_id``: Optional default Home Assistant conversation agent ID.
    """

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step where the user creates a new dashboard."""
        if user_input is None:
            return self.async_show_form(
                step_id="user",
                data_schema=_build_user_schema(),
                errors={},
            )

        errors: dict[str, str] = {}
        title = str(user_input.get(CONF_TITLE, "") or "").strip()
        raw_icon = str(user_input.get(CONF_ICON, "") or "").strip()
        icon = raw_icon or DEFAULT_ICON

        raw_url_path = user_input.get(CONF_URL_PATH)
        if raw_url_path is None or not str(raw_url_path).strip():
            url_path = slugify_url_path(title)
        else:
            url_path = str(raw_url_path).strip().lower()

        default_agent_id = _normalize_optional_agent_id(
            user_input.get(CONF_DEFAULT_AGENT_ID)
        )

        if not is_valid_url_path(url_path):
            errors[CONF_URL_PATH] = "invalid_url_path"
        else:
            existing_paths = {
                (getattr(entry, "data", None) or {}).get(CONF_URL_PATH)
                for entry in self._async_current_entries()
            }
            if url_path in existing_paths:
                errors[CONF_URL_PATH] = "url_path_exists"

        if errors:
            return self.async_show_form(
                step_id="user",
                data_schema=_build_user_schema(user_input),
                errors=errors,
            )

        if hasattr(self, "async_set_unique_id"):
            await self.async_set_unique_id(url_path)
        if hasattr(self, "_abort_if_unique_id_configured"):
            self._abort_if_unique_id_configured()

        return self.async_create_entry(
            title=title,
            data={
                CONF_TITLE: title,
                CONF_ICON: icon,
                CONF_URL_PATH: url_path,
                CONF_DEFAULT_AGENT_ID: default_agent_id,
            },
        )

    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry) -> GenieDashboardOptionsFlow:
        """Return the options flow handler for an existing config entry."""
        return GenieDashboardOptionsFlow(config_entry)


class GenieDashboardOptionsFlow(OptionsFlow):
    """Handle options updates for an existing Genie Dashboard config entry.

    Allows updating ``title``, ``icon``, and optional ``default_agent_id``.
    """

    def __init__(self, config_entry: ConfigEntry) -> None:
        """Initialize the options flow with the target config entry."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Manage the dashboard options."""
        current = get_entry_config(self._config_entry)

        if user_input is None:
            return self.async_show_form(
                step_id="init",
                data_schema=_build_options_schema(current),
                errors={},
            )

        raw_title = str(user_input.get(CONF_TITLE, "") or "").strip()
        title = raw_title or str(
            current.get(CONF_TITLE, getattr(self._config_entry, "title", "")) or ""
        )
        raw_icon = str(user_input.get(CONF_ICON, "") or "").strip()
        icon = raw_icon or DEFAULT_ICON
        default_agent_id = _normalize_optional_agent_id(
            user_input.get(CONF_DEFAULT_AGENT_ID)
        )

        return self.async_create_entry(
            title="",
            data={
                CONF_TITLE: title,
                CONF_ICON: icon,
                CONF_DEFAULT_AGENT_ID: default_agent_id,
            },
        )
