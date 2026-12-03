import { afterEach, describe, expect, it, vi } from "vitest";
import "./card-error-boundary";
import type { GenieCardBoundary } from "./card-error-boundary";
import type { CardConfig, HomeAssistant, LovelaceCardElement } from "./types";

function makeHass(overrides: Partial<HomeAssistant> = {}): HomeAssistant {
  return {
    connection: {
      sendMessagePromise: vi.fn(),
      subscribeMessage: vi.fn(),
    },
    states: {},
    language: "en",
    ...overrides,
  };
}

async function flushBoundary(el: GenieCardBoundary): Promise<void> {
  await el.updateComplete;
  await new Promise((resolve) => setTimeout(resolve, 0));
  await el.updateComplete;
}

async function mountBoundary(
  props: Partial<
    Pick<GenieCardBoundary, "config" | "hass" | "highlighted" | "canUndo">
  > = {},
): Promise<GenieCardBoundary> {
  const el = document.createElement("genie-card-boundary") as GenieCardBoundary;
  if ("hass" in props) {
    el.hass = props.hass;
  }
  if ("config" in props) {
    el.config = props.config;
  }
  if ("highlighted" in props && props.highlighted !== undefined) {
    el.highlighted = props.highlighted;
  }
  if ("canUndo" in props && props.canUndo !== undefined) {
    el.canUndo = props.canUndo;
  }
  document.body.appendChild(el);
  await flushBoundary(el);
  return el;
}

