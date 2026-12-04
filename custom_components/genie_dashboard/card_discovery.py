"""Discovery of installed custom and HACS Lovelace cards.

Inspects Home Assistant metadata sources to build a catalog of available
custom cards that the agent can prioritize when composing dashboards:
- ``hass.data["lovelace"]`` (runtime Lovelace resource collections)
- ``.storage/lovelace_resources`` (persisted frontend module URLs)
- ``hass.data["hacs"]`` (runtime HACS repository registry)
- ``.storage/hacs.repositories`` (persisted HACS Lovelace plugins)

Discovered custom/HACS cards (such as ``custom:area-card`` and
``custom:kiosk-satellite-card``) are prioritized ahead of generic fallback cards
when prompting the conversation agent.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import inspect
import json
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any
from urllib.parse import urlsplit

from .const import DATA_CARD_CATALOG, DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

SOURCE_HASS_LOVELACE = "hass.data.lovelace"
SOURCE_STORAGE_LOVELACE = ".storage/lovelace_resources"
SOURCE_HASS_HACS = "hass.data.hacs"
SOURCE_STORAGE_HACS = ".storage/hacs.repositories"
SOURCE_FRONTEND_CATALOG = "frontend.customCards"
SOURCE_STORAGE_DASHBOARDS = ".storage/lovelace*"

_HACS_CARD_CATEGORIES: frozenset[str] = frozenset({"plugin", "lovelace"})
_DEFAULT_GENERIC_PRIORITY = 50
_MAX_EXAMPLE_JSON_CHARS = 280
_EPHEMERAL_EXAMPLE_KEYS: frozenset[str] = frozenset({"instance_id", "grid_options", "card_mod"})

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9-]+")
_MULTI_HYPHEN_RE = re.compile(r"-{2,}")


@dataclass(slots=True)
class DiscoveredCard:
    """Metadata describing an installed custom Lovelace card."""

    card_type: str
    name: str
    source: str
    resource_url: str | None = None
    description: str | None = None
    priority: int = 0
    config_hint: str | None = None


@dataclass(frozen=True, slots=True)
class _KnownCardSpec:
    """Specification for a single known custom card type."""

    card_type: str
    name: str
    description: str
    priority: int
    config_hint: str | None = None


# Ordered so more specific keys (e.g. "clock-weather-card") match before
# shorter substrings (e.g. "weather-card").
_KNOWN_CARD_MAPPINGS: tuple[tuple[str, tuple[_KnownCardSpec, ...]], ...] = (
    (
        "area-card",
        (
            _KnownCardSpec(
                card_type="custom:area-card",
                name="Area Card",
                description="Rich area overview card with lights, climate, and sensors.",
                priority=100,
                config_hint='Config: {"type": "custom:area-card", "area": "<area_id>"} (uses area id from HOME ASSISTANT AREAS).',
            ),
        ),
    ),
    (
        "kiosk-satellite-card",
        (
            _KnownCardSpec(
                card_type="custom:kiosk-satellite-card",
                name="Kiosk Satellite Card",
                description="Assist satellite / kiosk voice and media control card.",
                priority=100,
                config_hint='Config: {"type": "custom:kiosk-satellite-card", "device": "<device_id>", "style": "panel"} (REQUIRED: "device" must be the Home Assistant device_id from ASSIST SATELLITE DEVICES, NOT an entity_id; optional "style": "panel" | "button").',
            ),
        ),
    ),
    (
        "mushroom",
        (
            _KnownCardSpec(
                card_type="custom:mushroom-entity-card",
                name="Mushroom Entity Card",
                description="Clean modern Mushroom card for general entities.",
                priority=85,
                config_hint='Config: {"type": "custom:mushroom-entity-card", "entity": "<entity_id>", "name": "Optional Label"}.',
            ),
            _KnownCardSpec(
                card_type="custom:mushroom-light-card",
                name="Mushroom Light Card",
                description="Modern Mushroom light control card with brightness and color controls.",
                priority=85,
                config_hint='Config: {"type": "custom:mushroom-light-card", "entity": "light.<id>", "show_brightness_control": true, "show_color_temp_control": true}.',
            ),
            _KnownCardSpec(
                card_type="custom:mushroom-climate-card",
                name="Mushroom Climate Card",
                description="Modern Mushroom thermostat and HVAC climate control card.",
                priority=85,
                config_hint='Config: {"type": "custom:mushroom-climate-card", "entity": "climate.<id>", "show_temperature_control": true}.',
            ),
            _KnownCardSpec(
                card_type="custom:mushroom-media-player-card",
                name="Mushroom Media Player Card",
                description="Modern Mushroom media player playback and volume card.",
                priority=85,
                config_hint='Config: {"type": "custom:mushroom-media-player-card", "entity": "media_player.<id>", "use_media_info": true, "media_controls": ["play_pause_stop", "previous", "next"], "volume_controls": ["volume_buttons"]}.',
            ),
            _KnownCardSpec(
                card_type="custom:mushroom-chips-card",
                name="Mushroom Chips Card",
                description="Compact row of Mushroom status and action chips.",
                priority=85,
                config_hint='Config: {"type": "custom:mushroom-chips-card", "chips": [{"type": "entity", "entity": "<entity_id>"}]}.',
            ),
        ),
    ),
    (
        "mini-graph-card",
        (
            _KnownCardSpec(
                card_type="custom:mini-graph-card",
                name="Mini Graph Card",
                description="Compact, customizable sensor trend graph card.",
                priority=80,
                config_hint='Config: {"type": "custom:mini-graph-card", "name": "Title", "entities": ["sensor.<id>"], "hours_to_show": 24}.',
            ),
        ),
    ),
    (
        "mini-media-player",
        (
            _KnownCardSpec(
                card_type="custom:mini-media-player",
                name="Mini Media Player",
                description="Compact media player card with artwork, volume, and grouping controls.",
                priority=80,
                config_hint='Config: {"type": "custom:mini-media-player", "entity": "media_player.<id>"}.',
            ),
        ),
    ),
    (
        "apexcharts-card",
        (
            _KnownCardSpec(
                card_type="custom:apexcharts-card",
                name="ApexCharts Card",
                description="Advanced charting and time-series visualization card.",
                priority=75,
                config_hint='Config: {"type": "custom:apexcharts-card", "header": {"show": true, "title": "Title"}, "series": [{"entity": "sensor.<id>"}]}.',
            ),
        ),
    ),
    (
        "bubble-card",
        (
            _KnownCardSpec(
                card_type="custom:bubble-card",
                name="Bubble Card",
                description="Minimalist pill-style control, separator, and pop-up card.",
                priority=75,
                config_hint='Config: {"type": "custom:bubble-card", "card_type": "separator" | "button" | "media-player" | "climate" | "cover" | "select", ...} (NOT a container card — NEVER use "card_type": "collapsible" or a nested "cards" array; to group cards use standard "vertical-stack" or "grid", or place cards after a "separator" / "heading" card).',
            ),
        ),
    ),
    (
        "button-card",
        (
            _KnownCardSpec(
                card_type="custom:button-card",
                name="Button Card",
                description="Highly customizable interactive button and status tile card.",
                priority=70,
                config_hint='Config: {"type": "custom:button-card", "entity": "<entity_id>", "name": "Label"}.',
            ),
        ),
    ),
    (
        "auto-entities",
        (
            _KnownCardSpec(
                card_type="custom:auto-entities",
                name="Auto Entities",
                description="Dynamic card wrapper that populates entities by filter rules.",
                priority=70,
                config_hint='Config: {"type": "custom:auto-entities", "card": {"type": "entities", "title": "Title"}, "filter": {"include": [{"domain": "light", "state": "on"}]}}.',
            ),
        ),
    ),
    (
        "clock-weather-card",
        (
            _KnownCardSpec(
                card_type="custom:clock-weather-card",
                name="Clock Weather Card",
                description="Combined live clock and animated weather forecast card.",
                priority=70,
                config_hint='Config: {"type": "custom:clock-weather-card", "entity": "weather.<id>"}.',
            ),
        ),
    ),
    (
        "weather-card",
        (
            _KnownCardSpec(
                card_type="custom:weather-card",
                name="Weather Card",
                description="Animated custom weather conditions and forecast card.",
                priority=65,
                config_hint='Config: {"type": "custom:weather-card", "entity": "weather.<id>"}.',
            ),
        ),
    ),
    (
        "vacuum-card",
        (
            _KnownCardSpec(
                card_type="custom:vacuum-card",
                name="Vacuum Card",
                description="Dedicated robot vacuum status and control card.",
                priority=65,
                config_hint='Config: {"type": "custom:vacuum-card", "entity": "vacuum.<id>"}.',
            ),
        ),
    ),
    (
        "bar-card",
        (
            _KnownCardSpec(
                card_type="custom:bar-card",
                name="Bar Card",
                description="Customizable horizontal/vertical progress bar sensor card.",
                priority=60,
                config_hint='Config: {"type": "custom:bar-card", "entities": [{"entity": "sensor.<id>"}]}.',
            ),
        ),
    ),
)


def _normalize_match_text(text: str) -> str:
    """Normalize a string for case-insensitive substring matching."""
    return text.strip().lower().replace("_", "-")


def _slug_to_display_name(slug: str) -> str:
    """Convert a kebab-case card slug into a readable title."""
    return " ".join(part.capitalize() for part in slug.split("-") if part)


def _derive_slug_from_url(url: str) -> str | None:
    """Derive a Lovelace custom card slug from a JS resource URL."""
    path = urlsplit(url.strip()).path
    if not path:
        return None
    filename = path.rsplit("/", 1)[-1].strip()
    if not filename:
        return None

    lower_name = filename.lower()
    if not (lower_name.endswith(".js") or lower_name.endswith(".mjs")):
        return None

    stem = lower_name
    changed = True
    while changed:
        changed = False
        for suffix in (".mjs", ".js", ".min", "-bundle", ".bundle"):
            if stem.endswith(suffix):
                stem = stem[: -len(suffix)]
                changed = True

    stem = stem.replace("_", "-").replace(".", "-")
    stem = _SLUG_CLEAN_RE.sub("-", stem)
    stem = _MULTI_HYPHEN_RE.sub("-", stem).strip("-")
    return stem or None


def _derive_slug_from_repo(
    *,
    file_name: str | None,
    full_name: str | None,
    name: str | None,
) -> str | None:
    """Derive a fallback card slug from HACS repository metadata."""
    if file_name:
        slug = _derive_slug_from_url(file_name)
        if slug:
            return slug

    raw = None
    if full_name:
        raw = full_name.rsplit("/", 1)[-1]
    elif name:
        raw = name
    if not raw:
        return None

    stem = raw.strip().lower().replace("_", "-").replace(" ", "-")
    stem = _SLUG_CLEAN_RE.sub("-", stem)
    stem = _MULTI_HYPHEN_RE.sub("-", stem).strip("-")
    return stem or None


def _match_known_specs(candidates: Iterable[str | None]) -> tuple[_KnownCardSpec, ...] | None:
    """Return matching known card specs for the first matching pattern."""
    normalized_texts = [
        _normalize_match_text(text) for text in candidates if isinstance(text, str) and text.strip()
    ]
    if not normalized_texts:
        return None

    combined = " ".join(normalized_texts)
    for pattern, specs in _KNOWN_CARD_MAPPINGS:
        if pattern in combined:
            return specs
    return None


def _cards_from_resource_url(
    url: str,
    *,
    source: str,
    resource_type: str | None = None,
) -> list[DiscoveredCard]:
    """Resolve one or more DiscoveredCard entries from a Lovelace resource URL."""
    cleaned_url = url.strip()
    if not cleaned_url:
        return []

    if resource_type and resource_type.strip().lower() == "css":
        return []

    path_only = urlsplit(cleaned_url).path.lower()
    if path_only.endswith(".css"):
        return []

    specs = _match_known_specs([path_only, cleaned_url])
    if specs is not None:
        return [
            DiscoveredCard(
                card_type=spec.card_type,
                name=spec.name,
                source=source,
                resource_url=cleaned_url,
                description=spec.description,
                priority=spec.priority,
                config_hint=spec.config_hint,
            )
            for spec in specs
        ]

    slug = _derive_slug_from_url(cleaned_url)
    if not slug:
        return []

    return [
        DiscoveredCard(
            card_type=f"custom:{slug}",
            name=_slug_to_display_name(slug),
            source=source,
            resource_url=cleaned_url,
            description=None,
            priority=_DEFAULT_GENERIC_PRIORITY,
        )
    ]


def _extract_resource_item(item: Any) -> tuple[str | None, str | None]:
    """Extract (url, resource_type) from a Lovelace resource dict, object, or string."""
    if isinstance(item, str):
        return item, None
    if isinstance(item, dict):
        url = item.get("url")
        res_type = item.get("type")
        return (
            url if isinstance(url, str) else None,
            res_type if isinstance(res_type, str) else None,
        )
    url = getattr(item, "url", None)
    res_type = getattr(item, "type", None)
    return (
        url if isinstance(url, str) else None,
        res_type if isinstance(res_type, str) else None,
    )


def _get_repo_field(repo: Any, key: str) -> Any:
    """Read a field from a HACS repo dict, object, or nested repo.data object."""
    if isinstance(repo, dict):
        if key in repo:
            return repo[key]
        nested = repo.get("data")
        if isinstance(nested, dict):
            return nested.get(key)
        return None

    value = getattr(repo, key, None)
    if value is not None:
        return value
    nested = getattr(repo, "data", None)
    if nested is not None:
        if isinstance(nested, dict):
            return nested.get(key)
        return getattr(nested, key, None)
    return None


def _cards_from_hacs_repo(repo: Any, *, source: str) -> list[DiscoveredCard]:
    """Resolve DiscoveredCard entries from an installed HACS plugin/lovelace repo."""
    category = _get_repo_field(repo, "category")
    if not isinstance(category, str) or category.strip().lower() not in _HACS_CARD_CATEGORIES:
        return []

    installed = _get_repo_field(repo, "installed")
    if installed is not True:
        return []

    full_name = _get_repo_field(repo, "full_name")
    full_name_str = full_name.strip() if isinstance(full_name, str) and full_name.strip() else None

    name = _get_repo_field(repo, "name")
    name_str = name.strip() if isinstance(name, str) and name.strip() else None

    file_name = _get_repo_field(repo, "file_name")
    file_name_str = file_name.strip() if isinstance(file_name, str) and file_name.strip() else None

    description = _get_repo_field(repo, "description")
    description_str = (
        description.strip() if isinstance(description, str) and description.strip() else None
    )

    resource_url: str | None = None
    if file_name_str and full_name_str:
        repo_dir = full_name_str.rsplit("/", 1)[-1]
        resource_url = f"/hacsfiles/{repo_dir}/{file_name_str}"

    specs = _match_known_specs([file_name_str, full_name_str, name_str])
    if specs is not None:
        return [
            DiscoveredCard(
                card_type=spec.card_type,
                name=spec.name,
                source=source,
                resource_url=resource_url,
                description=spec.description or description_str,
                priority=spec.priority,
                config_hint=spec.config_hint,
            )
            for spec in specs
        ]

    slug = _derive_slug_from_repo(
        file_name=file_name_str,
        full_name=full_name_str,
        name=name_str,
    )
    if not slug:
        return []

    display_name = name_str or _slug_to_display_name(slug)
    return [
        DiscoveredCard(
            card_type=f"custom:{slug}",
            name=display_name,
            source=source,
            resource_url=resource_url,
            description=description_str,
            priority=_DEFAULT_GENERIC_PRIORITY,
        )
    ]


def _read_json_file(path: Path) -> Any | None:
    """Synchronously read and parse a JSON file, returning None on error."""
    if not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError, ValueError):
        return None


async def _async_read_storage_json(hass: HomeAssistant, filename: str) -> Any | None:
    """Read a JSON file from HA's ``.storage`` directory safely."""
    config = getattr(hass, "config", None)
    path_fn = getattr(config, "path", None)
    if not callable(path_fn):
        return None

    try:
        raw_path = path_fn(".storage", filename)
    except Exception:
        return None

    if not isinstance(raw_path, (str, Path)):
        return None

    path = Path(raw_path)
    executor = getattr(hass, "async_add_executor_job", None)
    if callable(executor):
        try:
            maybe_awaitable = executor(_read_json_file, path)
            if inspect.isawaitable(maybe_awaitable):
                return await maybe_awaitable
        except Exception:
            pass

    return _read_json_file(path)


