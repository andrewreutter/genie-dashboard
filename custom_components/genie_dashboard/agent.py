"""Agent orchestration for prompt-driven dashboard generation and suggestions.

Coordinates Home Assistant conversation agents, Home Assistant context gathering
(areas, entities, current dashboard state, and discovered custom/HACS cards),
Tier 1 Lovelace validation/sanitization, revision persistence, and live
streaming events.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
import inspect
import json
import re
from typing import TYPE_CHECKING, Any, Callable

from .card_discovery import (
    DiscoveredCard,
    async_discover_custom_cards,
    format_discovered_cards_for_prompt,
)
from .const import (
    CONF_DEFAULT_AGENT_ID,
    CONF_TITLE,
    DATA_ENTRIES,
    DEFAULT_LAYOUT,
    DOMAIN,
    ERR_AGENT_ERROR,
    ERR_NOT_FOUND,
    ERR_VALIDATION_FAILED,
    EVENT_CARD_ADDED,
    EVENT_CARD_UPDATED,
    EVENT_CARDS_REPLACED,
    EVENT_DONE,
    EVENT_ERROR,
    EVENT_MESSAGE,
    EVENT_STATUS,
    GenieEntryRuntime,
    get_entry_config,
)
from .lovelace_reference import LOVELACE_REFERENCE_PROMPT
from .validator import validate_dashboard

if TYPE_CHECKING:
    from .storage import DashboardRevision

_CODE_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)
_LEADING_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")


class GenieAgentError(Exception):
    """Base exception for Genie Dashboard agent orchestration errors."""

    code: str = ERR_AGENT_ERROR
    message: str

    def __init__(self, message: str, *, code: str | None = None) -> None:
        self.message = message
        if code is not None:
            self.code = code
        super().__init__(message)


class EntryNotFoundError(GenieAgentError):
    """Raised when the requested dashboard config entry is not loaded."""

    code: str = ERR_NOT_FOUND

    def __init__(self, message: str) -> None:
        super().__init__(message, code=ERR_NOT_FOUND)


class ValidationFailedError(GenieAgentError):
    """Raised when agent-produced dashboard mutations fail Tier 1 validation."""

    code: str = ERR_VALIDATION_FAILED
    errors: list[str]

    def __init__(self, message: str, *, errors: list[str] | None = None) -> None:
        self.errors = list(errors) if errors else []
        super().__init__(message, code=ERR_VALIDATION_FAILED)


class AgentExecutionError(GenieAgentError):
    """Raised when invoking or parsing a Home Assistant conversation agent fails."""

    code: str = ERR_AGENT_ERROR

    def __init__(self, message: str) -> None:
        super().__init__(message, code=ERR_AGENT_ERROR)


@dataclass(slots=True)
class PromptResult:
    """Result returned after executing a user prompt against a conversation agent."""

    assistant_message: str
    mutated: bool = False
    cards: list[dict[str, Any]] = field(default_factory=list)
    layout: dict[str, Any] = field(default_factory=lambda: dict(DEFAULT_LAYOUT))
    revision: DashboardRevision | None = None
    state: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _decode_first_json_dict(text: str) -> dict[str, Any] | None:
    """Scan ``text`` for the first valid JSON object using ``raw_decode``."""
    decoder = json.JSONDecoder()
    idx = 0
    length = len(text)
    while idx < length:
        brace_pos = text.find("{", idx)
        if brace_pos == -1:
            return None
        try:
            obj, _end = decoder.raw_decode(text, brace_pos)
        except json.JSONDecodeError:
            idx = brace_pos + 1
            continue
        if isinstance(obj, dict):
            return obj
        idx = brace_pos + 1
    return None


def extract_json_payload(text: str) -> dict[str, Any]:
    """Extract a JSON object from raw JSON, markdown fences, or prose-wrapped text.

    Raises ``AgentExecutionError`` if no valid JSON object can be extracted.
    """
    if not isinstance(text, str) or not text.strip():
        raise AgentExecutionError("Conversation agent returned an empty response.")

    stripped = text.strip()

    # 1. Direct JSON object.
    try:
        parsed = json.loads(stripped)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # 2. Markdown code fences (```json ... ``` or ``` ... ```).
    for match in _CODE_FENCE_RE.finditer(stripped):
        fenced = match.group(1).strip()
        if not fenced:
            continue
        try:
            parsed = json.loads(fenced)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            decoded = _decode_first_json_dict(fenced)
            if decoded is not None:
                return decoded

    # 3. Prose-wrapped JSON object.
    decoded = _decode_first_json_dict(stripped)
    if decoded is not None:
        return decoded

    raise AgentExecutionError(
        "Could not extract a valid JSON object from the conversation agent response."
    )


def _extract_speech_text(response: Any) -> str:
    """Extract plain speech text from a HA ConversationResult or service response dict."""
    if response is None:
        return ""

    if isinstance(response, str):
        return response.strip()

    if isinstance(response, dict):
        # Standard conversation.process response:
        # {"response": {"speech": {"plain": {"speech": "..."}}}}
        inner = response.get("response")
        if isinstance(inner, dict):
            speech = inner.get("speech")
            if isinstance(speech, dict):
                plain = speech.get("plain")
                if isinstance(plain, dict) and isinstance(plain.get("speech"), str):
                    return plain["speech"].strip()
                if isinstance(plain, str):
                    return plain.strip()
        speech = response.get("speech")
        if isinstance(speech, dict):
            plain = speech.get("plain")
            if isinstance(plain, dict) and isinstance(plain.get("speech"), str):
                return plain["speech"].strip()
            if isinstance(plain, str):
                return plain.strip()
        if isinstance(response.get("text"), str):
            return response["text"].strip()
        return ""

    # Home Assistant ConversationResult object: result.response.speech["plain"]["speech"]
    inner_obj = getattr(response, "response", None)
    if inner_obj is not None:
        speech_obj = getattr(inner_obj, "speech", None)
        if isinstance(speech_obj, dict):
            plain = speech_obj.get("plain")
            if isinstance(plain, dict) and isinstance(plain.get("speech"), str):
                return plain["speech"].strip()
            if isinstance(plain, str):
                return plain.strip()

    return ""


def _extract_suggestion_text(raw_text: str) -> str:
    """Extract a single clean suggestion string from JSON or plain text."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise AgentExecutionError("Conversation agent returned an empty suggestion.")

    # Check if the agent wrapped the suggestion in JSON {"suggestion": "..."}.
    try:
        payload = extract_json_payload(raw_text)
    except AgentExecutionError:
        payload = None

    if isinstance(payload, dict):
        for key in ("suggestion", "prompt", "text"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                return val.strip().strip("\"'`").strip()

    cleaned = raw_text.strip()
    fence_match = _CODE_FENCE_RE.search(cleaned)
    if fence_match:
        fenced = fence_match.group(1).strip()
        if fenced:
            cleaned = fenced

    # Take the first non-empty line if the model returned multiple lines/bullets.
    lines = [line.strip() for line in cleaned.splitlines() if line.strip()]
    if not lines:
        raise AgentExecutionError("Conversation agent returned an empty suggestion.")

    candidate = _LEADING_BULLET_RE.sub("", lines[0]).strip()
    candidate = candidate.strip("\"'`").strip()
    if not candidate:
        raise AgentExecutionError("Conversation agent returned an empty suggestion.")
    return candidate


def _collect_referenced_entities(cards: list[dict[str, Any]]) -> set[str]:
    """Collect entity IDs currently referenced anywhere in a card list."""
    referenced: set[str] = set()

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            single = node.get("entity")
            if isinstance(single, str) and single.strip():
                referenced.add(single.strip())
            entities = node.get("entities")
            if isinstance(entities, list):
                for item in entities:
                    if isinstance(item, str) and item.strip():
                        referenced.add(item.strip())
                    elif isinstance(item, dict):
                        ent = item.get("entity")
                        if isinstance(ent, str) and ent.strip():
                            referenced.add(ent.strip())
            for nested_key in ("card", "cards", "elements"):
                if nested_key in node:
                    _walk(node[nested_key])
        elif isinstance(node, list):
            for child in node:
                _walk(child)

    _walk(cards)
    return referenced


def _collect_referenced_areas(cards: list[dict[str, Any]]) -> set[str]:
    """Collect area IDs/names currently referenced in a card list."""
    referenced: set[str] = set()

    def _walk(node: Any) -> None:
        if isinstance(node, dict):
            area = node.get("area") or node.get("area_id")
            if isinstance(area, str) and area.strip():
                referenced.add(area.strip().lower())
            for nested_key in ("card", "cards", "elements"):
                if nested_key in node:
                    _walk(node[nested_key])
        elif isinstance(node, list):
            for child in node:
                _walk(child)

    _walk(cards)
    return referenced


class GenieAgentOrchestrator:
    """Coordinates HA conversation agents, card discovery, validation, and streaming."""

    def __init__(self, hass: Any) -> None:
        """Initialize the orchestrator with the Home Assistant instance."""
        self.hass = hass

    def _get_runtime(self, entry_id: str) -> GenieEntryRuntime:
        """Look up the runtime object for ``entry_id`` or raise ``EntryNotFoundError``."""
        hass_data = getattr(self.hass, "data", None)
        if not isinstance(hass_data, dict):
            raise EntryNotFoundError(f"Genie Dashboard entry '{entry_id}' not found.")

        domain_data = hass_data.get(DOMAIN)
        if not isinstance(domain_data, dict):
            raise EntryNotFoundError(f"Genie Dashboard entry '{entry_id}' not found.")

        entries = domain_data.get(DATA_ENTRIES)
        if not isinstance(entries, dict) or entry_id not in entries:
            raise EntryNotFoundError(f"Genie Dashboard entry '{entry_id}' not found.")

        return entries[entry_id]

    def _get_area_registry(self) -> Any:
        """Return Home Assistant's area registry if available."""
        try:
            from homeassistant.helpers import area_registry as ar

            registry = ar.async_get(self.hass)
            if registry is not None:
                return registry
        except Exception:
            pass

        hass_data = getattr(self.hass, "data", None)
        if isinstance(hass_data, dict):
            return hass_data.get("area_registry")
        return None

    def _get_entity_registry(self) -> Any:
        """Return Home Assistant's entity registry if available."""
        try:
            from homeassistant.helpers import entity_registry as er

            registry = er.async_get(self.hass)
            if registry is not None:
                return registry
        except Exception:
            pass

        hass_data = getattr(self.hass, "data", None)
        if isinstance(hass_data, dict):
            return hass_data.get("entity_registry")
        return None

    def _get_device_registry(self) -> Any:
        """Return Home Assistant's device registry if available."""
        try:
            from homeassistant.helpers import device_registry as dr

            registry = dr.async_get(self.hass)
            if registry is not None:
                return registry
        except Exception:
            pass

        hass_data = getattr(self.hass, "data", None)
        if isinstance(hass_data, dict):
            return hass_data.get("device_registry")
        return None

    @staticmethod
    def _extract_areas(area_registry: Any) -> list[dict[str, str]]:
        """Normalize areas from an HA AreaRegistry or fallback container."""
        if area_registry is None:
            return []

        raw_areas: Any = None
        list_fn = getattr(area_registry, "async_list_areas", None)
        if callable(list_fn):
            try:
                raw_areas = list_fn()
            except Exception:
                raw_areas = None

        if raw_areas is None:
            areas_attr = getattr(area_registry, "areas", None)
            if isinstance(areas_attr, dict):
                raw_areas = areas_attr.values()
            elif isinstance(area_registry, dict):
                raw_areas = area_registry.values()
            elif isinstance(area_registry, (list, tuple)):
                raw_areas = area_registry

        if raw_areas is None:
            return []

        areas: list[dict[str, str]] = []
        for item in raw_areas:
            if isinstance(item, dict):
                area_id = item.get("id") or item.get("area_id")
                name = item.get("name") or area_id
            else:
                area_id = getattr(item, "id", None) or getattr(item, "area_id", None)
                name = getattr(item, "name", None) or area_id
            if isinstance(area_id, str) and area_id.strip():
                areas.append(
                    {
                        "id": area_id.strip(),
                        "name": str(name).strip() if name else area_id.strip(),
                    }
                )
        return areas

    @staticmethod
    def _lookup_registry_entry(registry: Any, key: str, mapping_attr: str) -> Any:
        """Look up an entry in an entity or device registry."""
        if registry is None or not key:
            return None

        getter = getattr(registry, "async_get", None)
        if callable(getter):
            try:
                result = getter(key)
                if result is not None:
                    return result
            except Exception:
                pass

        mapping = getattr(registry, mapping_attr, None)
        if isinstance(mapping, dict):
            return mapping.get(key)
        if isinstance(registry, dict):
            return registry.get(key)
        return None

    def _resolve_entity_metadata(
        self,
        entity_id: str,
        attributes: dict[str, Any],
        entity_registry: Any,
        device_registry: Any,
    ) -> tuple[str | None, str | None, str | None]:
        """Resolve an entity's ``(area_id, device_id, device_name)`` via registries."""
        area_id: str | None = None
        device_id: str | None = None
        device_name: str | None = None

        reg_entry = self._lookup_registry_entry(entity_registry, entity_id, "entities")
        if reg_entry is not None:
            raw_area = (
                reg_entry.get("area_id")
                if isinstance(reg_entry, dict)
                else getattr(reg_entry, "area_id", None)
            )
            if isinstance(raw_area, str) and raw_area.strip():
                area_id = raw_area.strip()

            raw_device_id = (
                reg_entry.get("device_id")
                if isinstance(reg_entry, dict)
                else getattr(reg_entry, "device_id", None)
            )
            if isinstance(raw_device_id, str) and raw_device_id.strip():
                device_id = raw_device_id.strip()
                device_entry = self._lookup_registry_entry(
                    device_registry, device_id, "devices"
                )
                if device_entry is not None:
                    if area_id is None:
                        dev_area = (
                            device_entry.get("area_id")
                            if isinstance(device_entry, dict)
                            else getattr(device_entry, "area_id", None)
                        )
                        if isinstance(dev_area, str) and dev_area.strip():
                            area_id = dev_area.strip()

                    raw_dev_name = (
                        device_entry.get("name_by_user") or device_entry.get("name")
                        if isinstance(device_entry, dict)
                        else getattr(device_entry, "name_by_user", None)
                        or getattr(device_entry, "name", None)
                    )
                    if isinstance(raw_dev_name, str) and raw_dev_name.strip():
                        device_name = raw_dev_name.strip()

        if area_id is None:
            attr_area = attributes.get("area_id")
            if isinstance(attr_area, str) and attr_area.strip():
                area_id = attr_area.strip()

        return area_id, device_id, device_name

    def _resolve_entity_area_id(
        self,
        entity_id: str,
        attributes: dict[str, Any],
        entity_registry: Any,
        device_registry: Any,
    ) -> str | None:
        """Resolve an entity's ``area_id`` via entity/device registries or state attributes."""
        area_id, _device_id, _device_name = self._resolve_entity_metadata(
            entity_id, attributes, entity_registry, device_registry
        )
        return area_id

    def _get_all_states(self) -> list[Any]:
        """Fetch all Home Assistant states safely."""
        states = getattr(self.hass, "states", None)
        if states is None:
            return []

        for method_name in ("async_all", "all"):
            fn = getattr(states, method_name, None)
            if callable(fn):
                try:
                    result = fn()
                    if isinstance(result, (list, tuple)):
                        return list(result)
                    if result is not None:
                        return list(result)
                except Exception:
                    continue
        return []

    async def async_gather_context(self, entry_id: str) -> dict[str, Any]:
        """Gather Home Assistant areas, entities, dashboard state, and custom cards."""
        runtime = self._get_runtime(entry_id)

        area_registry = self._get_area_registry()
        entity_registry = self._get_entity_registry()
        device_registry = self._get_device_registry()

        areas = self._extract_areas(area_registry)
        area_name_by_id: dict[str, str] = {a["id"]: a["name"] for a in areas}

        entities: list[dict[str, Any]] = []
        entities_by_area: dict[str, list[dict[str, Any]]] = {}
        entities_by_domain: dict[str, list[dict[str, Any]]] = {}
        assist_satellite_devices: list[dict[str, Any]] = []
        seen_satellite_device_ids: set[str] = set()

        for state_obj in self._get_all_states():
            if isinstance(state_obj, dict):
                entity_id = state_obj.get("entity_id")
                state_val = state_obj.get("state")
                attrs = state_obj.get("attributes") or {}
            else:
                entity_id = getattr(state_obj, "entity_id", None)
                state_val = getattr(state_obj, "state", None)
                attrs = getattr(state_obj, "attributes", None) or {}

            if not isinstance(entity_id, str) or "." not in entity_id:
                continue

            attributes = dict(attrs) if isinstance(attrs, dict) else {}
            domain = entity_id.split(".", 1)[0]
            friendly_name = attributes.get("friendly_name") or entity_id
            area_id, device_id, device_name = self._resolve_entity_metadata(
                entity_id, attributes, entity_registry, device_registry
            )
            area_name = area_name_by_id.get(area_id) if area_id else None

            entity_info: dict[str, Any] = {
                "entity_id": entity_id,
                "domain": domain,
                "state": str(state_val) if state_val is not None else "unknown",
                "name": str(friendly_name),
                "area_id": area_id,
                "area_name": area_name,
                "device_id": device_id,
            }
            entities.append(entity_info)

            if domain == "assist_satellite" and device_id and device_id not in seen_satellite_device_ids:
                seen_satellite_device_ids.add(device_id)
                assist_satellite_devices.append(
                    {
                        "device_id": device_id,
                        "device_name": device_name or str(friendly_name),
                        "entity_id": entity_id,
                        "area_id": area_id,
                        "area_name": area_name,
                    }
                )

            area_bucket = area_name or area_id or "Unassigned"
            entities_by_area.setdefault(area_bucket, []).append(entity_info)
            entities_by_domain.setdefault(domain, []).append(entity_info)

        snapshot = runtime.store.get_snapshot()
        discovered_cards: list[DiscoveredCard] = await async_discover_custom_cards(self.hass)
        discovered_cards_prompt = format_discovered_cards_for_prompt(discovered_cards)

        cfg = get_entry_config(runtime.entry)
        title = cfg.get(CONF_TITLE, getattr(runtime.entry, "title", "Genie Dashboard"))

        return {
            "entry_id": entry_id,
            "title": title,
            "areas": areas,
            "assist_satellite_devices": assist_satellite_devices,
            "entities": entities,
            "entities_by_area": entities_by_area,
            "entities_by_domain": entities_by_domain,
            "current_cards": snapshot.cards,
            "current_layout": snapshot.layout,
            "discovered_cards": discovered_cards,
            "discovered_cards_prompt": discovered_cards_prompt,
        }

    async def _async_call_ai_task(
        self,
        prompt_text: str,
        *,
        entity_id: str,
    ) -> str:
        """Invoke a Home Assistant ``ai_task.generate_data`` entity and return its text."""
        services = getattr(self.hass, "services", None)
        async_call = getattr(services, "async_call", None)
        if not callable(async_call):
            raise AgentExecutionError("Home Assistant AI task service is unavailable.")

        try:
            result = async_call(
                "ai_task",
                "generate_data",
                {
                    "entity_id": entity_id,
                    "task_name": "Genie Dashboard",
                    "instructions": prompt_text,
                },
                blocking=True,
                return_response=True,
            )
            if inspect.isawaitable(result):
                result = await result
        except GenieAgentError:
            raise
        except Exception as exc:
            raise AgentExecutionError(f"AI task agent failed: {exc}") from exc

        data = result.get("data") if isinstance(result, dict) else getattr(result, "data", None)
        if isinstance(data, str) and data.strip():
            return data.strip()
        if isinstance(data, (dict, list)):
            return json.dumps(data, ensure_ascii=False)
        raise AgentExecutionError("AI task agent returned an empty response.")

    async def async_call_agent(
        self,
        prompt_text: str,
        *,
        agent_id: str | None = None,
    ) -> str:
        """Invoke a Home Assistant conversation or AI task agent and return its plain text."""
        if isinstance(agent_id, str) and agent_id.startswith("ai_task."):
            return await self._async_call_ai_task(prompt_text, entity_id=agent_id)

        async_converse: Any = None
        ha_context_cls: Any = None
        try:
            from homeassistant.components import conversation as ha_conversation

            async_converse = getattr(ha_conversation, "async_converse", None)
        except ImportError:
            async_converse = None

        if callable(async_converse):
            try:
                from homeassistant.core import Context

                ha_context_cls = Context
            except ImportError:
                ha_context_cls = None

            try:
                language = getattr(getattr(self.hass, "config", None), "language", None)
                result = async_converse(
                    hass=self.hass,
                    text=prompt_text,
                    conversation_id=None,
                    context=ha_context_cls() if ha_context_cls is not None else None,
                    language=language,
                    agent_id=agent_id,
                )
                if inspect.isawaitable(result):
                    result = await result
            except GenieAgentError:
                raise
            except Exception as exc:
                raise AgentExecutionError(f"Conversation agent failed: {exc}") from exc

            speech = _extract_speech_text(result)
            if not speech:
                raise AgentExecutionError("Conversation agent returned an empty response.")
            return speech

        services = getattr(self.hass, "services", None)
        async_call = getattr(services, "async_call", None)
        if not callable(async_call):
            raise AgentExecutionError("Home Assistant conversation service is unavailable.")

        service_data: dict[str, Any] = {"text": prompt_text}
        if agent_id:
            service_data["agent_id"] = agent_id

        try:
            result = async_call(
                "conversation",
                "process",
                service_data,
                blocking=True,
                return_response=True,
            )
            if inspect.isawaitable(result):
                result = await result
        except GenieAgentError:
            raise
        except Exception as exc:
            raise AgentExecutionError(f"Conversation agent failed: {exc}") from exc

        speech = _extract_speech_text(result)
        if not speech:
            raise AgentExecutionError("Conversation agent returned an empty response.")
        return speech

    @staticmethod
    def _build_prompt_text(context: dict[str, Any], user_prompt: str) -> str:
        """Compose the full structured prompt sent to the conversation agent."""
        areas_text = (
            json.dumps(context["areas"], ensure_ascii=False)
            if context["areas"]
            else "[]"
        )
        satellite_devices = context.get("assist_satellite_devices") or []
        satellite_devices_section = (
            f"ASSIST SATELLITE DEVICES: {json.dumps(satellite_devices, ensure_ascii=False)}\n"
            if satellite_devices
            else ""
        )

        # Summarize entities by area and domain concisely for the prompt.
        by_area_summary: dict[str, list[str]] = {}
        for area_label, items in context["entities_by_area"].items():
            formatted_items: list[str] = []
            for item in items:
                if item.get("domain") == "assist_satellite" and item.get("device_id"):
                    formatted_items.append(
                        f"{item['entity_id']} ({item['name']}: {item['state']}, device_id={item['device_id']})"
                    )
                else:
                    formatted_items.append(
                        f"{item['entity_id']} ({item['name']}: {item['state']})"
                    )
            by_area_summary[area_label] = formatted_items

        by_domain_summary: dict[str, list[str]] = {
            domain: [item["entity_id"] for item in items]
            for domain, items in context["entities_by_domain"].items()
        }

        current_cards_json = json.dumps(context["current_cards"], ensure_ascii=False)
        current_layout_json = json.dumps(context["current_layout"], ensure_ascii=False)

        return (
            "You are Genie Dashboard, a Home Assistant Lovelace dashboard builder.\n\n"
            "STRICT SANDBOXING RULES (Tier 1 Declarative Lovelace ONLY):\n"
            "- Return ONLY declarative JSON-serializable Lovelace card configs.\n"
            "- NEVER include raw HTML, <script> tags, javascript:/vbscript:/data:text/html URLs, "
            "eval(), new Function(), inline event handlers (onclick/onerror/etc.), or banned "
            "script/HTML cards (e.g. custom:html-card, custom:html-template-card, "
            "custom:config-template-card).\n"
            "- Only reference real entity_ids, area_ids, and device_ids from the Home Assistant context below.\n\n"
            "CUSTOM & HACS CARD PREFERENCE:\n"
            f"{context['discovered_cards_prompt']}\n"
            "- Whenever installed, strongly prefer custom/HACS cards such as `custom:area-card` "
            "(for room/area overviews, using `\"area\": \"<area_id>\"`), `custom:kiosk-satellite-card` "
            "(for assist_satellite devices, using `\"device\": \"<device_id>\"` from ASSIST SATELLITE DEVICES), "
            "and other discovered custom cards over generic core Lovelace cards.\n\n"
            f"{LOVELACE_REFERENCE_PROMPT}\n\n"
            "REQUIRED OUTPUT FORMAT:\n"
            "Respond with a single JSON object (no extra commentary outside JSON):\n"
            "{\n"
            '  "assistant_message": "Concise summary of what changed, or answer to a question",\n'
            '  "operations": [\n'
            '    {"op": "add", "card": {"type": "..."}, "index": 0},\n'
            '    {"op": "update", "index": 0, "card": {"type": "..."}},\n'
            '    {"op": "remove", "index": 0},\n'
            '    {"op": "replace", "cards": [...], "layout": {"type": "masonry"}},\n'
            '    {"op": "set_layout", "layout": {"type": "grid", "columns": 2}}\n'
            "  ],\n"
            '  "layout": {"type": "masonry"},\n'
            '  "status_steps": ["Optional short progress updates"]\n'
            "}\n"
            '- For read-only questions that do not modify the dashboard, return `"operations": []` '
            'and put your answer in `"assistant_message"`.\n'
            '- Omit `"layout"` if you are not changing the dashboard layout.\n\n'
            f"DASHBOARD TITLE: {context['title']}\n"
            f"CURRENT LAYOUT: {current_layout_json}\n"
            f"CURRENT CARDS (0-indexed): {current_cards_json}\n"
            f"HOME ASSISTANT AREAS: {areas_text}\n"
            f"{satellite_devices_section}"
            f"ENTITIES BY AREA: {json.dumps(by_area_summary, ensure_ascii=False)}\n"
            f"ENTITIES BY DOMAIN: {json.dumps(by_domain_summary, ensure_ascii=False)}\n\n"
            f"USER REQUEST: {user_prompt}"
        )

    @staticmethod
    def _build_suggest_prompt_text(context: dict[str, Any]) -> str:
        """Compose the prompt requesting one novel or missing-entity dashboard suggestion."""
        referenced_entities = _collect_referenced_entities(context["current_cards"])
        referenced_areas = _collect_referenced_areas(context["current_cards"])

        missing_entities = [
            f"{item['entity_id']} ({item['name']}, area={item['area_name'] or item['area_id'] or 'Unassigned'})"
            for item in context["entities"]
            if item["entity_id"] not in referenced_entities
        ]
        missing_areas = [
            f"{area['name']} ({area['id']})"
            for area in context["areas"]
            if area["id"].lower() not in referenced_areas
            and area["name"].lower() not in referenced_areas
        ]

        return (
            "You are Genie Dashboard, an AI assistant for Home Assistant dashboards.\n"
            "Generate ONE concise, actionable, natural-language prompt suggestion that the user "
            "could send next to improve this dashboard.\n"
            "- Focus on a missing room/area, missing assist_satellite or entity, or a novel "
            "useful combination of entities not yet shown.\n"
            "- Prefer installed custom/HACS cards (such as `custom:area-card` or "
            "`custom:kiosk-satellite-card`) when installed and relevant.\n"
            "- Return ONLY the single suggestion sentence (or JSON `{\"suggestion\": \"...\"}`) "
            "with no bullets or extra commentary.\n\n"
            f"{context['discovered_cards_prompt']}\n\n"
            f"DASHBOARD TITLE: {context['title']}\n"
            f"CURRENT CARDS: {json.dumps(context['current_cards'], ensure_ascii=False)}\n"
            f"MISSING AREAS: {json.dumps(missing_areas, ensure_ascii=False)}\n"
            f"MISSING ENTITIES: {json.dumps(missing_entities, ensure_ascii=False)}\n"
        )

    @staticmethod
    def _apply_operations(
        payload: dict[str, Any],
        current_cards: list[dict[str, Any]],
        current_layout: dict[str, Any],
    ) -> tuple[
        Any,
        Any,
        list[tuple[str, int, int]],
        list[int],
        bool,
    ]:
        """Apply structured agent operations to ``(current_cards, current_layout)``.

        Returns ``(candidate_cards, candidate_layout, incremental_ops, card_tokens, pure_incremental)``
        where ``incremental_ops`` is a list of ``(event_type, index, token)`` tuples.
        Raises ``ValidationFailedError`` for malformed operations or out-of-range indices.
        """
        candidate_cards: Any = copy.deepcopy(current_cards)
        candidate_layout: Any = copy.deepcopy(current_layout)
        next_token = 0
        card_tokens: list[int] = []
        for _ in candidate_cards:
            card_tokens.append(next_token)
            next_token += 1

        incremental_ops: list[tuple[str, int, int]] = []
        pure_incremental = True
        overwritten_tokens: set[int] = set()

        raw_ops = payload.get("operations")
        if raw_ops is None and "cards" in payload:
            # Graceful fallback when agent returns top-level "cards" without "operations".
            candidate_cards = copy.deepcopy(payload["cards"])
            card_tokens = []
            pure_incremental = False
        elif raw_ops is not None:
            if not isinstance(raw_ops, list):
                raise ValidationFailedError(
                    "Agent 'operations' field must be a list.",
                    errors=["Agent 'operations' field must be a list."],
                )

            for op_idx, op_item in enumerate(raw_ops):
                if not isinstance(op_item, dict):
                    msg = f"Operation {op_idx} must be a dict."
                    raise ValidationFailedError(msg, errors=[msg])

                verb_raw = op_item.get("op") or op_item.get("action") or op_item.get("type")
                verb = verb_raw.strip().lower() if isinstance(verb_raw, str) else ""

                if verb == "add":
                    if "card" not in op_item:
                        msg = f"Operation {op_idx} ('add') is missing required 'card' field."
                        raise ValidationFailedError(msg, errors=[msg])
                    card = copy.deepcopy(op_item["card"])
                    raw_index = op_item.get("index")
                    if raw_index is None:
                        insert_idx = len(candidate_cards)
                    elif isinstance(raw_index, bool) or not isinstance(raw_index, int):
                        msg = f"Operation {op_idx} ('add') has invalid 'index'."
                        raise ValidationFailedError(msg, errors=[msg])
                    else:
                        insert_idx = max(0, min(raw_index, len(candidate_cards)))

                    tok = next_token
                    next_token += 1
                    candidate_cards.insert(insert_idx, card)
                    card_tokens.insert(insert_idx, tok)
                    incremental_ops.append((EVENT_CARD_ADDED, insert_idx, tok))

                elif verb == "update":
                    if "card" not in op_item:
                        msg = f"Operation {op_idx} ('update') is missing required 'card' field."
                        raise ValidationFailedError(msg, errors=[msg])
                    raw_index = op_item.get("index")
                    if (
                        isinstance(raw_index, bool)
                        or not isinstance(raw_index, int)
                        or not (0 <= raw_index < len(candidate_cards))
                    ):
                        msg = f"Operation {op_idx} ('update') index {raw_index!r} is out of range."
                        raise ValidationFailedError(msg, errors=[msg])

                    overwritten_tokens.add(card_tokens[raw_index])
                    tok = next_token
                    next_token += 1
                    candidate_cards[raw_index] = copy.deepcopy(op_item["card"])
                    card_tokens[raw_index] = tok
                    incremental_ops.append((EVENT_CARD_UPDATED, raw_index, tok))

                elif verb == "remove":
                    raw_index = op_item.get("index")
                    if (
                        isinstance(raw_index, bool)
                        or not isinstance(raw_index, int)
                        or not (0 <= raw_index < len(candidate_cards))
                    ):
                        msg = f"Operation {op_idx} ('remove') index {raw_index!r} is out of range."
                        raise ValidationFailedError(msg, errors=[msg])
                    candidate_cards.pop(raw_index)
                    card_tokens.pop(raw_index)
                    pure_incremental = False

                elif verb == "replace":
                    if "cards" not in op_item:
                        msg = f"Operation {op_idx} ('replace') is missing required 'cards' field."
                        raise ValidationFailedError(msg, errors=[msg])
                    candidate_cards = copy.deepcopy(op_item["cards"])
                    card_tokens = []
                    if "layout" in op_item and op_item["layout"] is not None:
                        candidate_layout = copy.deepcopy(op_item["layout"])
                    pure_incremental = False

                elif verb == "set_layout":
                    if "layout" not in op_item:
                        msg = f"Operation {op_idx} ('set_layout') is missing required 'layout' field."
                        raise ValidationFailedError(msg, errors=[msg])
                    candidate_layout = copy.deepcopy(op_item["layout"])
                    pure_incremental = False

                else:
                    msg = f"Operation {op_idx} has unsupported verb {verb_raw!r}."
                    raise ValidationFailedError(msg, errors=[msg])

        if "layout" in payload and payload["layout"] is not None:
            candidate_layout = copy.deepcopy(payload["layout"])
            if candidate_layout != current_layout:
                pure_incremental = False

        # If an earlier incremental op's card was later overwritten in the same turn,
        # emit a clean cards_replaced snapshot instead of replaying stale intermediate cards.
        if pure_incremental and any(tok in overwritten_tokens for _, _, tok in incremental_ops):
            pure_incremental = False

        return candidate_cards, candidate_layout, incremental_ops, card_tokens, pure_incremental

    async def async_run_prompt(
        self,
        entry_id: str,
        prompt: str,
        *,
        agent_id: str | None = None,
        emit_event: Callable[[dict[str, Any]], None] | None = None,
    ) -> PromptResult:
        """Run a user prompt to create, modify, or query a Genie Dashboard."""
        runtime = self._get_runtime(entry_id)
        emit = emit_event if emit_event is not None else runtime.broadcast
        snapshot_before = runtime.store.get_snapshot()
        effective_agent_id = (
            agent_id
            or getattr(snapshot_before, "last_agent_id", None)
            or get_entry_config(runtime.entry).get(CONF_DEFAULT_AGENT_ID)
        )

        emit(
            {
                "type": EVENT_STATUS,
                "message": "Gathering Home Assistant context...",
                "busy": True,
            }
        )
        context = await self.async_gather_context(entry_id)
        current_cards: list[dict[str, Any]] = context["current_cards"]
        current_layout: dict[str, Any] = context["current_layout"]

        full_prompt = self._build_prompt_text(context, prompt)
        emit(
            {
                "type": EVENT_STATUS,
                "message": "Thinking...",
                "busy": True,
            }
        )

        try:
            raw_response = await self.async_call_agent(
                full_prompt, agent_id=effective_agent_id
            )
            payload = extract_json_payload(raw_response)
        except AgentExecutionError as exc:
            emit(
                {
                    "type": EVENT_ERROR,
                    "code": ERR_AGENT_ERROR,
                    "message": str(exc),
                }
            )
            raise

        raw_steps = payload.get("status_steps")
        if isinstance(raw_steps, list):
            for step in raw_steps:
                if isinstance(step, str) and step.strip():
                    emit(
                        {
                            "type": EVENT_STATUS,
                            "message": step.strip(),
                            "busy": True,
                        }
                    )

        raw_message = payload.get("assistant_message")
        assistant_message = (
            raw_message.strip()
            if isinstance(raw_message, str) and raw_message.strip()
            else "Updated the dashboard."
        )
        emit({"type": EVENT_MESSAGE, "text": assistant_message})

        try:
            (
                candidate_cards,
                candidate_layout,
                incremental_ops,
                card_tokens,
                pure_incremental,
            ) = self._apply_operations(payload, current_cards, current_layout)
        except ValidationFailedError as exc:
            emit(
                {
                    "type": EVENT_ERROR,
                    "code": ERR_VALIDATION_FAILED,
                    "message": str(exc),
                }
            )
            raise

        validation = validate_dashboard(self.hass, candidate_cards, candidate_layout)
        if not validation.valid:
            err_msg = "; ".join(validation.errors) or "Dashboard validation failed."
            emit(
                {
                    "type": EVENT_ERROR,
                    "code": ERR_VALIDATION_FAILED,
                    "message": err_msg,
                }
            )
            raise ValidationFailedError(err_msg, errors=validation.errors)

        mutated = (
            validation.cards != current_cards or validation.layout != current_layout
        )

        revision: DashboardRevision | None = None
        if mutated:
            snapshot = await runtime.store.async_push_revision(
                cards=validation.cards,
                layout=validation.layout,
                prompt=prompt,
                agent_id=effective_agent_id,
                assistant_message=assistant_message,
            )
            revision = snapshot.active_revision

            if pure_incremental and incremental_ops and len(card_tokens) == len(validation.cards):
                validated_by_token = {
                    tok: validation.cards[idx] for idx, tok in enumerate(card_tokens)
                }
                for event_type, idx, tok in incremental_ops:
                    emit(
                        {
                            "type": event_type,
                            "index": idx,
                            "card": validated_by_token[tok],
                        }
                    )
            else:
                emit(
                    {
                        "type": EVENT_CARDS_REPLACED,
                        "cards": snapshot.cards,
                        "layout": snapshot.layout,
                        "revision_index": snapshot.current_index,
                        "revision_count": snapshot.revision_count,
                        "can_undo": snapshot.can_undo,
                        "can_redo": snapshot.can_redo,
                    }
                )

        else:
            if effective_agent_id and hasattr(runtime.store, "async_set_last_agent_id"):
                await runtime.store.async_set_last_agent_id(effective_agent_id)

        final_state = runtime.build_dashboard_state(busy_override=False)
        emit(
            {
                "type": EVENT_DONE,
                "state": final_state,
                "assistant_message": assistant_message,
            }
        )

        return PromptResult(
            assistant_message=assistant_message,
            mutated=mutated,
            cards=validation.cards,
            layout=validation.layout,
            revision=revision,
            state=final_state,
            warnings=validation.warnings,
        )

    async def async_suggest(
        self,
        entry_id: str,
        *,
        agent_id: str | None = None,
    ) -> str:
        """Generate a single contextual prompt suggestion for the target dashboard."""
        runtime = self._get_runtime(entry_id)
        snapshot_before = runtime.store.get_snapshot()
        effective_agent_id = (
            agent_id
            or getattr(snapshot_before, "last_agent_id", None)
            or get_entry_config(runtime.entry).get(CONF_DEFAULT_AGENT_ID)
        )

        context = await self.async_gather_context(entry_id)
        suggest_prompt = self._build_suggest_prompt_text(context)
        raw_response = await self.async_call_agent(
            suggest_prompt, agent_id=effective_agent_id
        )
        if effective_agent_id and hasattr(runtime.store, "async_set_last_agent_id"):
            await runtime.store.async_set_last_agent_id(effective_agent_id)
        return _extract_suggestion_text(raw_response)