describe("<genie-card-boundary>", () => {
  afterEach(() => {
    delete window.loadCardHelpers;
    document.body.innerHTML = "";
    vi.restoreAllMocks();
  });

  it("renders a card element via loadCardHelpers and passes hass to it", async () => {
    const cardEl = document.createElement("div") as LovelaceCardElement;
    cardEl.dataset.testid = "mock-card";

    const createCardElement = vi.fn().mockReturnValue(cardEl);
    window.loadCardHelpers = vi.fn().mockResolvedValue({ createCardElement });

    const hass = makeHass();
    const config: CardConfig = { type: "entities", title: "Lights" };

    const boundary = await mountBoundary({ config, hass });

    expect(window.loadCardHelpers).toHaveBeenCalledTimes(1);
    expect(createCardElement).toHaveBeenCalledTimes(1);
    expect(createCardElement).toHaveBeenCalledWith(config);

    const mount = boundary.shadowRoot?.querySelector(".card-mount");
    expect(mount).not.toBeNull();
    expect(mount?.firstElementChild).toBe(cardEl);
    expect(cardEl.hass).toBe(hass);
    expect(boundary.shadowRoot?.querySelector(".card-error")).toBeNull();
  });

  it("updates hass on the mounted card without recreating the card element", async () => {
    const cardEl = document.createElement("div") as LovelaceCardElement;
    const createCardElement = vi.fn().mockReturnValue(cardEl);
    window.loadCardHelpers = vi.fn().mockResolvedValue({ createCardElement });

    const initialHass = makeHass({ language: "en" });
    const updatedHass = makeHass({ language: "fr" });
    const config: CardConfig = { type: "sensor", entity: "sensor.temp" };

    const boundary = await mountBoundary({ config, hass: initialHass });
    expect(createCardElement).toHaveBeenCalledTimes(1);
    expect(cardEl.hass).toBe(initialHass);

    boundary.hass = updatedHass;
    await flushBoundary(boundary);

    expect(createCardElement).toHaveBeenCalledTimes(1);
    expect(boundary.shadowRoot?.querySelector(".card-mount")?.firstElementChild).toBe(
      cardEl,
    );
    expect(cardEl.hass).toBe(updatedHass);
  });

  describe("when window.loadCardHelpers is unavailable", () => {
    it("uses a registered custom element and calls setConfig", async () => {
      const tag = "genie-test-registered-card";
      const setConfigSpy = vi.fn();

      if (!customElements.get(tag)) {
        class MockCustomCard extends HTMLElement {
          public hass?: HomeAssistant;
          public setConfig(cfg: CardConfig): void {
            setConfigSpy(cfg);
          }
        }
        customElements.define(tag, MockCustomCard);
      }

      const hass = makeHass();
      const config: CardConfig = {
        type: `custom:${tag}`,
        entity: "light.desk",
      };

      const boundary = await mountBoundary({ config, hass });

      const mounted = boundary.shadowRoot?.querySelector(".card-mount")
        ?.firstElementChild as LovelaceCardElement | null;
      expect(mounted).not.toBeNull();
      expect(mounted?.tagName.toLowerCase()).toBe(tag);
      expect(setConfigSpy).toHaveBeenCalledTimes(1);
      expect(setConfigSpy).toHaveBeenCalledWith(config);
      expect(mounted?.hass).toBe(hass);
      expect(boundary.shadowRoot?.querySelector(".card-fallback")).toBeNull();
    });

    it("uses a registered core hui-<type>-card element and calls setConfig", async () => {
      const tag = "hui-genietestcore-card";
      const setConfigSpy = vi.fn();

      if (!customElements.get(tag)) {
        class MockCoreCard extends HTMLElement {
          public hass?: HomeAssistant;
          public setConfig(cfg: CardConfig): void {
            setConfigSpy(cfg);
          }
        }
        customElements.define(tag, MockCoreCard);
      }

      const hass = makeHass();
      const config: CardConfig = { type: "genietestcore", title: "Core" };

      const boundary = await mountBoundary({ config, hass });

      const mounted = boundary.shadowRoot?.querySelector(".card-mount")
        ?.firstElementChild as LovelaceCardElement | null;
      expect(mounted?.tagName.toLowerCase()).toBe(tag);
      expect(setConfigSpy).toHaveBeenCalledWith(config);
      expect(mounted?.hass).toBe(hass);
    });

    it("renders lightweight .card-fallback preview when custom element is not registered", async () => {
      const config: CardConfig = {
        type: "custom:unregistered-widget-card",
        title: "Living Room",
        entity: "climate.living_room",
        entities: [
          "light.lamp_1",
          { entity: "light.lamp_2" },
          "sensor.temp",
          "sensor.humidity",
          "switch.fan",
        ],
      };

      const boundary = await mountBoundary({ config, hass: makeHass() });

      const fallback = boundary.shadowRoot?.querySelector(".card-fallback");
      expect(fallback).not.toBeNull();
      expect(fallback?.getAttribute("data-card-type")).toBe(
        "custom:unregistered-widget-card",
      );
      expect(
        fallback?.querySelector(".card-fallback__title")?.textContent?.trim(),
      ).toBe("Living Room");
      expect(
        fallback?.querySelector(".card-fallback__type")?.textContent?.trim(),
      ).toBe("custom:unregistered-widget-card");

      const entitiesText =
        fallback
          ?.querySelector(".card-fallback__entities")
          ?.textContent?.trim() ?? "";
      expect(entitiesText).toContain("climate.living_room");
      expect(entitiesText).toContain("light.lamp_1");
      expect(entitiesText).toContain("light.lamp_2");
      expect(entitiesText).toContain("(+1 more)");
    });
  });

  it("catches synchronous errors thrown by createCardElement and renders .card-error", async () => {
    const createCardElement = vi.fn(() => {
      throw new Error("Sync boom in createCardElement");
    });
    window.loadCardHelpers = vi.fn().mockResolvedValue({ createCardElement });

    const boundary = await mountBoundary({
      config: { type: "entities" },
      hass: makeHass(),
    });

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__badge")?.textContent?.trim(),
    ).toBe("entities");
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toBe("Sync boom in createCardElement");

    const buttons = Array.from(
      errorBox?.querySelectorAll<HTMLButtonElement>("button.card-error__btn") ??
        [],
    );
    expect(buttons.map((b) => b.textContent?.trim())).toEqual([
      "Undo",
      "Dismiss",
    ]);
  });

  it("catches rejected loadCardHelpers() promise and renders .card-error", async () => {
    window.loadCardHelpers = vi
      .fn()
      .mockRejectedValue(new Error("Failed to load helpers"));

    const boundary = await mountBoundary({
      config: { type: "gauge" },
      hass: makeHass(),
    });

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__badge")?.textContent?.trim(),
    ).toBe("gauge");
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toBe("Failed to load helpers");
  });

  it("catches rejected createCardElement() promise and renders .card-error", async () => {
    const createCardElement = vi
      .fn()
      .mockRejectedValue(new Error("Async card creation failed"));
    window.loadCardHelpers = vi.fn().mockResolvedValue({ createCardElement });

    const boundary = await mountBoundary({
      config: { type: "thermostat" },
      hass: makeHass(),
    });

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__badge")?.textContent?.trim(),
    ).toBe("thermostat");
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toBe("Async card creation failed");
  });

  it("catches set hass() throwing on the child card element without crashing the host", async () => {
    let shouldThrow = false;
    const cardEl = document.createElement("div") as LovelaceCardElement;
    Object.defineProperty(cardEl, "hass", {
      configurable: true,
      get() {
        return undefined;
      },
      set() {
        if (shouldThrow) {
          throw new Error("Child hass setter exploded");
        }
      },
    });

    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn().mockReturnValue(cardEl),
    });

    const boundary = await mountBoundary({
      config: { type: "markdown" },
      hass: makeHass(),
    });

    expect(boundary.shadowRoot?.querySelector(".card-error")).toBeNull();

    shouldThrow = true;
    boundary.hass = makeHass({ language: "de" });
    await flushBoundary(boundary);

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toBe("Child hass setter exploded");
    expect(boundary.shadowRoot?.querySelector(".card-mount")).toBeNull();
  });

  it("catches hui-error-card returned by loadCardHelpers and shows recoverable .card-error", async () => {
    const huiError = document.createElement("hui-error-card") as HTMLElement & {
      _config?: { error?: string };
    };
    huiError._config = { error: "Custom element doesn't exist: foo-card." };

    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn().mockReturnValue(huiError),
    });

    const boundary = await mountBoundary({
      config: { type: "custom:foo-card" },
      hass: makeHass(),
    });

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__badge")?.textContent?.trim(),
    ).toBe("custom:foo-card");
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toBe("Custom element doesn't exist: foo-card.");
  });

  it("handles invalid config (missing or empty type) gracefully in .card-error", async () => {
    const boundary = await mountBoundary({
      config: { type: "   " },
      hass: makeHass(),
    });

    const errorBox = boundary.shadowRoot?.querySelector(".card-error");
    expect(errorBox).not.toBeNull();
    expect(
      errorBox?.querySelector(".card-error__badge")?.textContent?.trim(),
    ).toBe("unknown");
    expect(
      errorBox?.querySelector(".card-error__detail")?.textContent?.trim(),
    ).toContain("Invalid card configuration");
  });

  it("dispatches genie-card-undo on Undo click and hides + dispatches genie-card-dismiss on Dismiss click", async () => {
    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn(() => {
        throw new Error("Render failure");
      }),
    });

    const config: CardConfig = { type: "broken-card" };
    const boundary = await mountBoundary({
      config,
      hass: makeHass(),
      canUndo: true,
    });

    const undoEvents: CustomEvent[] = [];
    const dismissEvents: CustomEvent[] = [];
    document.body.addEventListener("genie-card-undo", (e) => {
      undoEvents.push(e as CustomEvent);
    });
    document.body.addEventListener("genie-card-dismiss", (e) => {
      dismissEvents.push(e as CustomEvent);
    });

    const buttons = boundary.shadowRoot?.querySelectorAll<HTMLButtonElement>(
      "button.card-error__btn",
    );
    expect(buttons?.length).toBe(2);

    const undoBtn = buttons?.[0];
    const dismissBtn = buttons?.[1];

    expect(undoBtn?.disabled).toBe(false);
    undoBtn?.click();

    expect(undoEvents).toHaveLength(1);
    expect(undoEvents[0].bubbles).toBe(true);
    expect(undoEvents[0].composed).toBe(true);

    dismissBtn?.click();
    await flushBoundary(boundary);

    expect(dismissEvents).toHaveLength(1);
    expect(dismissEvents[0].bubbles).toBe(true);
    expect(dismissEvents[0].composed).toBe(true);
    expect(dismissEvents[0].detail).toEqual({ config });
    expect(boundary.shadowRoot?.querySelector(".card-error")).toBeNull();
    expect(boundary.shadowRoot?.querySelector(".card-mount")).toBeNull();
  });

  it("disables the Undo button when canUndo is false", async () => {
    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn(() => {
        throw new Error("Cannot undo");
      }),
    });

    const boundary = await mountBoundary({
      config: { type: "broken-card" },
      hass: makeHass(),
      canUndo: false,
    });

    const undoBtn = boundary.shadowRoot?.querySelector<HTMLButtonElement>(
      "button.card-error__btn--primary",
    );
    expect(undoBtn?.disabled).toBe(true);
  });

  it("reflects the highlighted attribute when set to true", async () => {
    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn().mockReturnValue(document.createElement("div")),
    });

    const boundary = await mountBoundary({
      config: { type: "entities" },
      hass: makeHass(),
      highlighted: false,
    });

    expect(boundary.hasAttribute("highlighted")).toBe(false);

    boundary.highlighted = true;
    await boundary.updateComplete;
    expect(boundary.hasAttribute("highlighted")).toBe(true);

    boundary.highlighted = false;
    await boundary.updateComplete;
    expect(boundary.hasAttribute("highlighted")).toBe(false);
  });

  it("extracts _config.message from hui-error-card returned by Home Assistant", async () => {
    const errorCard = document.createElement("hui-error-card") as HTMLElement & {
      _config?: { type: string; message: string };
    };
    errorCard._config = { type: "error", message: "device is required" };

    window.loadCardHelpers = vi.fn().mockResolvedValue({
      createCardElement: vi.fn().mockReturnValue(errorCard),
    });

    const boundary = await mountBoundary({
      config: { type: "custom:kiosk-satellite-card", entity: "assist_satellite.test" },
      hass: makeHass(),
    });

    const detail = boundary.shadowRoot?.querySelector(".card-error__detail");
    expect(detail?.textContent?.trim()).toBe("device is required");
  });
});
