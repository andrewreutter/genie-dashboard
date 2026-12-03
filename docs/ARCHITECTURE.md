# Genie Dashboard — Architecture & API Contract

Genie Dashboard is a Home Assistant custom integration (`genie_dashboard`) that lets users create and iteratively evolve declarative Lovelace dashboards using Home Assistant Conversation Agents.

This document is the **single source of truth** for shared paths, lifecycle behavior, persistent storage, the WebSocket API contract, sandboxing invariants, custom card discovery, and repository structure so backend and frontend work can proceed in parallel with zero ambiguity.

---

## 1. Shared Conventions & Paths

| Constant / Concept | Value |
| --- | --- |
| Integration domain | `genie_dashboard` |
| Panel custom element tag | `genie-dashboard-panel` |
| Per-card error boundary tag | `genie-card-boundary` |
| Panel JS bundle path (repo) | `custom_components/genie_dashboard/www/genie-dashboard-panel.js` |
| Panel served HTTP URL | `/genie_dashboard_static/genie-dashboard-panel.js` |
| Static path registration API | `hass.http.async_register_static_paths` |
| Storage key | `genie_dashboard.<entry_id>` |
| Storage file path | `.storage/genie_dashboard.<entry_id>` |
| Storage schema version | `1` |
| Max revisions per dashboard | `50` (FIFO eviction of oldest revisions when exceeded) |

### ConfigEntry Data Fields

Each `ConfigEntry` stores the following `data` dictionary:

| Field | Type | Required | Default / Notes |
| --- | --- | --- | --- |
| `title` | `str` | Yes | Sidebar and panel header title (e.g. `"Living Room"`). |
| `icon` | `str` | Yes | MDI icon name, default `"mdi:magic-staff"`. |
| `url_path` | `str` | Yes | Unique URL slug (e.g. `"genie-living-room"`). Must be unique across all `genie_dashboard` entries. |
| `default_agent_id` | `str \| None` | No | Optional default HA conversation agent ID for this dashboard. |

---

## 2. Integrations-Only Dashboard Creation & Lifecycle

- **1 ConfigEntry = 1 Genie Dashboard.**
- Dashboards are created, configured, and deleted **exclusively** via **Settings → Devices & Services → Add Integration** (`config_flow: true` in `manifest.json`). YAML configuration is not supported.
- **Multiple Genie Dashboards** can coexist cleanly:
  - The config flow validates that `url_path` is a valid slug (lowercase alphanumeric and hyphens, non-empty, not colliding with reserved Home Assistant paths) and enforces uniqueness across all existing `genie_dashboard` config entries.
  - Each entry maintains isolated persistent storage (`.storage/genie_dashboard.<entry_id>`), an isolated per-entry busy lock (`asyncio.Lock`), and an isolated WebSocket subscriber registry.

### `async_setup_entry(hass, entry)`

1. Register the static asset directory `/genie_dashboard_static` → `custom_components/genie_dashboard/www` via `hass.http.async_register_static_paths` (idempotent / guarded so it only registers once across multiple entries).
2. Register all `genie_dashboard/*` WebSocket commands once per Home Assistant runtime.
3. Load (or initialize) the per-entry `DashboardStore` for `genie_dashboard.<entry_id>`, initialize the per-entry `asyncio.Lock`, and initialize the per-entry subscriber set.
4. Register the sidebar panel:

```python
frontend.async_register_built_in_panel(
    hass,
    component_name="custom",
    sidebar_title=title,
    sidebar_icon=icon,
    frontend_url_path=url_path,
    config={
        "_panel_custom": {
            "name": "genie-dashboard-panel",
            "module_url": "/genie_dashboard_static/genie-dashboard-panel.js",
            "embed_iframe": False,
        },
        "entry_id": entry.entry_id,
        "title": title,
    },
    require_admin=False,
)
```

### `async_unload_entry(hass, entry)`

1. Remove the sidebar panel via `frontend.async_remove_panel(hass, url_path)`.
2. Clean up and remove all active WebSocket subscribers associated with `entry.entry_id`.
3. Release and remove entry runtime data (store handle, busy lock, subscriber registry) from `hass.data[DOMAIN]`.

---

## 3. Persistent Storage Schema

Each dashboard persists to `.storage/genie_dashboard.<entry_id>` via `homeassistant.helpers.storage.Store(hass, version=1, key=f"genie_dashboard.{entry_id}")`.

