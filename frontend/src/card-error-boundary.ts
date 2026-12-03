import { LitElement, css, html, nothing } from "lit";
import type { PropertyValues, TemplateResult } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type {
  CardConfig,
  HomeAssistant,
  LovelaceCardElement,
} from "./types";

function extractErrorMessage(err: unknown): string {
  if (err instanceof Error) {
    return err.message || err.name || "Unknown error";
  }
  if (typeof err === "string") {
    return err.trim() || "Unknown error";
  }
  if (
    err &&
    typeof err === "object" &&
    "message" in err &&
    typeof (err as { message: unknown }).message === "string"
  ) {
    return (err as { message: string }).message || "Unknown error";
  }
  return String(err ?? "Unknown error");
}

function serializeConfig(config: unknown): string | null {
  try {
    return JSON.stringify(config);
  } catch {
    return null;
  }
}

function isValidCardConfig(config: unknown): config is CardConfig {
  if (!config || typeof config !== "object" || Array.isArray(config)) {
    return false;
  }
  const type = (config as { type?: unknown }).type;
  return typeof type === "string" && type.trim().length > 0;
}

function extractHuiErrorMessage(el: HTMLElement): string {
  const candidate = el as HTMLElement & {
    _config?: { error?: unknown; message?: unknown };
    error?: unknown;
    message?: unknown;
  };
  if (candidate._config) {
    if (
      typeof candidate._config.message === "string" &&
      candidate._config.message.trim()
    ) {
      return candidate._config.message.trim();
    }
    if (
      typeof candidate._config.error === "string" &&
      candidate._config.error.trim()
    ) {
      return candidate._config.error.trim();
    }
  }
  if (typeof candidate.message === "string" && candidate.message.trim()) {
    return candidate.message.trim();
  }
  if (typeof candidate.error === "string" && candidate.error.trim()) {
    return candidate.error.trim();
  }
  const shadowText = el.shadowRoot?.textContent?.trim();
  if (shadowText) {
    return shadowText;
  }
  const lightText = el.textContent?.trim();
  if (lightText) {
    return lightText;
  }
  return "Home Assistant returned an error card for this configuration.";
}

function summarizeEntities(config: CardConfig): string[] {
  const results: string[] = [];

  if (typeof config.entity === "string" && config.entity.trim()) {
    results.push(config.entity.trim());
  }

  if (Array.isArray(config.entities)) {
    for (const item of config.entities) {
      if (typeof item === "string" && item.trim()) {
        results.push(item.trim());
      } else if (
        item &&
        typeof item === "object" &&
        "entity" in item &&
        typeof (item as { entity: unknown }).entity === "string" &&
        (item as { entity: string }).entity.trim()
      ) {
        results.push((item as { entity: string }).entity.trim());
      }
    }
  }

  return results;
}

@customElement("genie-card-boundary")
export class GenieCardBoundary extends LitElement {
  @property({ attribute: false })
  public hass?: HomeAssistant;

  @property({ attribute: false })
  public config?: CardConfig;

  @property({ type: Boolean, reflect: true })
  public highlighted = false;

  @property({ type: Boolean })
  public canUndo = true;

  @state()
  private _error: string | null = null;

  @state()
  private _dismissed = false;

  @state()
  private _fallbackMode = false;

  private _cardElement: LovelaceCardElement | null = null;
  private _buildVersion = 0;
  private _lastConfigKey: string | null = null;
  private _lastConfigRef: unknown = undefined;
  private _hasBuiltOnce = false;

