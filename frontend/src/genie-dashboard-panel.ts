import { LitElement, html, nothing } from "lit";
import type { PropertyValues } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import { collectFrontendCardCatalog } from "./card-catalog";
import "./card-error-boundary";
import { panelStyles } from "./panel-styles";
import type {
  AgentInfo,
  CardConfig,
  DashboardState,
  GeniePanelConfig,
  GenieWsEvent,
  HassConnection,
  HomeAssistant,
  LayoutMetadata,
  PanelInfo,
  PanelRoute,
} from "./types";
import { GenieDashboardWsClient } from "./ws-client";
import type { UnsubscribeFn } from "./ws-client";

export const CREATE_NEW_AGENT_VALUE = "__create_new_agent__";
export const CREATE_AGENT_PATH = "/config/voice-assistants/assistants";
export const ADD_ASSISTANT_POLL_INTERVAL_MS = 50;
export const ADD_ASSISTANT_POLL_TIMEOUT_MS = 5000;
export const PLACEHOLDER_ROTATION_MS = 4500;
export const CARD_HIGHLIGHT_MS = 1800;

const VOICE_ASSISTANTS_PATH_PREFIX = "/config/voice-assistants";
const SHADOW_SEARCH_SKIP_TAGS = new Set([
  "HA-SIDEBAR",
  "GENIE-DASHBOARD-PANEL",
  "SCRIPT",
  "STYLE",
  "SVG",
]);

let activeAddAssistantTimer: ReturnType<typeof setTimeout> | null = null;

function findElementDeep(
  root: ParentNode,
  tagName: string,
  maxVisited = 2000,
): HTMLElement | null {
  const targetTag = tagName.toUpperCase();
  const queue: ParentNode[] = [root];
  let visited = 0;

  while (queue.length > 0 && visited < maxVisited) {
    const current = queue.shift()!;
    if (current instanceof HTMLElement) {
      visited += 1;
      if (current.tagName === targetTag && current.isConnected) {
        return current;
      }
      if (SHADOW_SEARCH_SKIP_TAGS.has(current.tagName)) {
        continue;
      }
      if (current.shadowRoot) {
        queue.push(current.shadowRoot);
      }
    }

    const children = current.children;
    for (let i = 0; i < children.length; i += 1) {
      const child = children[i];
      if (child instanceof HTMLElement) {
        if (child.tagName === targetTag && child.isConnected) {
          return child;
        }
        if (!SHADOW_SEARCH_SKIP_TAGS.has(child.tagName)) {
          queue.push(child);
        }
      }
    }
  }

  return null;
}

function tryTriggerAddAssistant(root: ParentNode = document): boolean {
  const startNode: ParentNode = root.querySelector("home-assistant") ?? root;
  const assistPref = findElementDeep(startNode, "assist-pref");
  if (!assistPref) {
    return false;
  }

  const addButton =
    assistPref.shadowRoot?.querySelector<HTMLElement>(".add") ??
    assistPref.querySelector<HTMLElement>(".add");
  if (addButton) {
    try {
      addButton.click();
    } catch {
      // Leave the user on the Voice Assistants page if triggering fails.
    }
    return true;
  }

  const maybeAssistPref = assistPref as HTMLElement & {
    _addPipeline?: () => void;
  };
  if (
    (assistPref.shadowRoot?.childElementCount ?? 0) > 0 &&
    typeof maybeAssistPref._addPipeline === "function"
  ) {
    try {
      maybeAssistPref._addPipeline();
    } catch {
      // Leave the user on the Voice Assistants page if triggering fails.
    }
    return true;
  }

  return false;
}

export function cancelPendingAddAssistantDialog(): void {
  if (activeAddAssistantTimer !== null) {
    clearTimeout(activeAddAssistantTimer);
    activeAddAssistantTimer = null;
  }
}