### Version `1` Schema

```json
{
  "entry_id": "01JABC...",
  "current_index": 0,
  "revisions": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "cards": [
        {
          "type": "entities",
          "title": "Living Room Lights",
          "entities": ["light.living_room"]
        }
      ],
      "layout": {
        "type": "grid",
        "columns": 2,
        "max_columns": 4
      },
      "prompt": "Show living room lights",
      "agent_id": "conversation.home_assistant",
      "assistant_message": "Added a Living Room Lights card.",
      "timestamp": "2026-12-03T06:59:00Z"
    }
  ]
}
```

### Field Definitions

- **Top-level (`StoredDashboard`)**:
  - `entry_id: str` — ConfigEntry ID.
  - `current_index: int` — `-1` when the dashboard is empty; otherwise `0 .. len(revisions) - 1`.
  - `revisions: list[DashboardRevision]` — Ordered oldest-to-newest, capped at `50` entries.
- **`DashboardRevision`**:
  - `id: str` — UUID4 string.
  - `cards: list[dict[str, Any]]` — Validated Tier 1 declarative Lovelace card configs.
  - `layout: dict[str, Any]` — Layout metadata, e.g. `{"type": "grid" | "masonry", "columns"?: number, "max_columns"?: number}`.
  - `prompt: str` — The user prompt that produced this revision.
  - `agent_id: str | None` — The conversation agent ID used (or `null` if HA default).
  - `assistant_message: str` — The assistant's summary message for this revision.
  - `timestamp: str` — ISO-8601 UTC timestamp.

### Revision History, Undo & Redo Semantics

- **Initial empty state**: A newly created dashboard starts with `revisions: []` and `current_index: -1`.
  - When `current_index == -1`, the active `cards` is `[]`, active `layout` is `{"type": "masonry"}`, and `last_assistant_message` is `null`.
- **Undo / Redo flags**:
  - `can_undo = current_index >= 0`
  - `can_redo = current_index < len(revisions) - 1`
- **Undo behavior**:
  - Decrements `current_index` by `1`.
  - When `current_index == 0`, undo moves `current_index` to `-1` (reverting the dashboard to the empty state).
  - When `current_index == -1`, undo is a no-op and returns error code `nothing_to_undo`.
- **Redo behavior**:
  - Increments `current_index` by `1`.
  - When `current_index >= len(revisions) - 1`, redo is a no-op and returns error code `nothing_to_redo`.
- **Pushing a new revision**:
  1. If `current_index < len(revisions) - 1`, truncate the redo tail: `revisions = revisions[: current_index + 1]`.
  2. Append the new `DashboardRevision`.
  3. If `len(revisions) > 50`, evict the oldest revisions FIFO (`revisions = revisions[-50:]`).
  4. Set `current_index = len(revisions) - 1`.
  5. Persist to storage immediately.
- **Message-only Q&A turns**:
  - If an agent response does **not** mutate `cards` or `layout`, **no new revision is pushed** (`revisions` and `current_index` remain unchanged), though `assistant_message` is still returned and streamed to the UI.

---

## 4. Exact WebSocket API Contract

All commands use the `genie_dashboard/` prefix.

### Shared Data Types

```ts
export type CardConfig = {
  type: string;
  [key: string]: unknown;
};

export interface LayoutMetadata {
  type: "grid" | "masonry";
  columns?: number;
  max_columns?: number;
}

export interface DashboardState {
  entry_id: string;
  title: string;
  icon: string;
  url_path: string;
  cards: CardConfig[];
  layout: LayoutMetadata;
  revision_index: number; // -1 when empty, else 0..revision_count-1
  revision_count: number;
  can_undo: boolean; // revision_index >= 0
  can_redo: boolean; // revision_index < revision_count - 1
  busy: boolean;
  last_assistant_message: string | null;
  default_agent_id: string | null;
}

export interface AgentInfo {
  agent_id: string;
  name: string;
  is_default: boolean;
}
```

### Standard Error Codes

| Error Code | Meaning |
| --- | --- |
| `not_found` | `entry_id` does not match any loaded Genie Dashboard entry. |
| `busy` | Another prompt operation is currently executing for this `entry_id`. |
| `invalid_prompt` | Prompt string is empty or whitespace-only. |
| `validation_failed` | Agent output failed sandboxing / Tier 1 card validation. |
| `agent_error` | Conversation agent execution failed or requested `agent_id` is unavailable. |
| `nothing_to_undo` | `genie_dashboard/undo` called while `revision_index < 0`. |
| `nothing_to_redo` | `genie_dashboard/redo` called while `revision_index >= revision_count - 1`. |

