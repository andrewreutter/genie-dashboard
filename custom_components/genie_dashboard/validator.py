"""Tier 1 declarative Lovelace card validation and sandboxing.

All LLM-generated card configurations pass through this module before being
persisted or streamed to the frontend. Tier 1 sandboxing guarantees:
- Every card declares a valid Lovelace ``type`` (built-in or ``custom:*``).
- Banned script-capable / raw-HTML card types are rejected at any nesting level.
- Referenced entity IDs are checked against ``hass.states`` so missing or
  hallucinated entities produce clear warnings before rendering.
- Dangerous payloads such as ``javascript:`` / ``vbscript:`` / ``data:text/html``
  URLs, ``<script>`` tags, ``eval(`` / ``new Function(`` payloads, and unsafe DOM
  or prototype-pollution keys are recursively stripped.
- Hard bounds on card count (``MAX_CARDS``) and nesting depth
  (``MAX_NESTING_DEPTH``) are enforced atomically across the dashboard.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import TYPE_CHECKING, Any

from .const import DEFAULT_LAYOUT, MAX_CARDS, MAX_NESTING_DEPTH

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

# Card types capable of arbitrary script or raw HTML execution (lowercase).
BANNED_CARD_TYPES: frozenset[str] = frozenset(
    {
        "custom:html-template-card",
        "custom:html-card",
        "custom:config-template-card",
        "custom:card-templater",
        "custom:javascript-card",
        "custom:js-card",
        "html",
        "script",
        "iframe-script",
    }
)

# Prototype-pollution and dangerous DOM injection keys (lowercase).
UNSAFE_KEYS: frozenset[str] = frozenset(
    {
        "__proto__",
        "constructor",
        "prototype",
        "innerhtml",
        "outerhtml",
        "srcdoc",
        "dangerouslysetinnerhtml",
        "eval",
    }
)

# Benign English words starting with "on" that are NOT DOM event handlers.
BENIGN_ON_KEYS: frozenset[str] = frozenset(
    {
        "once",
        "one",
        "ongoing",
        "online",
        "only",
        "onboard",
        "onoff",
        "onset",
        "onward",
    }
)

VALID_LAYOUT_TYPES: frozenset[str] = frozenset({"masonry", "grid"})

_ON_EVENT_KEY_RE = re.compile(r"^on[a-z]+$", re.IGNORECASE)
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")
_UNSAFE_URL_SCHEME_START_RE = re.compile(
    r"^\s*(?:javascript\s*:|vbscript\s*:|data\s*:\s*text/html)",
    re.IGNORECASE,
)
_SCRIPT_BLOCK_RE = re.compile(r"<script\b[^>]*>[\s\S]*?</script\s*>", re.IGNORECASE)
_RAW_SCRIPT_TAG_RE = re.compile(r"<script\b[^>]*>?|<script", re.IGNORECASE)
_EMBEDDED_UNSAFE_SCHEME_RE = re.compile(
    r"(?:javascript\s*:|vbscript\s*:|data\s*:\s*text/html)",
    re.IGNORECASE,
)
_EVAL_CALL_RE = re.compile(r"\beval\s*\([^)]*\)|\beval\s*\(", re.IGNORECASE)
_NEW_FUNCTION_CALL_RE = re.compile(
    r"\bnew\s+Function\s*\([^)]*\)|\bnew\s+Function\s*\(",
    re.IGNORECASE,
)


@dataclass(slots=True)
class CardValidationResult:
    """Outcome of validating and sanitizing a single Lovelace card config."""

    valid: bool
    card: dict[str, Any] | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DashboardValidationResult:
    """Outcome of atomically validating a full dashboard card list and layout."""

    valid: bool
    cards: list[dict[str, Any]] = field(default_factory=list)
    layout: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_LAYOUT))
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _is_unsafe_key(key: str) -> bool:
    """Return True if a dict key is an unsafe DOM, prototype, or event-handler key."""
    lowered = key.lower()
    if lowered in UNSAFE_KEYS:
        return True
    if _ON_EVENT_KEY_RE.match(lowered) and lowered not in BENIGN_ON_KEYS:
        return True
    return False


def _has_unsafe_url_scheme(value: str) -> bool:
    """Return True if a string starts with an unsafe URL scheme.

    Ignores leading whitespace and ASCII control characters to prevent
    obfuscation bypasses such as ``"  \\x00JaVaScRiPt:alert(1)"``.
    """
    normalized = _CONTROL_CHARS_RE.sub("", value)
    return bool(_UNSAFE_URL_SCHEME_START_RE.match(normalized))


def _sanitize_string(value: str) -> tuple[str, bool]:
    """Strip script tags, eval/Function payloads, and embedded unsafe schemes.

    Runs to a fixed point so nested obfuscation tokens (e.g. ``<scr<script>ipt>``)
    cannot reconstruct a forbidden substring after a single pass.
    """
    cleaned = value
    for _ in range(10):
        previous = cleaned
        cleaned = _SCRIPT_BLOCK_RE.sub("", cleaned)
        cleaned = _RAW_SCRIPT_TAG_RE.sub("", cleaned)
        cleaned = _EVAL_CALL_RE.sub("", cleaned)
        cleaned = _NEW_FUNCTION_CALL_RE.sub("", cleaned)
        cleaned = _EMBEDDED_UNSAFE_SCHEME_RE.sub("", cleaned)
        if cleaned == previous:
            break
    return cleaned, cleaned != value


def _sanitize_value(
    value: Any,
    path: str,
    warnings: list[str] | None,
) -> Any:
    """Recursively sanitize a JSON-compatible value without mutating the input."""
    if isinstance(value, dict):
        return _sanitize_dict(value, path, warnings)
    if isinstance(value, list):
        return _sanitize_list(value, path, warnings)
    return value


def _sanitize_dict(
    data: dict[str, Any],
    path: str,
    warnings: list[str] | None,
) -> dict[str, Any]:
    """Return a sanitized deep copy of a dictionary."""
    result: dict[str, Any] = {}
    for key, val in data.items():
        key_str = str(key)
        child_path = f"{path}.{key_str}" if path else key_str

        if _is_unsafe_key(key_str):
            if warnings is not None:
                warnings.append(f"Stripped unsafe key '{key_str}' at {child_path}")
            continue

        if isinstance(val, str):
            if _has_unsafe_url_scheme(val):
                if warnings is not None:
                    warnings.append(
                        f"Stripped key '{key_str}' at {child_path} due to unsafe URL scheme"
                    )
                continue

            sanitized_str, modified = _sanitize_string(val)
            if modified:
                if warnings is not None:
                    warnings.append(
                        f"Sanitized unsafe script/payload in '{key_str}' at {child_path}"
                    )
                if key_str != "type" and val.strip() and not sanitized_str.strip():
                    # Key value consisted purely of stripped script/payload content.
                    continue
            result[key_str] = sanitized_str
        else:
            result[key_str] = _sanitize_value(val, child_path, warnings)

    return result


def _sanitize_list(
    items: list[Any],
    path: str,
    warnings: list[str] | None,
) -> list[Any]:
    """Return a sanitized deep copy of a list."""
    result: list[Any] = []
    for idx, item in enumerate(items):
        item_path = f"{path}[{idx}]"
        if isinstance(item, str):
            if _has_unsafe_url_scheme(item):
                if warnings is not None:
                    warnings.append(
                        f"Stripped item at {item_path} due to unsafe URL scheme"
                    )
                continue

            sanitized_str, modified = _sanitize_string(item)
            if modified:
                if warnings is not None:
                    warnings.append(
                        f"Sanitized unsafe script/payload at {item_path}"
                    )
                if item.strip() and not sanitized_str.strip():
                    continue
            result.append(sanitized_str)
        else:
            result.append(_sanitize_value(item, item_path, warnings))

    return result


def sanitize_card(
    card: dict[str, Any],
    *,
    warnings: list[str] | None = None,
) -> dict[str, Any]:
    """Return a sanitized deep copy of a Lovelace card config.

    Never mutates ``card``. Recursively strips prototype-pollution keys,
    DOM ``on*`` event-handler keys, ``innerHTML`` / ``outerHTML`` / ``srcdoc``,
    unsafe URL schemes (``javascript:``, ``vbscript:``, ``data:text/html``),
    ``<script>`` tags, and ``eval(`` / ``new Function(`` payloads.
    """
    return _sanitize_dict(card, "", warnings)


def _check_nesting_depth(value: Any, current_depth: int = 0) -> int:
    """Return nesting depth of dicts/lists, short-circuiting above MAX_NESTING_DEPTH."""
    if isinstance(value, dict):
        next_depth = current_depth + 1
        if next_depth > MAX_NESTING_DEPTH or not value:
            return next_depth
        max_seen = next_depth
        for child in value.values():
            child_depth = _check_nesting_depth(child, next_depth)
            if child_depth > MAX_NESTING_DEPTH:
                return child_depth
            if child_depth > max_seen:
                max_seen = child_depth
        return max_seen

    if isinstance(value, list):
        next_depth = current_depth + 1
        if next_depth > MAX_NESTING_DEPTH or not value:
            return next_depth
        max_seen = next_depth
        for child in value:
            child_depth = _check_nesting_depth(child, next_depth)
            if child_depth > MAX_NESTING_DEPTH:
                return child_depth
            if child_depth > max_seen:
                max_seen = child_depth
        return max_seen

    return current_depth


def _find_banned_card_types(node: dict[str, Any], path: str = "card") -> list[str]:
    """Recursively find banned card types in a card and its nested cards/elements."""
    errors: list[str] = []
    card_type = node.get("type")
    if isinstance(card_type, str) and card_type.strip().lower() in BANNED_CARD_TYPES:
        errors.append(f"Banned card type '{card_type}' at {path}")

    nested_card = node.get("card")
    if isinstance(nested_card, dict):
        errors.extend(_find_banned_card_types(nested_card, f"{path}.card"))

    for list_key in ("cards", "elements"):
        nested_list = node.get(list_key)
        if isinstance(nested_list, list):
            for idx, child in enumerate(nested_list):
                if isinstance(child, dict):
                    errors.extend(
                        _find_banned_card_types(child, f"{path}.{list_key}[{idx}]")
                    )

    return errors


def _collect_entity_ids(node: dict[str, Any], collected: list[str]) -> None:
    """Collect entity IDs referenced by a card and its nested cards/elements."""
    single_entity = node.get("entity")
    if isinstance(single_entity, str) and single_entity.strip():
        collected.append(single_entity.strip())

    entities = node.get("entities")
    if isinstance(entities, list):
        for item in entities:
            if isinstance(item, str) and item.strip():
                collected.append(item.strip())
            elif isinstance(item, dict):
                item_entity = item.get("entity")
                if isinstance(item_entity, str) and item_entity.strip():
                    collected.append(item_entity.strip())

    nested_card = node.get("card")
    if isinstance(nested_card, dict):
        _collect_entity_ids(nested_card, collected)

    for list_key in ("cards", "elements"):
        nested_list = node.get(list_key)
        if isinstance(nested_list, list):
            for child in nested_list:
                if isinstance(child, dict):
                    _collect_entity_ids(child, collected)


def validate_card(hass: HomeAssistant, card: dict[str, Any]) -> CardValidationResult:
    """Validate and sanitize a single Lovelace card config against ``hass.states``.

    Checks structural validity, JSON serializability, nesting depth, and banned
    card types; sanitizes unsafe keys/URLs/scripts; and warns on entity IDs not
    present in ``hass.states``.
    """
    if not isinstance(card, dict):
        return CardValidationResult(
            valid=False,
            errors=["Card must be a dict"],
        )

    try:
        json.dumps(card, allow_nan=False)
    except (TypeError, ValueError, OverflowError) as exc:
        return CardValidationResult(
            valid=False,
            errors=[f"Card is not JSON-serializable: {exc}"],
        )

    card_type = card.get("type")
    if not isinstance(card_type, str) or not card_type.strip():
        return CardValidationResult(
            valid=False,
            errors=["Card must have a non-empty string 'type'"],
        )

    depth = _check_nesting_depth(card)
    if depth > MAX_NESTING_DEPTH:
        return CardValidationResult(
            valid=False,
            errors=[
                f"Card exceeds maximum nesting depth of {MAX_NESTING_DEPTH}"
            ],
        )

    banned_errors = _find_banned_card_types(card)
    if banned_errors:
        return CardValidationResult(valid=False, errors=banned_errors)

    warnings: list[str] = []
    sanitized = sanitize_card(card, warnings=warnings)

    states = getattr(hass, "states", None)
    if states is not None:
        entity_ids: list[str] = []
        _collect_entity_ids(sanitized, entity_ids)
        seen_missing: set[str] = set()
        for entity_id in entity_ids:
            if entity_id in seen_missing:
                continue
            if states.get(entity_id) is None:
                seen_missing.add(entity_id)
                warnings.append(
                    f"Entity '{entity_id}' not found in Home Assistant states"
                )

    return CardValidationResult(
        valid=True,
        card=sanitized,
        errors=[],
        warnings=warnings,
    )


def validate_cards(
    hass: HomeAssistant, cards: list[dict[str, Any]]
) -> list[CardValidationResult]:
    """Validate and sanitize a list of Lovelace card configs."""
    return [validate_card(hass, card) for card in cards]


def _validate_layout(
    layout: dict[str, Any] | None,
) -> tuple[dict[str, Any], list[str]]:
    """Validate dashboard layout metadata and return ``(layout, errors)``."""
    if layout is None:
        return dict(DEFAULT_LAYOUT), []

    if not isinstance(layout, dict):
        return dict(DEFAULT_LAYOUT), ["Layout must be a dict"]

    errors: list[str] = []
    layout_type = layout.get("type")
    if not isinstance(layout_type, str) or layout_type not in VALID_LAYOUT_TYPES:
        errors.append(
            f"Invalid layout type {layout_type!r}; must be one of "
            f"{sorted(VALID_LAYOUT_TYPES)}"
        )

    validated: dict[str, Any] = {"type": layout_type} if not errors else dict(DEFAULT_LAYOUT)

    for int_key in ("columns", "max_columns"):
        if int_key in layout and layout[int_key] is not None:
            val = layout[int_key]
            if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
                errors.append(f"Layout '{int_key}' must be a positive integer")
            else:
                validated[int_key] = val

    return validated, errors


def validate_dashboard(
    hass: HomeAssistant,
    cards: Any,
    layout: dict[str, Any] | None = None,
) -> DashboardValidationResult:
    """Atomically validate the full dashboard card list and layout.

    If any card or the layout fails validation, returns ``valid=False`` with
    ``cards=[]`` and all accumulated errors.
    """
    if not isinstance(cards, list):
        return DashboardValidationResult(
            valid=False,
            cards=[],
            layout=dict(DEFAULT_LAYOUT),
            errors=["Dashboard 'cards' must be a list"],
        )

    if len(cards) > MAX_CARDS:
        return DashboardValidationResult(
            valid=False,
            cards=[],
            layout=dict(DEFAULT_LAYOUT),
            errors=[
                f"Dashboard exceeds maximum card count of {MAX_CARDS} (got {len(cards)})"
            ],
        )

    validated_layout, layout_errors = _validate_layout(layout)
    errors: list[str] = list(layout_errors)
    warnings: list[str] = []
    validated_cards: list[dict[str, Any]] = []

    for idx, card in enumerate(cards):
        result = validate_card(hass, card)
        warnings.extend(result.warnings)
        if not result.valid or result.card is None:
            for err in result.errors:
                errors.append(f"Card {idx}: {err}")
        else:
            validated_cards.append(result.card)

    if errors:
        return DashboardValidationResult(
            valid=False,
            cards=[],
            layout=dict(DEFAULT_LAYOUT),
            errors=errors,
            warnings=warnings,
        )

    return DashboardValidationResult(
        valid=True,
        cards=validated_cards,
        layout=validated_layout,
        errors=[],
        warnings=warnings,
    )
