# Agent Notes

Genie Dashboard is a Home Assistant custom integration (`custom_components/genie_dashboard`) with a compiled Lit frontend panel bundle committed at `custom_components/genie_dashboard/www/genie-dashboard-panel.js`. Architecture and invariants live in `docs/ARCHITECTURE.md` and `.cursor/rules/genie-dashboard.mdc`. This file records the verified deployment and live-testing workflow for Home Assistant (`treetop`).

## Home Assistant (`treetop`)

- Instance URL: `http://treetop:8123`
- Credentials: `HASS_URL` and `HASS_TOKEN` in `/Users/andrewreutter/.hermes/.env`. Read them in-process; never print, log, or commit the token.
- Transport: Talk to Home Assistant over the WebSocket API (`ws://treetop:8123/api/websocket`) using Node's built-in `WebSocket`. SSH to `treetop` does not work.
- Installed via **Home Assistant Marketplace** (uses `marketplace/*` WebSocket commands — legacy `hacs/*` commands return `unknown_command`):
  - Repository: `andrewreutter/genie-dashboard` (`main` branch, tracked by 7-character commit SHA)
  - Marketplace repository ID: `"1481797165"` (if ever rejected, look it up via `marketplace/repositories/list` matching `full_name === "andrewreutter/genie-dashboard"`)
  - Update entity: `update.genie_dashboard`
  - Active dashboard panel on `treetop`: `http://treetop:8123/genie-sandbox` (config entry `01M8XD8SBB9MW49FDCEJRH3M98`, title `Genie`)
  - Served panel bundle URL: `http://treetop:8123/genie_dashboard_static/genie-dashboard-panel.js`

## Deploy to Home Assistant

### 1. Build and verify locally

```bash
npm test && npm run typecheck && npm run build && pytest
```

Always run `npm run build` after any edit in `frontend/` and include the updated `custom_components/genie_dashboard/www/genie-dashboard-panel.js` (and `.js.map`) in the commit.

### 2. Commit and push to `origin/main`

Home Assistant Marketplace installs Genie Dashboard directly from `https://github.com/andrewreutter/genie-dashboard` (`main`). Commit your changes on `main`, push to `origin`, and capture the 7-character commit SHA:

```bash
git push origin HEAD
TARGET_SHA=$(git rev-parse --short HEAD)
```

### 3. Refresh and install via Home Assistant Marketplace

Important: calling `homeassistant.update_entity` alone does **not** fetch the new GitHub commit SHA. You must call `marketplace/repository/refresh` first, wait for `update.genie_dashboard` to report `latest_version === TARGET_SHA`, and then call `update.install`:

```bash
TARGET_SHA=$(git rev-parse --short HEAD) node --input-type=module << 'EOF'
import { readFileSync } from "node:fs";

const REPO_ID = "1481797165";
const ENTITY_ID = "update.genie_dashboard";
const TARGET_SHA = process.env.TARGET_SHA;
if (!TARGET_SHA) throw new Error("TARGET_SHA env var is required");

const env = Object.fromEntries(
  readFileSync("/Users/andrewreutter/.hermes/.env", "utf8")
    .split("\n")
    .flatMap((line) => {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith("#")) return [];
      const i = trimmed.indexOf("=");
      if (i < 1) return [];
      let value = trimmed.slice(i + 1);
      if (
        (value.startsWith('"') && value.endsWith('"')) ||
        (value.startsWith("'") && value.endsWith("'"))
      ) {
        value = value.slice(1, -1);
      }
      return [[trimmed.slice(0, i), value]];
    }),
);

const base = env.HASS_URL.replace(/\/$/, "");
const ws = new WebSocket(base.replace(/^http/, "ws") + "/api/websocket");
const pending = new Map();
let nextId = 1;

function call(type, fields = {}, timeoutMs = 90_000) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error(`timeout ${type}`)), timeoutMs);
    pending.set(id, (msg) => {
      clearTimeout(timer);
      resolve(msg);
    });
    ws.send(JSON.stringify({ id, type, ...fields }));
  });
}

await new Promise((resolve, reject) => {
  const timer = setTimeout(() => reject(new Error("timeout auth")), 15_000);
  ws.addEventListener("message", (event) => {
    const msg = JSON.parse(event.data);
    if (msg.type === "auth_required") {
      ws.send(JSON.stringify({ type: "auth", access_token: env.HASS_TOKEN }));
      return;
    }
    if (msg.type === "auth_ok") {
      clearTimeout(timer);
      resolve();
      return;
    }
    if (msg.type === "auth_invalid") {
      clearTimeout(timer);
      reject(new Error("auth_invalid"));
      return;
    }
    pending.get(msg.id)?.(msg);
  });
});

// 1. Refresh Marketplace metadata from GitHub.
const refresh = await call("marketplace/repository/refresh", { repository: REPO_ID });
if (!refresh.success) throw new Error(`refresh failed: ${JSON.stringify(refresh.error)}`);

// 2. Wait for update.genie_dashboard to see TARGET_SHA.
async function getUpdateEntity() {
  const res = await call("get_states");
  return (res.result || []).find((s) => s.entity_id === ENTITY_ID);
}

let entity = await getUpdateEntity();
const deadline = Date.now() + 60_000;
while (entity?.attributes?.latest_version !== TARGET_SHA && Date.now() < deadline) {
  await new Promise((r) => setTimeout(r, 2000));
  entity = await getUpdateEntity();
}
if (entity?.attributes?.latest_version !== TARGET_SHA) {
  throw new Error(`Expected latest_version ${TARGET_SHA}, got ${entity?.attributes?.latest_version}`);
}

// 3. Install TARGET_SHA via update.install.
const install = await call("call_service", {
  domain: "update",
  service: "install",
  target: { entity_id: ENTITY_ID },
  service_data: { version: TARGET_SHA },
});
if (!install.success) throw new Error(`install failed: ${JSON.stringify(install.error)}`);

const after = await getUpdateEntity();
console.log("Installed:", {
  installed_version: after?.attributes?.installed_version,
  latest_version: after?.attributes?.latest_version,
  state: after?.state,
});
ws.close();

// 4. Verify the served frontend bundle.
const resp = await fetch(`${base}/genie_dashboard_static/genie-dashboard-panel.js`, {
  headers: { Authorization: `Bearer ${env.HASS_TOKEN}` },
});
const body = await resp.text();
console.log("Static bundle:", { status: resp.status, bytes: body.length });
EOF
```