  static override styles = css`
    :host {
      display: block;
      min-width: 0;
      border-radius: var(--ha-card-border-radius, 12px);
    }

    :host([highlighted]) {
      animation: genie-card-highlight 1.8s ease-out;
    }

    @keyframes genie-card-highlight {
      0% {
        box-shadow: 0 0 0 2px var(--primary-color, #03a9f4),
          0 0 16px rgba(3, 169, 244, 0.35);
      }
      60% {
        box-shadow: 0 0 0 2px var(--primary-color, #03a9f4),
          0 0 10px rgba(3, 169, 244, 0.2);
      }
      100% {
        box-shadow: 0 0 0 0 transparent;
      }
    }

    .card-mount {
      display: block;
      min-width: 0;
    }

    .card-error {
      padding: 16px;
      border-radius: var(--ha-card-border-radius, 12px);
      border: 1px solid var(--error-color, #db4437);
      background: var(--ha-card-background, var(--card-background-color, #fff));
      color: var(--primary-text-color, #212121);
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .card-error__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }

    .card-error__title {
      font-weight: 600;
      font-size: 0.95rem;
      color: var(--error-color, #db4437);
    }

    .card-error__badge {
      font-family: var(--code-font-family, monospace);
      font-size: 0.75rem;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color, #616161);
      max-width: 100%;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }

    .card-error__detail {
      font-size: 0.875rem;
      line-height: 1.4;
      color: var(--secondary-text-color, #727272);
      word-break: break-word;
    }

    .card-error__actions {
      display: flex;
      align-items: center;
      gap: 8px;
      margin-top: 2px;
    }

    .card-error__btn {
      appearance: none;
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.16));
      background: transparent;
      color: var(--primary-text-color, #212121);
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 0.8125rem;
      font-weight: 500;
      cursor: pointer;
      transition: background-color 120ms ease, border-color 120ms ease;
    }

    .card-error__btn:hover:not(:disabled) {
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.05));
    }

    .card-error__btn--primary {
      border-color: var(--primary-color, #03a9f4);
      color: var(--primary-color, #03a9f4);
    }

    .card-error__btn:disabled {
      opacity: 0.45;
      cursor: not-allowed;
    }

    .card-fallback {
      padding: 16px;
      border-radius: var(--ha-card-border-radius, 12px);
      border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
      background: var(--ha-card-background, var(--card-background-color, #fff));
      color: var(--primary-text-color, #212121);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }

    .card-fallback__header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }

    .card-fallback__title {
      font-weight: 600;
      font-size: 0.95rem;
    }

    .card-fallback__type {
      font-family: var(--code-font-family, monospace);
      font-size: 0.75rem;
      padding: 2px 8px;
      border-radius: 999px;
      background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
      color: var(--secondary-text-color, #616161);
    }

    .card-fallback__entities {
      font-size: 0.8125rem;
      color: var(--secondary-text-color, #727272);
      word-break: break-word;
    }
  `;

  public override connectedCallback(): void {
    super.connectedCallback();
    if (
      this.config !== undefined &&
      !this._cardElement &&
      !this._error &&
      !this._fallbackMode
    ) {
      this._scheduleCardBuild();
    }
  }

  public override disconnectedCallback(): void {
    this._buildVersion += 1;
    this._clearMountedCard();
    this._lastConfigKey = null;
    this._lastConfigRef = undefined;
    this._hasBuiltOnce = false;
    super.disconnectedCallback();
  }

  protected override updated(changedProperties: PropertyValues<this>): void {
    super.updated(changedProperties);

    if (changedProperties.has("config")) {
      if (this._hasConfigChanged(this.config)) {
        this._scheduleCardBuild();
      }
    }

    if (changedProperties.has("hass") && this._cardElement && !this._error) {
      this._applyHass(this._cardElement);
    }
  }

  private _hasConfigChanged(nextConfig: unknown): boolean {
    if (!this._hasBuiltOnce) {
      return true;
    }
    if (nextConfig === this._lastConfigRef) {
      return false;
    }
    const nextKey = serializeConfig(nextConfig);
    if (nextKey !== null && this._lastConfigKey !== null) {
      return nextKey !== this._lastConfigKey;
    }
    return true;
  }

  private _clearMountedCard(): void {
    this._cardElement = null;
    const mount = this.renderRoot.querySelector(".card-mount");
    if (mount) {
      mount.replaceChildren();
    }
  }

  private _setError(message: string): void {
    this._clearMountedCard();
    this._fallbackMode = false;
    this._error = message;
  }

  private _applyHass(el: LovelaceCardElement): void {
    if (!this.hass) {
      return;
    }
    try {
      el.hass = this.hass;
    } catch (err: unknown) {
      this._setError(extractErrorMessage(err));
    }
  }

  private _scheduleCardBuild(): void {
    const config = this.config;
    this._hasBuiltOnce = true;
    this._lastConfigRef = config;
    this._lastConfigKey = serializeConfig(config);

    const buildVersion = ++this._buildVersion;
    this._dismissed = false;
    this._error = null;
    this._fallbackMode = false;
    this._clearMountedCard();

    if (!isValidCardConfig(config)) {
      this._setError("Invalid card configuration: missing non-empty 'type'.");
      return;
    }

    void this._buildCard(config, buildVersion);
  }