export function scheduleOpenAddAssistantDialog(
  root: ParentNode = document,
  options?: { intervalMs?: number; timeoutMs?: number },
): void {
  cancelPendingAddAssistantDialog();

  const intervalMs = options?.intervalMs ?? ADD_ASSISTANT_POLL_INTERVAL_MS;
  const timeoutMs = options?.timeoutMs ?? ADD_ASSISTANT_POLL_TIMEOUT_MS;
  const deadline = Date.now() + timeoutMs;

  const attempt = (): void => {
    activeAddAssistantTimer = null;

    if (!window.location.pathname.startsWith(VOICE_ASSISTANTS_PATH_PREFIX)) {
      return;
    }

    if (tryTriggerAddAssistant(root)) {
      return;
    }

    if (Date.now() >= deadline) {
      return;
    }

    activeAddAssistantTimer = setTimeout(attempt, intervalMs);
  };

  activeAddAssistantTimer = setTimeout(attempt, intervalMs);
}

export const EXAMPLE_PLACEHOLDERS: readonly string[] = [
  "Add a card for the Master Bedroom that includes the satellite",
  "Show living room lights and climate controls",
  "Summarize all offline or low-battery sensors",
  "Create an energy overview with solar and battery cards",
  "Build a compact security summary for doors and locks",
];

function extractErrorMessage(err: unknown, fallback: string): string {
  if (err instanceof Error && err.message) {
    return err.message;
  }
  if (
    err &&
    typeof err === "object" &&
    "message" in err &&
    typeof (err as { message: unknown }).message === "string" &&
    (err as { message: string }).message.trim()
  ) {
    return (err as { message: string }).message;
  }
  if (typeof err === "string" && err.trim()) {
    return err.trim();
  }
  return fallback;
}

function isFullWidthCard(card: CardConfig): boolean {
  const type = typeof card.type === "string" ? card.type.trim().toLowerCase() : "";
  if (type === "heading" || type === "custom:mushroom-title-card") {
    return true;
  }
  if (type === "custom:bubble-card") {
    const subType =
      typeof card.card_type === "string"
        ? card.card_type.trim().toLowerCase()
        : "";
    return subType === "separator";
  }
  return false;
}

function createEmptyState(
  entryId: string,
  title: string,
): DashboardState {
  return {
    entry_id: entryId,
    title,
    icon: "mdi:magic-staff",
    url_path: "",
    cards: [],
    layout: { type: "masonry" },
    revision_index: -1,
    revision_count: 0,
    can_undo: false,
    can_redo: false,
    busy: false,
    last_assistant_message: null,
    default_agent_id: null,
  };
}

@customElement("genie-dashboard-panel")
export class GenieDashboardPanel extends LitElement {
  @property({ attribute: false })
  public hass?: HomeAssistant;

  @property({ type: Boolean, reflect: true })
  public narrow = false;

  @property({ attribute: false })
  public route?: PanelRoute;

  @property({ attribute: false })
  public panel?: PanelInfo<GeniePanelConfig>;

  @state()
  private _state: DashboardState | null = null;

  @state()
  private _agents: AgentInfo[] = [];

  @state()
  private _selectedAgentId = "";

  @state()
  private _promptText = "";

  @state()
  private _placeholderIndex = 0;

  @state()
  private _inputFocused = false;

  @state()
  private _localBusy = false;

  @state()
  private _suggesting = false;

  @state()
  private _statusMessage = "";

  @state()
  private _assistantMessage: string | null = null;

  @state()
  private _bannerDismissed = false;

  @state()
  private _bannerCollapsed = false;

  @state()
  private _errorMessage: string | null = null;

  @state()
  private _highlightedIndices: ReadonlySet<number> = new Set();

  private _client: GenieDashboardWsClient | null = null;
  private _clientConnection: HassConnection | null = null;
  private _activeEntryId: string | null = null;
  private _unsubscribe: UnsubscribeFn | null = null;
  private _placeholderTimer: ReturnType<typeof setInterval> | null = null;
  private _highlightTimers: Map<number, ReturnType<typeof setTimeout>> =
    new Map();
  private _initVersion = 0;

  static override styles = panelStyles;