---

### Command 1: `genie_dashboard/get`

Fetch the current state of a Genie Dashboard.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/get",
    "entry_id": "01JABC..."
  }
  ```
- **Response** (`DashboardState`):
  ```json
  {
    "entry_id": "01JABC...",
    "title": "Living Room",
    "icon": "mdi:magic-staff",
    "url_path": "genie-living-room",
    "cards": [],
    "layout": { "type": "masonry" },
    "revision_index": -1,
    "revision_count": 0,
    "can_undo": false,
    "can_redo": false,
    "busy": false,
    "last_assistant_message": null,
    "default_agent_id": null
  }
  ```
- **Errors**: `not_found`.

---

### Command 2: `genie_dashboard/subscribe`

Subscribe to live streaming updates for a specific dashboard entry.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/subscribe",
    "entry_id": "01JABC..."
  }
  ```
- **Errors**: `not_found`.
- **Pushed Event Messages**:
  1. `status`:
     ```json
     { "type": "status", "message": "Thinking...", "busy": true }
     ```
  2. `message`:
     ```json
     { "type": "message", "text": "Adding a thermostat card for the living room." }
     ```
  3. `card_added`:
     ```json
     { "type": "card_added", "index": 0, "card": { "type": "thermostat", "entity": "climate.living_room" } }
     ```
  4. `card_updated`:
     ```json
     { "type": "card_updated", "index": 0, "card": { "type": "thermostat", "entity": "climate.living_room", "name": "Living Room" } }
     ```
  5. `cards_replaced`:
     ```json
     {
       "type": "cards_replaced",
       "cards": [],
       "layout": { "type": "masonry" },
       "revision_index": -1,
       "revision_count": 1,
       "can_undo": false,
       "can_redo": true
     }
     ```
  6. `done`:
     ```json
     {
       "type": "done",
       "state": { "...DashboardState..." },
       "assistant_message": "Updated the dashboard."
     }
     ```
  7. `error`:
     ```json
     {
       "type": "error",
       "code": "agent_error",
       "message": "Conversation agent timed out."
     }
     ```

---

### Command 3: `genie_dashboard/prompt`

Send a natural-language prompt to evolve or query the dashboard.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/prompt",
    "entry_id": "01JABC...",
    "prompt": "Add a climate card for the living room",
    "agent_id": "conversation.home_assistant"
  }
  ```
  (`agent_id` is optional and may be `null` or omitted to use the entry's `default_agent_id` or Home Assistant's default conversation agent.)
- **Behavior**:
  1. Validate `entry_id` (`not_found`) and non-empty `prompt` (`invalid_prompt`).
  2. Acquire the per-entry busy lock without waiting; if already locked, reject immediately with `busy`.
  3. Broadcast `status` (`busy: true`) to all entry subscribers.
  4. Run the agent orchestrator with current HA context, current cards/layout, and discovered custom/HACS card catalog; stream incremental events (`status`, `message`, `card_added`, `card_updated`, `cards_replaced`).
  5. Validate and sanitize any mutated cards/layout via `validator.py`. If validation fails, broadcast `error` (`validation_failed`) and do not mutate stored state.
  6. Push a new `DashboardRevision` **only if** `cards` or `layout` changed (`mutated: true`). Message-only Q&A responses return `mutated: false` without creating a revision.
  7. Broadcast `done` with the updated `DashboardState` and `assistant_message`, then release the busy lock.
- **Response**:
  ```json
  {
    "assistant_message": "Added a climate card for the living room.",
    "mutated": true,
    "state": { "...DashboardState..." }
  }
  ```
- **Errors**: `not_found`, `invalid_prompt`, `busy`, `validation_failed`, `agent_error`.

---

### Command 4: `genie_dashboard/suggest`

Generate a single novel or missing-from-dashboard prompt suggestion.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/suggest",
    "entry_id": "01JABC...",
    "agent_id": "conversation.home_assistant"
  }
  ```
  (`agent_id` is optional / nullable.)
- **Behavior**:
  - Gathers Home Assistant areas, entities, current dashboard cards, and discovered custom/HACS cards.
  - Queries the conversation agent for **one** concise, actionable prompt suggestion that is novel or covers entities/areas currently missing from the dashboard.