  private async _buildCard(
    config: CardConfig,
    buildVersion: number,
  ): Promise<void> {
    try {
      let el: LovelaceCardElement | null = null;

      if (
        typeof window !== "undefined" &&
        typeof window.loadCardHelpers === "function"
      ) {
        const helpers = await window.loadCardHelpers();
        if (buildVersion !== this._buildVersion || !this.isConnected) {
          return;
        }
        el = await Promise.resolve(helpers.createCardElement(config));
        if (buildVersion !== this._buildVersion || !this.isConnected) {
          return;
        }
        if (!el || !(el instanceof HTMLElement)) {
          this._setError("Card helper did not return a valid card element.");
          return;
        }
      } else {
        const tag = config.type.startsWith("custom:")
          ? config.type.slice(7)
          : `hui-${config.type}-card`;

        if (typeof customElements !== "undefined" && customElements.get(tag)) {
          const created = document.createElement(tag) as LovelaceCardElement;
          created.setConfig?.(config);
          el = created;
        } else {
          if (buildVersion !== this._buildVersion || !this.isConnected) {
            return;
          }
          this._fallbackMode = true;
          return;
        }
      }

      if (buildVersion !== this._buildVersion || !this.isConnected) {
        return;
      }

      if (el.tagName.toLowerCase() === "hui-error-card") {
        this._setError(extractHuiErrorMessage(el));
        return;
      }

      await this.updateComplete;
      if (buildVersion !== this._buildVersion || !this.isConnected) {
        return;
      }

      const mount = this.renderRoot.querySelector(".card-mount");
      if (!mount) {
        this._setError("Card mount container is unavailable.");
        return;
      }

      mount.replaceChildren(el);
      this._cardElement = el;
      this._applyHass(el);
    } catch (err: unknown) {
      if (buildVersion !== this._buildVersion || !this.isConnected) {
        return;
      }
      this._setError(extractErrorMessage(err));
    }
  }

  private _handleUndoClick = (): void => {
    this.dispatchEvent(
      new CustomEvent("genie-card-undo", {
        bubbles: true,
        composed: true,
      }),
    );
  };

  private _handleDismissClick = (): void => {
    this._dismissed = true;
    this.dispatchEvent(
      new CustomEvent("genie-card-dismiss", {
        bubbles: true,
        composed: true,
        detail: { config: this.config },
      }),
    );
  };

  private _renderFallback(config: CardConfig): TemplateResult {
    const title =
      typeof config.title === "string" && config.title.trim()
        ? config.title.trim()
        : null;
    const entities = summarizeEntities(config);
    const previewLimit = 5;
    const shownEntities = entities.slice(0, previewLimit);
    const extraCount = Math.max(0, entities.length - previewLimit);

    return html`
      <div class="card-fallback" data-card-type=${config.type}>
        <div class="card-fallback__header">
          ${title
            ? html`<span class="card-fallback__title">${title}</span>`
            : nothing}
          <span class="card-fallback__type">${config.type}</span>
        </div>
        ${shownEntities.length > 0
          ? html`
              <div class="card-fallback__entities">
                ${shownEntities.join(", ")}${extraCount > 0
                  ? ` (+${extraCount} more)`
                  : ""}
              </div>
            `
          : nothing}
      </div>
    `;
  }

  protected override render() {
    if (this._dismissed) {
      return nothing;
    }

    if (this._error) {
      const cardType =
        this.config &&
        typeof this.config === "object" &&
        typeof this.config.type === "string" &&
        this.config.type.trim()
          ? this.config.type
          : "unknown";

      return html`
        <div class="card-error" role="alert">
          <div class="card-error__header">
            <span class="card-error__title">Card failed to render</span>
            <span class="card-error__badge">${cardType}</span>
          </div>
          <div class="card-error__detail">${this._error}</div>
          <div class="card-error__actions">
            <button
              type="button"
              class="card-error__btn card-error__btn--primary"
              ?disabled=${!this.canUndo}
              @click=${this._handleUndoClick}
            >
              Undo
            </button>
            <button
              type="button"
              class="card-error__btn"
              @click=${this._handleDismissClick}
            >
              Dismiss
            </button>
          </div>
        </div>
      `;
    }

    if (!isValidCardConfig(this.config)) {
      return nothing;
    }

    if (this._fallbackMode) {
      return this._renderFallback(this.config);
    }

    return html`
      <div class="card-mount" data-card-type=${this.config.type}></div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "genie-card-boundary": GenieCardBoundary;
  }
}