  public override connectedCallback(): void {
    super.connectedCallback();
    this._startPlaceholderRotation();
    this._syncConnection();
  }

  public override disconnectedCallback(): void {
    this._initVersion += 1;
    this._stopPlaceholderRotation();
    this._clearHighlightTimers();
    this._teardownSubscription();
    super.disconnectedCallback();
  }

  protected override updated(changedProperties: PropertyValues<this>): void {
    super.updated(changedProperties);
    if (changedProperties.has("hass") || changedProperties.has("panel")) {
      this._syncConnection();
    }
    const select = this.shadowRoot?.querySelector<HTMLSelectElement>(
      "select.prompt-bar__agent-select",
    );
    if (select && select.value !== this._selectedAgentId) {
      select.value = this._selectedAgentId;
    }
  }

  private get _entryId(): string {
    return this.panel?.config?.entry_id ?? "";
  }

  private get _title(): string {
    return (
      this._state?.title ||
      this.panel?.config?.title ||
      this.panel?.title ||
      "Genie Dashboard"
    );
  }

  private get _isBusy(): boolean {
    return Boolean(this._state?.busy || this._localBusy || this._suggesting);
  }

  private _startPlaceholderRotation(): void {
    if (this._placeholderTimer !== null) {
      return;
    }
    this._placeholderTimer = setInterval(() => {
      if (!this._inputFocused && this._promptText.length === 0) {
        this._placeholderIndex =
          (this._placeholderIndex + 1) % EXAMPLE_PLACEHOLDERS.length;
      }
    }, PLACEHOLDER_ROTATION_MS);
  }

  private _stopPlaceholderRotation(): void {
    if (this._placeholderTimer !== null) {
      clearInterval(this._placeholderTimer);
      this._placeholderTimer = null;
    }
  }

  private _clearHighlightTimers(): void {
    for (const timer of this._highlightTimers.values()) {
      clearTimeout(timer);
    }
    this._highlightTimers.clear();
    if (this._highlightedIndices.size > 0) {
      this._highlightedIndices = new Set();
    }
  }

  private _markCardHighlighted(index: number): void {
    const existing = this._highlightTimers.get(index);
    if (existing !== undefined) {
      clearTimeout(existing);
    }

    const next = new Set(this._highlightedIndices);
    next.add(index);
    this._highlightedIndices = next;

    const timer = setTimeout(() => {
      this._highlightTimers.delete(index);
      const updated = new Set(this._highlightedIndices);
      updated.delete(index);
      this._highlightedIndices = updated;
    }, CARD_HIGHLIGHT_MS);
    this._highlightTimers.set(index, timer);
  }

  private _teardownSubscription(): void {
    const unsub = this._unsubscribe;
    this._unsubscribe = null;
    this._activeEntryId = null;
    if (unsub) {
      try {
        void Promise.resolve(unsub()).catch(() => {
          // Ignore teardown errors on already-closed connections.
        });
      } catch {
        // Ignore synchronous teardown errors.
      }
    }
  }

  private _syncConnection(): void {
    const connection = this.hass?.connection;
    const entryId = this._entryId;
    if (!connection || !entryId || !this.isConnected) {
      return;
    }

    if (
      this._clientConnection === connection &&
      this._activeEntryId === entryId
    ) {
      return;
    }

    this._teardownSubscription();
    this._clientConnection = connection;
    this._client = new GenieDashboardWsClient(connection);
    this._activeEntryId = entryId;

    const initVersion = ++this._initVersion;
    void this._initialize(entryId, initVersion);
  }