- **Response**:
  ```json
  {
    "suggestion": "Add an area card for the Kitchen with lighting and temperature controls"
  }
  ```
- **Errors**: `not_found`, `agent_error`.

---

### Command 5: `genie_dashboard/undo`

Step backward one revision in dashboard history.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/undo",
    "entry_id": "01JABC..."
  }
  ```
- **Behavior**:
  - Rejects with `busy` if a prompt is currently running for this entry.
  - Rejects with `nothing_to_undo` if `current_index < 0`.
  - Decrements `current_index` (moving from `0` to `-1` for the empty state), persists to storage, and broadcasts `cards_replaced` followed by `done` to subscribers.
- **Response**:
  ```json
  {
    "state": { "...DashboardState..." }
  }
  ```
- **Errors**: `not_found`, `busy`, `nothing_to_undo`.

---

### Command 6: `genie_dashboard/redo`

Step forward one revision in dashboard history.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/redo",
    "entry_id": "01JABC..."
  }
  ```
- **Behavior**:
  - Rejects with `busy` if a prompt is currently running for this entry.
  - Rejects with `nothing_to_redo` if `current_index >= len(revisions) - 1`.
  - Increments `current_index`, persists to storage, and broadcasts `cards_replaced` followed by `done` to subscribers.
- **Response**:
  ```json
  {
    "state": { "...DashboardState..." }
  }
  ```
- **Errors**: `not_found`, `busy`, `nothing_to_redo`.

---

### Command 7: `genie_dashboard/list_agents`

List available Home Assistant conversation agents.

- **Request**:
  ```json
  {
    "type": "genie_dashboard/list_agents"
  }
  ```
- **Response**:
  ```json
  {
    "agents": [
      {
        "agent_id": "conversation.home_assistant",
        "name": "Home Assistant",
        "is_default": true
      }
    ]
  }
  ```
- **Errors**: None under normal operation.

---

## 5. Sandboxing ("No Dashboard Suicide")

AI-generated dashboard mutations must **never** break the host dashboard shell, execute arbitrary code, or permanently brick a dashboard.

### 5.1 Tier 1 Declarative Lovelace Only

- Only **JSON-serializable declarative Lovelace card configs** are permitted.
- Strictly forbidden:
  - Raw HTML injection or `<script>` tags
  - `javascript:`, `vbscript:`, or `data:text/html` URLs
  - `eval` or JavaScript function strings
  - Arbitrary JavaScript execution

### 5.2 Backend Validator (`custom_components/genie_dashboard/validator.py`)

All candidate card lists and layout objects pass through `validator.py` **before** committing a revision or broadcasting card updates:

1. **Structural validation**:
   - Every card must be a JSON-serializable `dict` with a non-empty string `type`.
   - Reject structurally invalid cards before committing.
2. **Entity ID verification**:
   - Inspects `entity`, `entities`, and nested card configs (`cards`, `card`, `elements`, etc.) against `hass.states`.
   - Unknown entity IDs are flagged/dropped or warned according to strict validation rules so broken references do not silently corrupt cards.
3. **Recursive key & URL sanitization**:
   - Recursively strips unsafe keys: `__proto__`, `constructor`, `prototype`, any `on*` event-handler key (e.g. `onclick`, `onerror`, `onload`), `innerHTML`, `outerHTML`, `srcdoc`.
   - Recursively inspects URL/action fields (`url_path`, `navigation_path`, `url`, `tap_action`, `hold_action`, `double_tap_action`, etc.) and strips/rejects unsafe schemes (`javascript:`, `data:text/html`, `vbscript:`).
   - Strips or rejects `<script` tags and inline JS payloads in string values.
4. **Banned card types & resource bounds**:
   - Rejects banned/unsafe card types capable of arbitrary script or raw HTML execution (e.g. arbitrary script-executing template/HTML cards).
   - Enforces hard upper bounds on maximum card count (e.g. `100` cards) and maximum config nesting depth (e.g. `10` levels).

### 5.3 Frontend Isolation