Note: Run commands that contact `http://treetop:8123` with full network access (outside the sandbox network allowlist).

### 4. Restart Home Assistant when backend files changed

- **Frontend-only changes** (`custom_components/genie_dashboard/www/genie-dashboard-panel.js`): `/genie_dashboard_static` is registered with `cache_headers=False`, so Home Assistant serves the updated bundle immediately after `update.install`. A browser reload is enough; no Home Assistant restart is required.
- **Backend changes** (any `.py` file, `manifest.json`, `strings.json`, or `translations/`): Home Assistant caches Python modules and translations at startup, and Marketplace marks the repo `status: "pending-restart"`. Restart Home Assistant via WebSocket:
  ```js
  await call("call_service", { domain: "homeassistant", service: "restart" });
  ```
  Wait ~30–60 seconds for `http://treetop:8123/api/` to come back up, then verify the `genie_dashboard` config entry state is `"loaded"` via `config_entries/get` (`{ domain: "genie_dashboard" }`).

## Live Browser Verification (`gstack browse`)

The gstack browse binary is already built at:

```bash
B="$HOME/.cursor/skills/gstack/browse/dist/browse"
```

Always run `unset PLAYWRIGHT_BROWSERS_PATH` before invoking `$B` in Cursor shells; otherwise Cursor's sandbox Playwright cache overrides the browser binary path and fails startup.

Do **not** use `cookie-import-browser` (it prompts macOS Keychain, and Home Assistant uses `localStorage.hassTokens`). Instead, open `http://treetop:8123/genie-sandbox`, seed `localStorage.hassTokens` on that origin from `/Users/andrewreutter/.hermes/.env`, and reload:

```bash
unset PLAYWRIGHT_BROWSERS_PATH
B="$HOME/.cursor/skills/gstack/browse/dist/browse"
"$B" goto "http://treetop:8123/genie-sandbox"
node --input-type=module << 'EOF'
import { execFileSync } from "node:child_process";
import { readFileSync, unlinkSync, writeFileSync } from "node:fs";

const env = Object.fromEntries(
  readFileSync("/Users/andrewreutter/.hermes/.env", "utf8")
    .split("\n")
    .flatMap((line) => {
      const trimmed = line.trim();
      if (!trimmed || trimmed.startsWith("#")) return [];
      const i = trimmed.indexOf("=");
      if (i < 1) return [];
      let value = trimmed.slice(i + 1);
      if (
        (value.startsWith('"') && value.endsWith('"')) ||
        (value.startsWith("'") && value.endsWith("'"))
      ) {
        value = value.slice(1, -1);
      }
      return [[trimmed.slice(0, i), value]];
    }),
);

const base = env.HASS_URL.replace(/\/$/, "");
const payload = {
  hassUrl: base,
  clientId: `${base}/`,
  expires: Date.now() + 1000 * 60 * 60 * 24 * 30,
  expires_in: 60 * 60 * 24 * 30,
  refresh_token: "",
  access_token: env.HASS_TOKEN,
};
const tmp = "/tmp/ha-auth-expr.js";
const expr = `(() => { localStorage.setItem("hassTokens", ${JSON.stringify(JSON.stringify(payload))}); return "ok"; })()`;
writeFileSync(tmp, expr, { mode: 0o600 });
try {
  execFileSync(`${process.env.HOME}/.cursor/skills/gstack/browse/dist/browse`, ["eval", tmp], {
    stdio: "inherit",
  });
} finally {
  unlinkSync(tmp);
}
EOF
"$B" goto "http://treetop:8123/genie-sandbox"
"$B" wait --networkidle
```

Home Assistant UI and `<genie-dashboard-panel>` live inside open shadow roots, so query across shadow roots when inspecting or interacting via `$B js` / `$B eval`.

## Do not

- Never print, log, or commit `HASS_TOKEN` or any contents of `/Users/andrewreutter/.hermes/.env`.
- Do not change git config, force-push, or skip git hooks.
- Do not push frontend source changes without running `npm run build` and committing the updated bundle in `custom_components/genie_dashboard/www/`.