  private async _initialize(
    entryId: string,
    initVersion: number,
  ): Promise<void> {
    const client = this._client;
    if (!client) {
      return;
    }

    const [stateResult, agentsResult] = await Promise.allSettled([
      client.get(entryId),
      client.listAgents(),
    ]);

    // Refresh the live custom card catalog on every panel load (best-effort).
    void this._syncCardCatalog(client, initVersion);

    if (initVersion !== this._initVersion || !this.isConnected) {
      return;
    }

    if (stateResult.status === "fulfilled") {
      this._applyDashboardState(stateResult.value, { syncBanner: true });
      this._errorMessage = null;
    } else {
      this._errorMessage = extractErrorMessage(
        stateResult.reason,
        "Failed to load dashboard state.",
      );
    }

    if (agentsResult.status === "fulfilled") {
      this._agents = agentsResult.value;
      this._selectInitialAgent(
        agentsResult.value,
        stateResult.status === "fulfilled"
          ? stateResult.value.default_agent_id
          : null,
      );
    }

    try {
      const unsub = await client.subscribe(entryId, (event) => {
        if (initVersion !== this._initVersion || !this.isConnected) {
          return;
        }
        this._handleWsEvent(event);
      });

      if (initVersion !== this._initVersion || !this.isConnected) {
        void Promise.resolve(unsub()).catch(() => {});
        return;
      }
      this._unsubscribe = unsub;
    } catch (err: unknown) {
      if (initVersion !== this._initVersion || !this.isConnected) {
        return;
      }
      this._errorMessage = extractErrorMessage(
        err,
        "Failed to subscribe to live dashboard updates.",
      );
    }
  }

  private async _syncCardCatalog(
    client: GenieDashboardWsClient,
    initVersion: number,
  ): Promise<void> {
    try {
      const catalog = await collectFrontendCardCatalog(this.hass);
      if (
        catalog.length === 0 ||
        initVersion !== this._initVersion ||
        !this.isConnected
      ) {
        return;
      }
      await client.syncCardCatalog(catalog);
    } catch {
      // Best-effort live schema sync; never block panel loading.
    }
  }

  private _selectInitialAgent(
    agents: AgentInfo[],
    dashboardDefaultAgentId: string | null,
  ): void {
    if (
      this._selectedAgentId &&
      agents.some((a) => a.agent_id === this._selectedAgentId)
    ) {
      return;
    }
    if (
      dashboardDefaultAgentId &&
      agents.some((a) => a.agent_id === dashboardDefaultAgentId)
    ) {
      this._selectedAgentId = dashboardDefaultAgentId;
      return;
    }
    const defaultAgent = agents.find((a) => a.is_default);
    if (defaultAgent) {
      this._selectedAgentId = defaultAgent.agent_id;
      return;
    }
    this._selectedAgentId = agents[0]?.agent_id ?? "";
  }

  private _applyDashboardState(
    nextState: DashboardState,
    options?: { syncBanner?: boolean; assistantMessage?: string | null },
  ): void {
    this._state = nextState;
    if (!nextState.busy) {
      this._localBusy = false;
      this._statusMessage = "";
    }

    if (options?.assistantMessage !== undefined) {
      if (options.assistantMessage) {
        this._assistantMessage = options.assistantMessage;
        this._bannerDismissed = false;
      }
    } else if (options?.syncBanner) {
      this._assistantMessage = nextState.last_assistant_message ?? null;
      this._bannerDismissed = false;
    }
  }

