"""Compact Lovelace YAML/JSON reference material injected into agent prompts.

Provides grounded, accurate card schemas and layout rules so conversation
agents rely on documented Home Assistant Lovelace syntax rather than
hallucinating card types, container properties, or config keys.
"""

from __future__ import annotations

LOVELACE_REFERENCE_PROMPT: str = """LOVELACE CARD & LAYOUT REFERENCE (follow these exact schemas):
- Entity/Area/Device IDs: Copy every `entity_id`, `area_id`, and `device_id` CHARACTER-FOR-CHARACTER from the context below. Never invent, abbreviate, or prepend area names to an `entity_id`.
- Section Headers (rendered full-width above the cards that follow):
  - Core heading: `{"type": "heading", "heading": "Section Title", "icon": "mdi:home"}`
  - Bubble separator (if installed): `{"type": "custom:bubble-card", "card_type": "separator", "name": "Section Title", "icon": "mdi:speaker"}`
- Container / Grouping Cards (ONLY these accept nested `"cards"` or `"card"`):
  - `{"type": "vertical-stack", "cards": [...]}`
  - `{"type": "horizontal-stack", "cards": [...]}`
  - `{"type": "grid", "columns": 2, "square": false, "cards": [...]}`
  - `{"type": "conditional", "conditions": [{"condition": "state", "entity": "<entity_id>", "state": "on"}], "card": {...}}`
  - NEVER invent `"collapsible"` or put a `"cards"` array inside non-container cards.
- Core Built-in Cards:
  - `tile`: `{"type": "tile", "entity": "<entity_id>", "name": "Optional Label"}` (great default for lights, switches, fans, locks, sensors, covers)
  - `entities`: `{"type": "entities", "title": "Title", "entities": ["<entity_id>", {"entity": "<entity_id>", "name": "Label"}]}`
  - `thermostat`: `{"type": "thermostat", "entity": "climate.<id>"}`
  - `media-control`: `{"type": "media-control", "entity": "media_player.<id>"}`
  - `weather-forecast`: `{"type": "weather-forecast", "entity": "weather.<id>", "forecast_type": "daily"}`
  - `history-graph`: `{"type": "history-graph", "title": "Title", "hours_to_show": 24, "entities": ["sensor.<id>"]}`
  - `sensor`: `{"type": "sensor", "entity": "sensor.<id>", "graph": "line"}`
  - `gauge`: `{"type": "gauge", "entity": "sensor.<id>", "min": 0, "max": 100}`
  - `markdown`: `{"type": "markdown", "title": "Title", "content": "Plain text or markdown"}`
  - `area`: `{"type": "area", "area": "<area_id>"}` (prefer `custom:area-card` when installed)"""
