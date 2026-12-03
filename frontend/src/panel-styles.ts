import { css } from "lit";

export const panelStyles = css`
  *,
  *::before,
  *::after {
    box-sizing: border-box;
  }

  :host {
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 100vh;
    width: 100%;
    box-sizing: border-box;
    background: var(--primary-background-color, #fafafa);
    color: var(--primary-text-color, #212121);
    font-family: var(
      --paper-font-body1_-_font-family,
      Roboto,
      -apple-system,
      BlinkMacSystemFont,
      "Segoe UI",
      Oxygen,
      Ubuntu,
      Cantarell,
      sans-serif
    );
    font-size: 14px;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
    overflow: hidden;
  }

  /* ==========================================================================
     Protected Host Shell
     ========================================================================== */

  .shell {
    flex-shrink: 0;
    position: relative;
    z-index: 2;
    display: flex;
    flex-direction: column;
    background: var(--secondary-background-color, #f5f5f5);
    border-bottom: 1px solid var(--divider-color, rgba(0, 0, 0, 0.12));
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  }

  /* ==========================================================================
     Header
     ========================================================================== */

  .header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    min-height: 56px;
    padding: 8px 20px;
    background: var(--app-header-background-color, var(--primary-color, #03a9f4));
    color: var(--app-header-text-color, #ffffff);
  }

  .header__left {
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    flex: 1 1 auto;
  }

  .header__title {
    margin: 0;
    font-size: 1.25rem;
    font-weight: 500;
    line-height: 1.3;
    letter-spacing: -0.01em;
    color: inherit;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .status-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 3px 10px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.16);
    color: inherit;
    font-size: 0.75rem;
    font-weight: 500;
    line-height: 1.2;
    white-space: nowrap;
    animation: genie-fade-in 180ms ease-out;
  }

  .status-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: var(--accent-color, #ff9800);
    flex-shrink: 0;
    animation: genie-pulse 1.4s ease-in-out infinite;
  }

  .header__actions {
    display: flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
  }

  .revision-badge {
    display: inline-flex;
    align-items: center;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.14);
    color: inherit;
    font-size: 0.75rem;
    font-weight: 500;
    font-variant-numeric: tabular-nums;
    white-space: nowrap;
    user-select: none;
  }

  /* ==========================================================================
     Shared Buttons
     ========================================================================== */

  .btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 34px;
    padding: 0 12px;
    border: 1px solid rgba(255, 255, 255, 0.24);
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.1);
    color: inherit;
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    line-height: 1;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      opacity 140ms ease,
      transform 100ms ease;
    user-select: none;
    white-space: nowrap;
  }

  .btn:hover:not(:disabled) {
    background: rgba(255, 255, 255, 0.2);
    border-color: rgba(255, 255, 255, 0.36);
  }

  .btn:active:not(:disabled) {
    transform: translateY(1px);
  }

  .btn:focus-visible {
    outline: 2px solid var(--accent-color, #ff9800);
    outline-offset: 2px;
  }

  .btn:disabled {
    opacity: 0.42;
    cursor: not-allowed;
  }

  .btn--icon {
    width: 34px;
    padding: 0;
  }

  /* ==========================================================================
     Prompt Bar Composer
     ========================================================================== */

  .prompt-bar {
    padding: 12px 20px;
    background: var(--secondary-background-color, #f5f5f5);
  }

  .prompt-bar__composer {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    padding: 6px 8px 6px 14px;
    background: var(--card-background-color, #ffffff);
    border: 1.5px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 1px 3px rgba(0, 0, 0, 0.06));
    transition:
      border-color 160ms ease,
      box-shadow 160ms ease;
  }

  .prompt-bar__composer:focus-within {
    border-color: var(--primary-color, #03a9f4);
    box-shadow: 0 0 0 3px color-mix(in srgb, var(--primary-color, #03a9f4) 18%, transparent);
  }

  .prompt-bar__input {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 36px;
    max-height: 120px;
    padding: 7px 0;
    border: none;
    outline: none;
    background: transparent;
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.9375rem;
    line-height: 1.45;
    resize: none;
    overflow-y: auto;
  }

  .prompt-bar__input::placeholder {
    color: var(--secondary-text-color, #727272);
    opacity: 0.85;
    transition: opacity 220ms ease;
  }

  .prompt-bar__input:focus::placeholder {
    opacity: 0.55;
  }

  .prompt-bar__input:disabled {
    opacity: 0.6;
    cursor: not-allowed;
  }

  .prompt-bar__controls {
    display: flex;
    align-items: center;
    gap: 6px;
    flex-shrink: 0;
  }

  .prompt-bar__suggest {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    height: 34px;
    padding: 0 11px;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: 8px;
    background: var(--secondary-background-color, #f5f5f5);
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    white-space: nowrap;
    transition:
      background-color 140ms ease,
      border-color 140ms ease,
      color 140ms ease,
      opacity 140ms ease;
  }

  .prompt-bar__suggest:hover:not(:disabled) {
    border-color: var(--accent-color, #ff9800);
    color: var(--accent-color, #ff9800);
    background: color-mix(in srgb, var(--accent-color, #ff9800) 10%, transparent);
  }

  .prompt-bar__suggest:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  .prompt-bar__suggest:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .prompt-bar__suggest--loading {
    pointer-events: none;
  }

  .prompt-bar__agent-select {
    height: 34px;
    max-width: 190px;
    padding: 0 26px 0 10px;
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.14));
    border-radius: 8px;
    background-color: var(--secondary-background-color, #f5f5f5);
    color: var(--primary-text-color, #212121);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    text-overflow: ellipsis;
    transition:
      border-color 140ms ease,
      background-color 140ms ease;
  }

  .prompt-bar__agent-select:hover:not(:disabled) {
    border-color: var(--primary-color, #03a9f4);
  }

  .prompt-bar__agent-select:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  .prompt-bar__agent-select:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .prompt-bar__submit {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    height: 34px;
    padding: 0 14px;
    border: none;
    border-radius: 8px;
    background: var(--primary-color, #03a9f4);
    color: #ffffff;
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition:
      filter 140ms ease,
      opacity 140ms ease,
      transform 100ms ease;
  }

  .prompt-bar__submit:hover:not(:disabled) {
    filter: brightness(1.08);
  }

  .prompt-bar__submit:active:not(:disabled) {
    transform: translateY(1px);
  }

  .prompt-bar__submit:focus-visible {
    outline: 2px solid var(--accent-color, #ff9800);
    outline-offset: 2px;
  }

  .prompt-bar__submit:disabled {
    opacity: 0.45;
    cursor: not-allowed;
  }

  .spinner {
    display: inline-block;
    width: 14px;
    height: 14px;
    border: 2px solid currentColor;
    border-right-color: transparent;
    border-radius: 50%;
    flex-shrink: 0;
    animation: genie-spin 700ms linear infinite;
  }

  /* ==========================================================================
     Assistant Message Banner
     ========================================================================== */

  .assistant-banner {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 20px;
    background: var(--card-background-color, #ffffff);
    border-top: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-left: 3px solid var(--primary-color, #03a9f4);
    color: var(--primary-text-color, #212121);
    animation: genie-fade-in 200ms ease-out;
  }

  .assistant-banner__content {
    flex: 1 1 auto;
    min-width: 0;
  }

  .assistant-banner__text {
    margin: 0;
    font-size: 0.875rem;
    line-height: 1.5;
    color: var(--primary-text-color, #212121);
    white-space: pre-wrap;
    word-break: break-word;
  }

  .assistant-banner__text--collapsed {
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
  }

  .assistant-banner__actions {
    display: flex;
    align-items: center;
    gap: 4px;
    flex-shrink: 0;
  }

  .assistant-banner__actions button {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 28px;
    height: 28px;
    padding: 0 8px;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: var(--secondary-text-color, #727272);
    font-family: inherit;
    font-size: 0.8125rem;
    font-weight: 500;
    cursor: pointer;
    transition:
      background-color 140ms ease,
      color 140ms ease;
  }

  .assistant-banner__actions button:hover {
    background: var(--secondary-background-color, rgba(0, 0, 0, 0.06));
    color: var(--primary-text-color, #212121);
  }

  .assistant-banner__actions button:focus-visible {
    outline: 2px solid var(--primary-color, #03a9f4);
    outline-offset: 1px;
  }

  /* ==========================================================================
     Error Banner
     ========================================================================== */

  .error-banner {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 20px;
    background: color-mix(in srgb, var(--error-color, #db4437) 10%, var(--card-background-color, #ffffff));
    border-top: 1px solid color-mix(in srgb, var(--error-color, #db4437) 30%, transparent);
    border-left: 3px solid var(--error-color, #db4437);
    color: var(--error-color, #db4437);
    font-size: 0.875rem;
    animation: genie-fade-in 180ms ease-out;
  }

  .error-banner__text {
    flex: 1 1 auto;
    min-width: 0;
    margin: 0;
    line-height: 1.45;
    word-break: break-word;
  }

  .error-banner__dismiss {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 28px;
    height: 28px;
    padding: 0;
    border: none;
    border-radius: 6px;
    background: transparent;
    color: inherit;
    font-size: 1.125rem;
    line-height: 1;
    cursor: pointer;
    flex-shrink: 0;
    transition: background-color 140ms ease;
  }

  .error-banner__dismiss:hover {
    background: color-mix(in srgb, var(--error-color, #db4437) 14%, transparent);
  }

  .error-banner__dismiss:focus-visible {
    outline: 2px solid var(--error-color, #db4437);
    outline-offset: 1px;
  }

  /* ==========================================================================
     Main Card Canvas
     ========================================================================== */

  .canvas {
    flex: 1 1 auto;
    min-height: 0;
    overflow-y: auto;
    overflow-x: hidden;
    padding: 20px;
    background: var(--primary-background-color, #fafafa);
  }

  .canvas--grid {
    display: grid;
    grid-template-columns: repeat(var(--genie-columns, 2), minmax(0, 1fr));
    gap: 16px;
    align-items: start;
    align-content: start;
  }

  .canvas--masonry {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
    align-items: start;
    align-content: start;
  }

  .canvas--grid > genie-card-boundary[full-width],
  .canvas--masonry > genie-card-boundary[full-width] {
    grid-column: 1 / -1;
  }

  /* ==========================================================================
     Empty State
     ========================================================================== */

  .empty-state {
    display: flex;
    align-items: center;
    justify-content: center;
    min-height: 100%;
    padding: 32px 16px;
    animation: genie-fade-in 260ms ease-out;
  }

  .empty-state__card {
    display: flex;
    flex-direction: column;
    align-items: center;
    text-align: center;
    max-width: 460px;
    width: 100%;
    padding: 36px 28px;
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, rgba(0, 0, 0, 0.1));
    border-radius: var(--ha-card-border-radius, 12px);
    box-shadow: var(--ha-card-box-shadow, 0 2px 8px rgba(0, 0, 0, 0.06));
  }

  .empty-state__icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 56px;
    height: 56px;
    margin-bottom: 16px;
    border-radius: 16px;
    background: color-mix(in srgb, var(--primary-color, #03a9f4) 12%, transparent);
    color: var(--primary-color, #03a9f4);
    font-size: 1.75rem;
    line-height: 1;
  }

  .empty-state__title {
    margin: 0 0 8px;
    font-size: 1.125rem;
    font-weight: 600;
    color: var(--primary-text-color, #212121);
  }

  .empty-state__subtitle {
    margin: 0;
    font-size: 0.9rem;
    line-height: 1.55;
    color: var(--secondary-text-color, #727272);
  }

  /* ==========================================================================
     Animations
     ========================================================================== */

  @keyframes genie-pulse {
    0%,
    100% {
      opacity: 1;
      transform: scale(1);
    }
    50% {
      opacity: 0.45;
      transform: scale(0.8);
    }
  }

  @keyframes genie-spin {
    from {
      transform: rotate(0deg);
    }
    to {
      transform: rotate(360deg);
    }
  }

  @keyframes genie-fade-in {
    from {
      opacity: 0;
      transform: translateY(-4px);
    }
    to {
      opacity: 1;
      transform: translateY(0);
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .status-dot,
    .spinner,
    .status-pill,
    .assistant-banner,
    .error-banner,
    .empty-state {
      animation: none;
    }
  }

  /* ==========================================================================
     Responsive / Narrow Layout
     ========================================================================== */

  :host([narrow]) .header {
    flex-wrap: wrap;
    padding: 10px 14px;
    gap: 8px;
  }

  :host([narrow]) .header__title {
    font-size: 1.1rem;
  }

  :host([narrow]) .header__actions {
    width: 100%;
    justify-content: flex-end;
  }

  :host([narrow]) .prompt-bar {
    padding: 10px 14px;
  }

  :host([narrow]) .prompt-bar__composer {
    flex-direction: column;
    align-items: stretch;
    padding: 8px 10px;
    gap: 8px;
  }

  :host([narrow]) .prompt-bar__input {
    width: 100%;
    padding: 4px 2px;
  }

  :host([narrow]) .prompt-bar__controls {
    width: 100%;
    flex-wrap: wrap;
    justify-content: flex-end;
  }

  :host([narrow]) .prompt-bar__agent-select {
    flex: 1 1 120px;
    max-width: none;
  }

  :host([narrow]) .assistant-banner,
  :host([narrow]) .error-banner {
    padding: 10px 14px;
  }

  :host([narrow]) .canvas {
    padding: 14px;
  }

  :host([narrow]) .canvas--grid,
  :host([narrow]) .canvas--masonry {
    grid-template-columns: 1fr;
    gap: 12px;
  }

  :host([narrow]) .empty-state__card {
    padding: 28px 20px;
  }
`;