  private _handleWsEvent(event: GenieWsEvent): void {
    switch (event.type) {
      case "status": {
        this._statusMessage = event.message;
        this._localBusy = event.busy;
        if (this._state) {
          this._state = { ...this._state, busy: event.busy };
        }
        break;
      }
      case "message": {
        this._assistantMessage = event.text;
        this._bannerDismissed = false;
        break;
      }
      case "card_added": {
        const base =
          this._state ?? createEmptyState(this._entryId, this._title);
        const cards = [...base.cards];
        const insertAt = Math.max(0, Math.min(event.index, cards.length));
        cards.splice(insertAt, 0, event.card);
        this._state = { ...base, cards };
        this._markCardHighlighted(insertAt);
        break;
      }
      case "card_updated": {
        const base =
          this._state ?? createEmptyState(this._entryId, this._title);
        const cards = [...base.cards];
        if (event.index >= 0 && event.index < cards.length) {
          cards[event.index] = event.card;
          this._state = { ...base, cards };
          this._markCardHighlighted(event.index);
        } else if (event.index === cards.length) {
          cards.push(event.card);
          this._state = { ...base, cards };
          this._markCardHighlighted(event.index);
        }
        break;
      }
      case "cards_replaced": {
        const base =
          this._state ?? createEmptyState(this._entryId, this._title);
        this._clearHighlightTimers();
        this._state = {
          ...base,
          cards: [...event.cards],
          layout: event.layout,
          revision_index: event.revision_index,
          revision_count: event.revision_count,
          can_undo: event.can_undo,
          can_redo: event.can_redo,
        };
        break;
      }
      case "done": {
        this._localBusy = false;
        this._statusMessage = "";
        this._errorMessage = null;
        this._applyDashboardState(event.state, {
          assistantMessage:
            event.assistant_message || event.state.last_assistant_message,
        });
        break;
      }
      case "error": {
        this._localBusy = false;
        this._statusMessage = "";
        if (this._state) {
          this._state = { ...this._state, busy: false };
        }
        this._errorMessage = event.message || `Error: ${event.code}`;
        break;
      }
    }
  }

  private _handlePromptInput(event: Event): void {
    const target = event.target as HTMLTextAreaElement;
    this._promptText = target.value;
  }

  private _handlePromptFocus(): void {
    this._inputFocused = true;
  }

  private _handlePromptBlur(): void {
    this._inputFocused = false;
  }