- **Decoupled Host Shell (`<genie-dashboard-panel>`)**:
  - The host shell is completely isolated from the AI card canvas and owns all control chrome:
    - Header title
    - Undo / Redo buttons (reflecting `can_undo` / `can_redo`, disabled while `busy`)
    - Prompt input with rotating example placeholders
    - Suggest button (triggers `genie_dashboard/suggest`)
    - Agent selector dropdown positioned to the right, including a **`"Create new agent..."`** option that navigates to `/config/integrations/dashboard` or `/config/voice-assistants/assistants`
    - Dismissible assistant message banner
  - No AI-generated card can modify, shadow, or unmount the host shell.
- **Per-Card Error Boundary (`<genie-card-boundary>`)**:
  - Every rendered card in the canvas is wrapped inside its own `<genie-card-boundary>`.
  - Catches both synchronous and asynchronous card creation/rendering failures (including `loadCardHelpers().createCardElement(...)` errors, missing custom elements, and runtime render exceptions).
  - Displays a recoverable fallback error card showing the failing card's `type` and error details without affecting sibling cards or the host shell.

---

## 6. Custom & HACS Card Preference (`card_discovery.py`)

`custom_components/genie_dashboard/card_discovery.py` discovers installed Lovelace resources and HACS/custom cards so the conversation agent produces rich dashboards tailored to the user's installation:

### Discovery Sources

1. **Lovelace resources**: `.storage/lovelace_resources` (or `hass.data["lovelace"].resources`).
2. **HACS repositories**: `.storage/hacs.repositories` (or `hass.data.get("hacs")`).
3. **Known custom card mappings**: Maps discovered resource URLs and HACS repository metadata to concrete `custom:*` card types and brief usage hints, explicitly highlighting custom repo cards such as:
   - `custom:area-card`
   - `custom:kiosk-satellite-card`
   - `custom:mushroom-*` (e.g. `custom:mushroom-light-card`, `custom:mushroom-entity-card`, `custom:mushroom-climate-card`)
   - `custom:mini-graph-card`
   - Other installed HACS frontend cards

### Prompt Injection

- The discovered custom card catalog is injected into the agent's system prompt context on every `prompt` and `suggest` call.
- The system prompt explicitly instructs the conversation agent to **prefer installed custom/HACS cards** (especially custom repo cards like `custom:area-card` and `custom:kiosk-satellite-card`) over generic core Lovelace cards whenever appropriate.

---

## 7. Repository Layout & Test Commands

### Directory Tree

```text
genie-dashboard/
├── .cursor/
│   └── rules/
│       └── genie-dashboard.mdc
├── docs/
│   └── ARCHITECTURE.md
├── custom_components/
│   └── genie_dashboard/
│       ├── __init__.py          # Entry setup/unload, static path & panel registration
│       ├── const.py             # Domain, storage constants, limits, error codes
│       ├── config_flow.py       # Integrations-only UI config flow (unique url_path)
│       ├── manifest.json        # HA integration manifest (config_flow: true)
│       ├── strings.json         # Config flow UI strings
│       ├── translations/
│       │   └── en.json
│       ├── store.py             # Persistent revision store (.storage/genie_dashboard.<entry_id>)
│       ├── validator.py         # Tier 1 Lovelace sandboxing & sanitization
│       ├── card_discovery.py    # Lovelace resources + HACS custom card discovery
│       ├── agent.py             # Conversation agent orchestrator & suggestion generator
│       ├── websocket_api.py     # All 7 genie_dashboard/* WebSocket commands
│       └── www/
│           └── genie-dashboard-panel.js  # Built frontend bundle
├── frontend/
│   ├── package.json
│   ├── tsconfig.json
│   ├── src/
│   │   ├── genie-dashboard-panel.ts      # Host shell custom element
│   │   ├── genie-card-boundary.ts        # Per-card error boundary custom element
│   │   ├── api.ts                        # Typed WebSocket client for genie_dashboard/*
│   │   └── types.ts                      # Shared TypeScript interfaces
│   └── tests/
│       └── ...                           # Frontend unit & component tests
├── tests/
│   ├── conftest.py
│   ├── test_config_flow.py
│   ├── test_store.py
│   ├── test_validator.py
│   ├── test_card_discovery.py
│   ├── test_agent.py
│   └── test_websocket_api.py
├── pyproject.toml
└── package.json                          # Root scripts delegating to frontend/ (or workspace)
```

### Verification Commands

| Check | Command |
| --- | --- |
| Backend tests | `pytest` |
| Frontend tests | `npm test` |
| Frontend typecheck | `npm run typecheck` |
| Frontend build | `npm run build` |