async def _discover_from_hass_lovelace(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover custom cards from ``hass.data['lovelace']``."""
    data = getattr(hass, "data", None)
    if not isinstance(data, dict):
        return []

    lovelace = data.get("lovelace")
    if lovelace is None:
        return []

    resources = (
        lovelace.get("resources")
        if isinstance(lovelace, dict)
        else getattr(lovelace, "resources", None)
    )
    if resources is None:
        return []

    items: Any = None
    if isinstance(resources, (list, tuple, set)):
        items = resources
    else:
        async_items = getattr(resources, "async_items", None)
        if callable(async_items):
            try:
                result = async_items()
                items = await result if inspect.isawaitable(result) else result
            except Exception:
                return []
        elif isinstance(async_items, (list, tuple, set)):
            items = async_items

    if not isinstance(items, Iterable) or isinstance(items, (str, bytes, dict)):
        return []

    discovered: list[DiscoveredCard] = []
    for item in items:
        url, res_type = _extract_resource_item(item)
        if url:
            discovered.extend(
                _cards_from_resource_url(url, source=SOURCE_HASS_LOVELACE, resource_type=res_type)
            )
    return discovered


async def _discover_from_storage_lovelace(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover custom cards from ``.storage/lovelace_resources``."""
    payload = await _async_read_storage_json(hass, "lovelace_resources")
    if payload is None:
        return []

    items: Any = None
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        inner = payload.get("data")
        if isinstance(inner, dict):
            items = inner.get("items")
        elif isinstance(inner, list):
            items = inner
        elif isinstance(payload.get("items"), list):
            items = payload.get("items")

    if not isinstance(items, list):
        return []

    discovered: list[DiscoveredCard] = []
    for item in items:
        url, res_type = _extract_resource_item(item)
        if url:
            discovered.extend(
                _cards_from_resource_url(
                    url, source=SOURCE_STORAGE_LOVELACE, resource_type=res_type
                )
            )
    return discovered


def _extract_hacs_repo_iterable(container: Any) -> list[Any]:
    """Normalize a HACS repositories container into a list of repository entries."""
    if container is None:
        return []
    if isinstance(container, list):
        return container
    if isinstance(container, (tuple, set)):
        return list(container)
    if isinstance(container, dict):
        return list(container.values())

    list_all = getattr(container, "list_all", None)
    if callable(list_all):
        try:
            result = list_all()
            if isinstance(result, Iterable) and not isinstance(result, (str, bytes, dict)):
                return list(result)
        except Exception:
            return []
    elif isinstance(list_all, Iterable) and not isinstance(list_all, (str, bytes, dict)):
        return list(list_all)

    if isinstance(container, Iterable) and not isinstance(container, (str, bytes)):
        try:
            return list(container)
        except Exception:
            return []
    return []


async def _discover_from_hass_hacs(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover custom cards from ``hass.data['hacs']``."""
    data = getattr(hass, "data", None)
    if not isinstance(data, dict):
        return []

    hacs = data.get("hacs")
    if hacs is None:
        return []

    repos_container = (
        hacs.get("repositories")
        if isinstance(hacs, dict)
        else getattr(hacs, "repositories", None)
    )
    repos = _extract_hacs_repo_iterable(repos_container)

    discovered: list[DiscoveredCard] = []
    for repo in repos:
        discovered.extend(_cards_from_hacs_repo(repo, source=SOURCE_HASS_HACS))
    return discovered


async def _discover_from_storage_hacs(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover custom cards from ``.storage/hacs.repositories``."""
    payload = await _async_read_storage_json(hass, "hacs.repositories")
    if payload is None:
        return []

    repos: list[Any] = []
    if isinstance(payload, list):
        repos = payload
    elif isinstance(payload, dict):
        data_section = payload.get("data")
        if isinstance(data_section, dict):
            repos = list(data_section.values())
        elif isinstance(data_section, list):
            repos = data_section
        else:
            repos = [v for v in payload.values() if isinstance(v, dict)]

    discovered: list[DiscoveredCard] = []
    for repo in repos:
        discovered.extend(_cards_from_hacs_repo(repo, source=SOURCE_STORAGE_HACS))
    return discovered


def _compact_example_config(raw: dict[str, Any], card_type: str) -> str | None:
    """Serialize a compact, single-line JSON example config for a custom card."""
    cleaned: dict[str, Any] = {"type": card_type}
    for key, val in raw.items():
        if key == "type" or key in _EPHEMERAL_EXAMPLE_KEYS:
            continue
        cleaned[key] = val

    if len(cleaned) <= 1:
        return None

    try:
        serialized = json.dumps(cleaned, ensure_ascii=False, separators=(", ", ": "))
        if len(serialized) <= _MAX_EXAMPLE_JSON_CHARS:
            return serialized
    except (TypeError, ValueError):
        return None

    shallow: dict[str, Any] = {"type": card_type}
    for key, val in cleaned.items():
        if key == "type":
            continue
        if val is None or isinstance(val, (bool, int, float)) or (
            isinstance(val, str) and len(val) <= 80
        ):
            shallow[key] = val
        elif isinstance(val, list):
            shallow[key] = [val[0]] if val and isinstance(val[0], str) else ["..."]
        elif isinstance(val, dict):
            shallow[key] = "{...}"
        try:
            if len(json.dumps(shallow, ensure_ascii=False, separators=(", ", ": "))) > _MAX_EXAMPLE_JSON_CHARS:
                shallow.pop(key, None)
                break
        except (TypeError, ValueError):
            shallow.pop(key, None)

    if len(shallow) <= 1:
        return None
    return json.dumps(shallow, ensure_ascii=False, separators=(", ", ": "))


def _format_frontend_hint(
    stub_config: dict[str, Any] | None,
    form_keys: list[str] | None,
    card_type: str,
) -> str | None:
    """Build a concise config hint from live frontend ``getStubConfig`` / ``getConfigForm``."""
    parts: list[str] = []
    if isinstance(stub_config, dict):
        example = _compact_example_config(stub_config, card_type)
        if example:
            parts.append(f"Example: {example}")
    if isinstance(form_keys, list):
        keys = [k.strip() for k in form_keys if isinstance(k, str) and k.strip()]
        if keys:
            parts.append(f"Keys: {', '.join(keys)}")
    if not parts:
        return None
    return "Config: " + "; ".join(parts) + "."


def _discover_from_frontend_catalog(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover custom cards and live schemas synced from ``window.customCards``."""
    data = getattr(hass, "data", None)
    if not isinstance(data, dict):
        return []

    domain_data = data.get(DOMAIN)
    if not isinstance(domain_data, dict):
        return []

    raw_catalog = domain_data.get(DATA_CARD_CATALOG)
    if not isinstance(raw_catalog, list):
        return []

    discovered: list[DiscoveredCard] = []
    for item in raw_catalog:
        if not isinstance(item, dict):
            continue
        raw_type = item.get("card_type")
        if not isinstance(raw_type, str) or not raw_type.strip():
            continue
        card_type = raw_type.strip()
        if not card_type.lower().startswith("custom:"):
            card_type = f"custom:{card_type}"
        slug = card_type[7:]

        name = item.get("name")
        name_str = name.strip() if isinstance(name, str) and name.strip() else _slug_to_display_name(slug)

        desc = item.get("description")
        desc_str = desc.strip() if isinstance(desc, str) and desc.strip() else None

        live_hint = _format_frontend_hint(
            item.get("stub_config") if isinstance(item.get("stub_config"), dict) else None,
            item.get("form_keys") if isinstance(item.get("form_keys"), list) else None,
            card_type,
        )

        # Preserve priority from known mappings when applicable (e.g. area-card, kiosk-satellite-card),
        # while always keeping the live frontend schema hint when available.
        priority = _DEFAULT_GENERIC_PRIORITY
        matched_specs = _match_known_specs([slug, card_type])
        if matched_specs is not None:
            for spec in matched_specs:
                if spec.card_type.lower() == card_type.lower():
                    priority = spec.priority
                    if not desc_str:
                        desc_str = spec.description
                    break

        discovered.append(
            DiscoveredCard(
                card_type=card_type,
                name=name_str,
                source=SOURCE_FRONTEND_CATALOG,
                resource_url=None,
                description=desc_str,
                priority=priority,
                config_hint=live_hint,
            )
        )

    return discovered


def _read_dashboard_card_examples(storage_dir: Path) -> dict[str, dict[str, Any]]:
    """Synchronously scan ``.storage/lovelace*`` dashboards for working ``custom:*`` card configs."""
    if not storage_dir.is_dir():
        return {}

    examples: dict[str, dict[str, Any]] = {}

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            card_type = node.get("type")
            if isinstance(card_type, str) and card_type.strip().lower().startswith("custom:"):
                norm_type = card_type.strip()
                key = norm_type.lower()
                if key not in examples and len(node) > 1:
                    examples[key] = dict(node)
            for child_key in ("config", "views", "sections", "cards", "elements", "card"):
                if child_key in node:
                    _walk(node[child_key])
        elif isinstance(node, list):
            for child in node:
                _walk(child)

    try:
        candidates = sorted(storage_dir.glob("lovelace*"))
    except OSError:
        return {}

    for path in candidates:
        name = path.name
        if (
            not path.is_file()
            or name in ("lovelace_resources", "lovelace_dashboards")
            or name.startswith("lovelace_strategy")
        ):
            continue
        payload = _read_json_file(path)
        if isinstance(payload, dict):
            _walk(payload.get("data", payload))

    return examples


async def _discover_from_storage_dashboards(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Extract working ``custom:*`` card examples from existing ``.storage/lovelace*`` dashboards."""
    config = getattr(hass, "config", None)
    path_fn = getattr(config, "path", None)
    if not callable(path_fn):
        return []

    try:
        raw_dir = path_fn(".storage")
    except Exception:
        return []

    if not isinstance(raw_dir, (str, Path)):
        return []

    storage_dir = Path(raw_dir)
    examples: dict[str, dict[str, Any]]
    executor = getattr(hass, "async_add_executor_job", None)
    if callable(executor):
        try:
            maybe_awaitable = executor(_read_dashboard_card_examples, storage_dir)
            examples = await maybe_awaitable if inspect.isawaitable(maybe_awaitable) else maybe_awaitable
        except Exception:
            examples = _read_dashboard_card_examples(storage_dir)
    else:
        examples = _read_dashboard_card_examples(storage_dir)

    discovered: list[DiscoveredCard] = []
    for raw_card in examples.values():
        raw_type = str(raw_card.get("type", "")).strip()
        if not raw_type.lower().startswith("custom:"):
            continue
        example_json = _compact_example_config(raw_card, raw_type)
        if not example_json:
            continue
        slug = raw_type[7:]
        discovered.append(
            DiscoveredCard(
                card_type=raw_type,
                name=_slug_to_display_name(slug),
                source=SOURCE_STORAGE_DASHBOARDS,
                resource_url=None,
                description=None,
                priority=_DEFAULT_GENERIC_PRIORITY - 1,
                config_hint=f"Working example from existing dashboard: {example_json}.",
            )
        )
    return discovered


def _pick_best_config_hint(primary: DiscoveredCard, secondary: DiscoveredCard) -> str | None:
    """Prefer live frontend schema hints, then known/explicit hints, then dashboard examples."""
    if not primary.config_hint:
        return secondary.config_hint
    if not secondary.config_hint:
        return primary.config_hint

    # If one is a live frontend schema and the other is a known fallback hint,
    # keep the known hint if it contains explicit guardrails (e.g. REQUIRED / NEVER)
    # and otherwise prefer the live frontend schema.
    if primary.source == SOURCE_FRONTEND_CATALOG and secondary.source != SOURCE_FRONTEND_CATALOG:
        if "REQUIRED:" in secondary.config_hint or "NEVER" in secondary.config_hint:
            return secondary.config_hint
        return primary.config_hint
    if secondary.source == SOURCE_FRONTEND_CATALOG and primary.source != SOURCE_FRONTEND_CATALOG:
        if "REQUIRED:" in primary.config_hint or "NEVER" in primary.config_hint:
            return primary.config_hint
        return secondary.config_hint

    return primary.config_hint


def _merge_and_deduplicate(cards: list[DiscoveredCard]) -> list[DiscoveredCard]:
    """Deduplicate by ``card_type`` (keeping highest priority & merging metadata) and sort."""
    by_type: dict[str, DiscoveredCard] = {}

    for card in cards:
        key = card.card_type.lower()
        existing = by_type.get(key)
        if existing is None:
            by_type[key] = card
            continue

        if card.priority > existing.priority:
            primary, secondary = card, existing
        elif existing.priority > card.priority:
            primary, secondary = existing, card
        else:
            primary, secondary = existing, card

        by_type[key] = DiscoveredCard(
            card_type=primary.card_type,
            name=primary.name or secondary.name,
            source=primary.source,
            resource_url=primary.resource_url or secondary.resource_url,
            description=primary.description or secondary.description,
            priority=primary.priority,
            config_hint=_pick_best_config_hint(primary, secondary),
        )

    return sorted(by_type.values(), key=lambda c: (-c.priority, c.card_type))


async def async_discover_custom_cards(hass: HomeAssistant) -> list[DiscoveredCard]:
    """Discover installed custom and HACS Lovelace cards in Home Assistant.

    Combines live frontend ``window.customCards`` introspection (refreshed on
    every panel load), working examples from ``.storage/lovelace*`` dashboards,
    ``hass.data["lovelace"]``, ``.storage/lovelace_resources``,
    ``hass.data["hacs"]``, and ``.storage/hacs.repositories``.
    """
    discovered: list[DiscoveredCard] = []
    discovered.extend(_discover_from_frontend_catalog(hass))
    discovered.extend(await _discover_from_hass_lovelace(hass))
    discovered.extend(await _discover_from_storage_lovelace(hass))
    discovered.extend(await _discover_from_hass_hacs(hass))
    discovered.extend(await _discover_from_storage_hacs(hass))
    discovered.extend(await _discover_from_storage_dashboards(hass))
    return _merge_and_deduplicate(discovered)


def format_discovered_cards_for_prompt(cards: list[DiscoveredCard]) -> str:
    """Format discovered custom cards into a concise system-prompt section."""
    if not cards:
        return (
            "Installed Custom / HACS Cards: None discovered. "
            "Use standard built-in Lovelace cards (e.g. entities, tile, thermostat, "
            "light, media-control, weather-forecast, gauge, history-graph, grid)."
        )

    lines = [
        "Installed Custom / HACS Cards (PREFER these over generic core cards whenever appropriate):",
    ]
    for card in cards:
        desc = f" — {card.description}" if card.description else ""
        hint = f" {card.config_hint}" if card.config_hint else ""
        lines.append(f"- `{card.card_type}` ({card.name}){desc}{hint}")
    lines.append(
        "Prefer matching installed custom/HACS cards above over generic core Lovelace cards "
        "when they fit the user's request. For custom cards without a Config hint above, only "
        "use them if you are certain of their exact config schema; otherwise use a documented "
        "custom card or core Lovelace card."
    )
    return "\n".join(lines)