  private _handlePromptKeyDown(event: KeyboardEvent): void {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void this._submitPrompt();
    }
  }

  private _handleSubmit(event: Event): void {
    event.preventDefault();
    void this._submitPrompt();
  }

  private async _submitPrompt(): Promise<void> {
    const prompt = this._promptText.trim();
    if (!prompt || this._isBusy || !this._client || !this._entryId) {
      return;
    }

    this._localBusy = true;
    this._statusMessage = "Thinking...";
    this._errorMessage = null;

    try {
      const response = await this._client.prompt(
        this._entryId,
        prompt,
        this._selectedAgentId || undefined,
      );
      this._promptText = "";
      this._applyDashboardState(response.state, {
        assistantMessage: response.assistant_message,
      });
    } catch (err: unknown) {
      this._errorMessage = extractErrorMessage(
        err,
        "Failed to process prompt.",
      );
    } finally {
      this._localBusy = false;
      this._statusMessage = "";
    }
  }

  private async _handleSuggest(): Promise<void> {
    if (this._isBusy || !this._client || !this._entryId) {
      return;
    }

    this._suggesting = true;
    this._statusMessage = "Generating suggestion...";
    this._errorMessage = null;

    try {
      const response = await this._client.suggest(
        this._entryId,
        this._selectedAgentId || undefined,
      );
      if (response.suggestion) {
        this._promptText = response.suggestion;
      }
    } catch (err: unknown) {
      this._errorMessage = extractErrorMessage(
        err,
        "Failed to generate suggestion.",
      );
    } finally {
      this._suggesting = false;
      this._statusMessage = "";
    }
  }

  private async _handleUndo(): Promise<void> {
    if (
      this._isBusy ||
      !this._state?.can_undo ||
      !this._client ||
      !this._entryId
    ) {
      return;
    }

    this._localBusy = true;
    this._statusMessage = "Undoing...";
    this._errorMessage = null;

    try {
      const nextState = await this._client.undo(this._entryId);
      this._applyDashboardState(nextState, { syncBanner: true });
    } catch (err: unknown) {
      this._errorMessage = extractErrorMessage(err, "Failed to undo.");
    } finally {
      this._localBusy = false;
      this._statusMessage = "";
    }
  }

  private async _handleRedo(): Promise<void> {
    if (
      this._isBusy ||
      !this._state?.can_redo ||
      !this._client ||
      !this._entryId
    ) {
      return;
    }

    this._localBusy = true;
    this._statusMessage = "Redoing...";
    this._errorMessage = null;

    try {
      const nextState = await this._client.redo(this._entryId);
      this._applyDashboardState(nextState, { syncBanner: true });
    } catch (err: unknown) {
      this._errorMessage = extractErrorMessage(err, "Failed to redo.");
    } finally {
      this._localBusy = false;
      this._statusMessage = "";
    }
  }

  private _handleAgentChange(event: Event): void {
    const target = event.target as HTMLSelectElement;
    if (target.value === CREATE_NEW_AGENT_VALUE) {
      // Restore the dropdown to the previous agent selection before navigating.
      target.value = this._selectedAgentId;
      window.history.pushState(null, "", CREATE_AGENT_PATH);
      window.dispatchEvent(new Event("location-changed"));
      scheduleOpenAddAssistantDialog();
      return;
    }
    this._selectedAgentId = target.value;
  }

  private _handleToggleBannerCollapse(): void {
    this._bannerCollapsed = !this._bannerCollapsed;
  }

  private _handleDismissBanner(): void {
    this._bannerDismissed = true;
  }

  private _handleDismissError(): void {
    this._errorMessage = null;
  }

  private _formatRevisionLabel(state: DashboardState | null): string {
    if (!state || state.revision_count === 0) {
      return "0 revisions";
    }
    const current = state.revision_index + 1;
    return `Rev ${current}/${state.revision_count}`;
  }

  private _renderCanvasContent(cards: CardConfig[], canUndo: boolean) {
    if (cards.length === 0) {
      return html`
        <div class="empty-state">
          <div class="empty-state__card">
            <div class="empty-state__icon" aria-hidden="true">✦</div>
            <h2 class="empty-state__title">${this._title}</h2>
            <p class="empty-state__subtitle">
              Describe the cards you want in the prompt bar above, or click
              <strong>Suggest</strong> for an idea based on your Home Assistant
              entities.
            </p>
          </div>
        </div>
      `;
    }

    return cards.map(
      (card, index) => html`
        <genie-card-boundary
          .hass=${this.hass}
          .config=${card}
          .canUndo=${canUndo}
          ?highlighted=${this._highlightedIndices.has(index)}
          ?full-width=${isFullWidthCard(card)}
        ></genie-card-boundary>
      `,
    );
  }

  protected override render() {
    const busy = this._isBusy;
    const canUndo = Boolean(this._state?.can_undo) && !busy;
    const canRedo = Boolean(this._state?.can_redo) && !busy;
    const cards = this._state?.cards ?? [];
    const layout: LayoutMetadata = this._state?.layout ?? { type: "masonry" };
    const isGrid = cards.length > 0 && layout.type === "grid";
    const columns = layout.columns ?? layout.max_columns ?? 2;
    const canvasClass =
      cards.length === 0
        ? "canvas"
        : isGrid
          ? "canvas canvas--grid"
          : "canvas canvas--masonry";
    const canvasStyle = isGrid ? `--genie-columns: ${columns}` : "";
    const placeholder =
      EXAMPLE_PLACEHOLDERS[
        this._placeholderIndex % EXAMPLE_PLACEHOLDERS.length
      ];
    const showBanner = Boolean(this._assistantMessage && !this._bannerDismissed);
    const statusText = this._statusMessage || "Working...";

    return html`
      <div class="shell">
        <header class="header">
          <div class="header__left">
            <h1 class="header__title">${this._title}</h1>
            ${busy
              ? html`
                  <span class="status-pill" role="status" aria-live="polite">
                    <span class="status-dot" aria-hidden="true"></span>
                    <span>${statusText}</span>
                  </span>
                `
              : nothing}
          </div>

          <div class="header__actions">
            <span
              class="revision-badge"
              title="Dashboard revision history"
              data-revision-count=${this._state?.revision_count ?? 0}
            >
              ${this._formatRevisionLabel(this._state)}
            </span>
            <button
              type="button"
              class="btn"
              data-action="undo"
              aria-label="Undo"
              ?disabled=${!canUndo}
              @click=${this._handleUndo}
            >
              ↺ Undo
            </button>
            <button
              type="button"
              class="btn"
              data-action="redo"
              aria-label="Redo"
              ?disabled=${!canRedo}
              @click=${this._handleRedo}
            >
              Redo ↻
            </button>
          </div>
        </header>

        <form class="prompt-bar" @submit=${this._handleSubmit}>
          <div class="prompt-bar__composer">
            <textarea
              class="prompt-bar__input"
              rows="1"
              aria-label="Dashboard prompt"
              .value=${this._promptText}
              placeholder=${placeholder}
              ?disabled=${busy}
              @input=${this._handlePromptInput}
              @focus=${this._handlePromptFocus}
              @blur=${this._handlePromptBlur}
              @keydown=${this._handlePromptKeyDown}
            ></textarea>

            <div class="prompt-bar__controls">
              <button
                type="button"
                class="prompt-bar__suggest ${this._suggesting
                  ? "prompt-bar__suggest--loading"
                  : ""}"
                data-action="suggest"
                title="Suggest a prompt for this dashboard"
                ?disabled=${busy}
                @click=${this._handleSuggest}
              >
                ${this._suggesting
                  ? html`<span class="spinner" aria-hidden="true"></span>`
                  : html`<span aria-hidden="true">✦</span>`}
                <span>Suggest</span>
              </button>

              <select
                class="prompt-bar__agent-select"
                aria-label="Conversation Agent"
                .value=${this._selectedAgentId}
                ?disabled=${busy}
                @change=${this._handleAgentChange}
              >
                ${this._agents.length === 0
                  ? html`<option value="">Default Agent</option>`
                  : this._agents.map(
                      (agent) => html`
                        <option
                          value=${agent.agent_id}
                          ?selected=${agent.agent_id === this._selectedAgentId}
                        >
                          ${agent.name}
                        </option>
                      `,
                    )}
                <option disabled value="__divider__">──────────</option>
                <option value=${CREATE_NEW_AGENT_VALUE}>
                  + Create new agent...
                </option>
              </select>

              <button
                type="submit"
                class="prompt-bar__submit"
                data-action="submit"
                ?disabled=${busy || !this._promptText.trim()}
              >
                ${busy && !this._suggesting
                  ? html`<span class="spinner" aria-hidden="true"></span>`
                  : nothing}
                <span>Send</span>
              </button>
            </div>
          </div>
        </form>

        ${showBanner
          ? html`
              <div class="assistant-banner" role="status">
                <div class="assistant-banner__content">
                  <p
                    class="assistant-banner__text ${this._bannerCollapsed
                      ? "assistant-banner__text--collapsed"
                      : ""}"
                  >
                    ${this._assistantMessage}
                  </p>
                </div>
                <div class="assistant-banner__actions">
                  <button
                    type="button"
                    data-action="toggle-banner"
                    aria-label=${this._bannerCollapsed
                      ? "Expand message"
                      : "Collapse message"}
                    @click=${this._handleToggleBannerCollapse}
                  >
                    ${this._bannerCollapsed ? "Expand" : "Collapse"}
                  </button>
                  <button
                    type="button"
                    data-action="dismiss-banner"
                    aria-label="Dismiss message"
                    @click=${this._handleDismissBanner}
                  >
                    ×
                  </button>
                </div>
              </div>
            `
          : nothing}
        ${this._errorMessage
          ? html`
              <div class="error-banner" role="alert">
                <p class="error-banner__text">${this._errorMessage}</p>
                <button
                  type="button"
                  class="error-banner__dismiss"
                  data-action="dismiss-error"
                  aria-label="Dismiss error"
                  @click=${this._handleDismissError}
                >
                  ×
                </button>
              </div>
            `
          : nothing}
      </div>

      <main
        class=${canvasClass}
        style=${canvasStyle}
        @genie-card-undo=${this._handleUndo}
      >
        ${this._renderCanvasContent(cards, canUndo)}
      </main>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "genie-dashboard-panel": GenieDashboardPanel;
  }
}
