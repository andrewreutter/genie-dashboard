# Genie Dashboard

AI-powered, conversation-agent-driven dashboards for Home Assistant, created and managed directly from the Integrations UI.

## Highlights

- **Integrations-only multi-dashboard support** — Create as many independent AI dashboards as you need, each backed by its own config entry and sidebar panel.
- **Undo/Redo revision history** — Every change is versioned with up to 50 revisions, making it effortless to roll back or step forward through iterations.
- **Live streaming WebSocket updates** — Watch dashboard updates stream in real time over Home Assistant's WebSocket API.
- **"No dashboard suicide" protection** — Tier 1 sandboxing and per-card error boundaries isolate broken cards or invalid generated configs so the dashboard and chat controls stay usable.
- **Automatic preference for installed HACS/custom cards** — Discovers installed custom cards (such as `custom:area-card` and `custom:kiosk-satellite-card`) and prefers them over generic fallbacks when appropriate.
- **Suggest button** — Ask your agent for proactive layout, card, and entity-grouping suggestions based on your Home Assistant instance.
- **Agent selector with "Create new agent..."** — Switch between configured Home Assistant conversation agents on the fly, or jump straight into creating a new agent.

## Installation (HACS)

1. Open **HACS** in Home Assistant.
2. Click the menu in the top-right corner and select **Custom repositories**.
3. Add this repository URL with category **Integration**.
4. Search for **Genie Dashboard** in HACS and click **Download**.
5. Restart Home Assistant.

## Setup

1. Go to **Settings -> Devices & Services -> Add Integration**.
2. Search for **Genie Dashboard** and select it.
3. Choose a dashboard name, sidebar icon, and default conversation agent.
4. Repeat the flow anytime to add additional Genie Dashboards.

## Development & Testing

Backend (Python):

```bash
pytest
```

Frontend (TypeScript / Lit):

```bash
npm test
npm run typecheck
npm run build
```

For system design, WebSocket protocol, sandboxing tiers, and frontend/backend architecture details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
