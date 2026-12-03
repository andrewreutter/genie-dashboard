import { afterEach, describe, expect, it, vi } from "vitest";
import "./genie-dashboard-panel";
import {
  ADD_ASSISTANT_POLL_INTERVAL_MS,
  ADD_ASSISTANT_POLL_TIMEOUT_MS,
  CARD_HIGHLIGHT_MS,
  CREATE_AGENT_PATH,
  CREATE_NEW_AGENT_VALUE,
  EXAMPLE_PLACEHOLDERS,
  PLACEHOLDER_ROTATION_MS,
  cancelPendingAddAssistantDialog,
} from "./genie-dashboard-panel";
import type { GenieDashboardPanel } from "./genie-dashboard-panel";
import type { GenieCardBoundary } from "./card-error-boundary";
import type {
  AgentInfo,
  CardConfig,
  DashboardState,
  GeniePanelConfig,
  GenieWsEvent,
  HomeAssistant,
  PanelInfo,
  PromptResponse,
  SuggestResponse,
  UndoRedoResponse,
} from "./types";

const DEFAULT_ENTRY_ID = "entry-genie-1";

function makeState(overrides: Partial<DashboardState> = {}): DashboardState {
  return {
    entry_id: DEFAULT_ENTRY_ID,
    title: "Living Room Genie",
    icon: "mdi:magic-staff",
    url_path: "genie-living-room",
    cards: [],
    layout: { type: "masonry" },
    revision_index: -1,
    revision_count: 0,
    can_undo: false,
    can_redo: false,
    busy: false,
    last_assistant_message: null,
    default_agent_id: null,
    ...overrides,
  };
}

function makeAgents(overrides?: AgentInfo[]): AgentInfo[] {
  return (
    overrides ?? [
      {
        agent_id: "conversation.home_assistant",
        name: "Home Assistant",
        is_default: false,
      },
      {
        agent_id: "conversation.openai",
        name: "OpenAI Assistant",
        is_default: true,
      },
    ]
  );
}

function makePanelInfo(
  entryId = DEFAULT_ENTRY_ID,
  title = "Living Room Genie",
): PanelInfo<GeniePanelConfig> {
  return {
    component_name: "custom",
    config: {
      entry_id: entryId,
      title,
    },
    icon: "mdi:magic-staff",
    title,
    url_path: "genie-living-room",
  };
}

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (reason?: unknown) => void;
}

function createDeferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

interface MockWsHarness {
  hass: HomeAssistant;
  sendMessagePromise: ReturnType<typeof vi.fn>;
  subscribeMessage: ReturnType<typeof vi.fn>;
  unsubscribe: ReturnType<typeof vi.fn>;
  emitEvent: (event: GenieWsEvent) => void;
  setHandler: (
    type: string,
    handler: (msg: Record<string, unknown>) => unknown | Promise<unknown>,
  ) => void;
}

interface MountOptions {
  state?: Partial<DashboardState>;
  agents?: AgentInfo[];
  entryId?: string;
  panelTitle?: string;
  handlers?: Record<
    string,
    (msg: Record<string, unknown>) => unknown | Promise<unknown>
  >;
}

function createMockWs(options: MountOptions = {}): MockWsHarness {
  const initialState = makeState({
    entry_id: options.entryId ?? DEFAULT_ENTRY_ID,
    ...options.state,
  });
  const agents = makeAgents(options.agents);
  const customHandlers = new Map<
    string,
    (msg: Record<string, unknown>) => unknown | Promise<unknown>
  >(Object.entries(options.handlers ?? {}));

  const unsubscribe = vi.fn().mockResolvedValue(undefined);
  let wsCallback: ((event: GenieWsEvent) => void) | null = null;

  const sendMessagePromise = vi.fn(
    async (msg: Record<string, unknown>): Promise<unknown> => {
      const msgType = String(msg.type ?? "");
      const custom = customHandlers.get(msgType);
      if (custom) {
        return await custom(msg);
      }

      switch (msgType) {
        case "genie_dashboard/get":
          return initialState;
        case "genie_dashboard/list_agents":
          return { agents };
        case "genie_dashboard/suggest":
          return {
            suggestion: "Add a climate card for the living room",
          } satisfies SuggestResponse;
        case "genie_dashboard/prompt":
          return {
            assistant_message: "Updated your dashboard.",
            mutated: true,
            state: makeState({
              ...initialState,
              cards: [{ type: "entities", title: "Lights" }],
              revision_index: 0,
              revision_count: 1,
              can_undo: true,
              can_redo: false,
              last_assistant_message: "Updated your dashboard.",
            }),
          } satisfies PromptResponse;
        case "genie_dashboard/undo":
          return {
            state: makeState({
              ...initialState,
              cards: [],
              revision_index: -1,
              revision_count: 1,
              can_undo: false,
              can_redo: true,
            }),
          } satisfies UndoRedoResponse;
        case "genie_dashboard/redo":
          return {
            state: makeState({
              ...initialState,
              cards: [{ type: "entities", title: "Restored Card" }],
              revision_index: 0,
              revision_count: 1,
              can_undo: true,
              can_redo: false,
            }),
          } satisfies UndoRedoResponse;
        default:
          throw new Error(`Unexpected WS message type: ${msgType}`);
      }
    },
  );

  const subscribeMessage = vi.fn(
    async (
      callback: (event: GenieWsEvent) => void,
      _subscribeMsg: Record<string, unknown>,
    ) => {
      wsCallback = callback;
      return unsubscribe;
    },
  );

  const hass: HomeAssistant = {
    connection: {
      sendMessagePromise:
        sendMessagePromise as HomeAssistant["connection"]["sendMessagePromise"],
      subscribeMessage:
        subscribeMessage as HomeAssistant["connection"]["subscribeMessage"],
    },
    states: {},
    language: "en",
  };

  return {
    hass,
    sendMessagePromise,
    subscribeMessage,
    unsubscribe,
    emitEvent: (event: GenieWsEvent) => {
      if (!wsCallback) {
        throw new Error("WebSocket subscriber callback is not registered yet");
      }
      wsCallback(event);
    },
    setHandler: (type, handler) => {
      customHandlers.set(type, handler);
    },
  };
}

async function flushMicrotasks(el?: GenieDashboardPanel): Promise<void> {
  for (let i = 0; i < 6; i += 1) {
    await Promise.resolve();
  }
  if (el) {
    await el.updateComplete;
  }
  for (let i = 0; i < 4; i += 1) {
    await Promise.resolve();
  }
  if (el) {
    await el.updateComplete;
  }
}

async function mountPanel(
  options: MountOptions = {},
): Promise<{ panel: GenieDashboardPanel; ws: MockWsHarness }> {
  const ws = createMockWs(options);
  const panel = document.createElement(
    "genie-dashboard-panel",
  ) as GenieDashboardPanel;
  panel.hass = ws.hass;
  panel.panel = makePanelInfo(
    options.entryId ?? DEFAULT_ENTRY_ID,
    options.panelTitle ?? options.state?.title ?? "Living Room Genie",
  );
  document.body.appendChild(panel);
  await flushMicrotasks(panel);
  return { panel, ws };
}

function getPromptInput(panel: GenieDashboardPanel): HTMLTextAreaElement {
  const el = panel.shadowRoot?.querySelector<HTMLTextAreaElement>(
    "textarea.prompt-bar__input",
  );
  if (!el) {
    throw new Error("Expected textarea.prompt-bar__input to exist");
  }
  return el;
}

function getAgentSelect(panel: GenieDashboardPanel): HTMLSelectElement {
  const el = panel.shadowRoot?.querySelector<HTMLSelectElement>(
    "select.prompt-bar__agent-select",
  );
  if (!el) {
    throw new Error("Expected select.prompt-bar__agent-select to exist");
  }
  return el;
}

function getActionButton(
  panel: GenieDashboardPanel,
  action: string,
): HTMLButtonElement {
  const el = panel.shadowRoot?.querySelector<HTMLButtonElement>(
    `button[data-action="${action}"]`,
  );
  if (!el) {
    throw new Error(`Expected button[data-action="${action}"] to exist`);
  }
  return el;
}

function setTextareaValue(input: HTMLTextAreaElement, value: string): void {
  input.value = value;
  input.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
}

describe("<genie-dashboard-panel>", () => {
  afterEach(() => {
    cancelPendingAddAssistantDialog();
    vi.useRealTimers();
    document.body.innerHTML = "";
    window.history.replaceState(null, "", "/");
    vi.restoreAllMocks();
  });

  describe("1. Initial load & empty state", () => {
    it("calls get, list_agents, and subscribe on mount and renders empty state", async () => {
      const { panel, ws } = await mountPanel({
        state: {
          title: "My Smart Home",
          cards: [],
          revision_count: 0,
          revision_index: -1,
          can_undo: false,
          can_redo: false,
        },
      });

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/get",
        entry_id: DEFAULT_ENTRY_ID,
      });
      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/list_agents",
      });
      expect(ws.subscribeMessage).toHaveBeenCalledTimes(1);
      expect(ws.subscribeMessage).toHaveBeenCalledWith(expect.any(Function), {
        type: "genie_dashboard/subscribe",
        entry_id: DEFAULT_ENTRY_ID,
      });

      const title = panel.shadowRoot
        ?.querySelector(".header__title")
        ?.textContent?.trim();
      expect(title).toBe("My Smart Home");

      const emptyState = panel.shadowRoot?.querySelector(".empty-state");
      expect(emptyState).not.toBeNull();
      expect(
        emptyState?.querySelector(".empty-state__title")?.textContent?.trim(),
      ).toBe("My Smart Home");

      expect(getActionButton(panel, "undo").disabled).toBe(true);
      expect(getActionButton(panel, "redo").disabled).toBe(true);

      const revisionBadge = panel.shadowRoot?.querySelector(".revision-badge");
      expect(revisionBadge?.textContent?.trim()).toBe("0 revisions");
      expect(revisionBadge?.getAttribute("data-revision-count")).toBe("0");
    });

    it("pre-selects the agent marked is_default when state.default_agent_id is null", async () => {
      const { panel } = await mountPanel({
        state: { default_agent_id: null },
        agents: [
          { agent_id: "agent.alpha", name: "Alpha", is_default: false },
          { agent_id: "agent.beta", name: "Beta", is_default: true },
        ],
      });

      const select = getAgentSelect(panel);
      expect(select.value).toBe("agent.beta");
    });

    it("prefers state.default_agent_id over agent.is_default when present", async () => {
      const { panel } = await mountPanel({
        state: { default_agent_id: "agent.alpha" },
        agents: [
          { agent_id: "agent.alpha", name: "Alpha", is_default: false },
          { agent_id: "agent.beta", name: "Beta", is_default: true },
        ],
      });

      const select = getAgentSelect(panel);
      expect(select.value).toBe("agent.alpha");
    });
  });

  describe("2. Rotating placeholders", () => {
    it("cycles through EXAMPLE_PLACEHOLDERS every PLACEHOLDER_ROTATION_MS when empty and unfocused", async () => {
      vi.useFakeTimers();

      const { panel } = await mountPanel();
      const input = getPromptInput(panel);

      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[0]);

      await vi.advanceTimersByTimeAsync(PLACEHOLDER_ROTATION_MS);
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[1]);

      await vi.advanceTimersByTimeAsync(PLACEHOLDER_ROTATION_MS);
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[2]);

      // Wrap around past the end of EXAMPLE_PLACEHOLDERS.
      await vi.advanceTimersByTimeAsync(
        PLACEHOLDER_ROTATION_MS * (EXAMPLE_PLACEHOLDERS.length - 2),
      );
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[0]);
    });

    it("does NOT rotate while the input is focused or has non-empty text", async () => {
      vi.useFakeTimers();

      const { panel } = await mountPanel();
      const input = getPromptInput(panel);

      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[0]);

      // Focusing pauses rotation.
      input.dispatchEvent(new Event("focus"));
      await panel.updateComplete;

      await vi.advanceTimersByTimeAsync(PLACEHOLDER_ROTATION_MS * 3);
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[0]);

      // Blurring while empty resumes rotation.
      input.dispatchEvent(new Event("blur"));
      await panel.updateComplete;

      await vi.advanceTimersByTimeAsync(PLACEHOLDER_ROTATION_MS);
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[1]);

      // Entering non-empty text pauses rotation even while unfocused.
      setTextareaValue(input, "Show lights");
      await panel.updateComplete;

      await vi.advanceTimersByTimeAsync(PLACEHOLDER_ROTATION_MS * 3);
      await panel.updateComplete;
      expect(input.placeholder).toBe(EXAMPLE_PLACEHOLDERS[1]);
    });
  });

  describe("3. Agent dropdown & '+ Create new agent...' navigation", () => {
    it("renders agents, a disabled divider, and '+ Create new agent...' and navigates to Voice Assistants while restoring value", async () => {
      const agents: AgentInfo[] = [
        { agent_id: "agent.ha", name: "Home Assistant", is_default: false },
        { agent_id: "agent.claude", name: "Claude", is_default: true },
      ];
      const { panel } = await mountPanel({ agents });

      const select = getAgentSelect(panel);
      const options = Array.from(select.querySelectorAll("option"));

      expect(options).toHaveLength(4);
      expect(options[0].value).toBe("agent.ha");
      expect(options[0].textContent?.trim()).toBe("Home Assistant");
      expect(options[1].value).toBe("agent.claude");
      expect(options[1].textContent?.trim()).toBe("Claude");
      expect(options[2].disabled).toBe(true);
      expect(options[2].value).toBe("__divider__");
      expect(options[3].value).toBe(CREATE_NEW_AGENT_VALUE);
      expect(options[3].textContent?.trim()).toBe("+ Create new agent...");

      expect(select.value).toBe("agent.claude");
      expect(CREATE_AGENT_PATH).toBe("/config/voice-assistants/assistants");

      const pushStateSpy = vi.spyOn(window.history, "pushState");
      const locationChangedHandler = vi.fn();
      window.addEventListener("location-changed", locationChangedHandler);

      try {
        select.value = CREATE_NEW_AGENT_VALUE;
        select.dispatchEvent(new Event("change", { bubbles: true }));
        await panel.updateComplete;

        expect(pushStateSpy).toHaveBeenCalledTimes(1);
        expect(pushStateSpy).toHaveBeenCalledWith(null, "", CREATE_AGENT_PATH);
        expect(locationChangedHandler).toHaveBeenCalledTimes(1);
        expect(select.value).toBe("agent.claude");
      } finally {
        window.removeEventListener("location-changed", locationChangedHandler);
      }
    });

    it("opens the Add assistant dialog once <assist-pref> mounts inside Home Assistant's shadow DOM", async () => {
      vi.useFakeTimers();

      const { panel } = await mountPanel();
      const select = getAgentSelect(panel);

      select.value = CREATE_NEW_AGENT_VALUE;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await panel.updateComplete;

      // Simulate Home Assistant asynchronously mounting the Voice Assistants page.
      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_INTERVAL_MS * 2);

      const haRoot = document.createElement("home-assistant");
      const haRootShadow = haRoot.attachShadow({ mode: "open" });

      const haMain = document.createElement("home-assistant-main");
      const haMainShadow = haMain.attachShadow({ mode: "open" });
      haRootShadow.appendChild(haMain);

      const resolver = document.createElement("partial-panel-resolver");
      haMainShadow.appendChild(resolver);

      const configPanel = document.createElement("ha-panel-config");
      const voiceRouter = document.createElement("ha-config-voice-assistants");
      const assistantsPage = document.createElement(
        "ha-config-voice-assistants-assistants",
      );
      const assistantsShadow = assistantsPage.attachShadow({ mode: "open" });

      const assistPref = document.createElement("assist-pref");
      const assistPrefShadow = assistPref.attachShadow({ mode: "open" });
      const addButton = document.createElement("button");
      addButton.className = "add";
      const onAddClick = vi.fn();
      addButton.addEventListener("click", onAddClick);
      assistPrefShadow.appendChild(addButton);

      assistantsShadow.appendChild(assistPref);
      voiceRouter.appendChild(assistantsPage);
      configPanel.appendChild(voiceRouter);
      resolver.appendChild(configPanel);
      document.body.appendChild(haRoot);

      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_INTERVAL_MS);
      expect(onAddClick).toHaveBeenCalledTimes(1);

      // Should not trigger again on subsequent ticks.
      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_INTERVAL_MS * 5);
      expect(onAddClick).toHaveBeenCalledTimes(1);
    });

    it("falls back to calling _addPipeline() if <assist-pref> renders without a .add button", async () => {
      vi.useFakeTimers();

      const { panel } = await mountPanel();
      const select = getAgentSelect(panel);

      select.value = CREATE_NEW_AGENT_VALUE;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await panel.updateComplete;

      const assistPref = document.createElement("assist-pref") as HTMLElement & {
        _addPipeline: ReturnType<typeof vi.fn>;
      };
      assistPref._addPipeline = vi.fn();
      const shadow = assistPref.attachShadow({ mode: "open" });
      shadow.appendChild(document.createElement("div"));
      document.body.appendChild(assistPref);

      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_INTERVAL_MS);
      expect(assistPref._addPipeline).toHaveBeenCalledTimes(1);
    });

    it("stops polling cleanly if the user navigates away or times out before <assist-pref> appears", async () => {
      vi.useFakeTimers();

      const { panel } = await mountPanel();
      const select = getAgentSelect(panel);

      select.value = CREATE_NEW_AGENT_VALUE;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      await panel.updateComplete;

      // Navigate elsewhere before <assist-pref> loads.
      window.history.pushState(null, "", "/lovelace/0");
      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_INTERVAL_MS);

      const assistPref = document.createElement("assist-pref");
      const shadow = assistPref.attachShadow({ mode: "open" });
      const addButton = document.createElement("button");
      addButton.className = "add";
      const onAddClick = vi.fn();
      addButton.addEventListener("click", onAddClick);
      shadow.appendChild(addButton);
      document.body.appendChild(assistPref);

      await vi.advanceTimersByTimeAsync(ADD_ASSISTANT_POLL_TIMEOUT_MS + 500);
      expect(onAddClick).not.toHaveBeenCalled();
    });
  });

  describe("4. Suggest button", () => {
    it("enters busy state, calls suggest with selected agent_id, and populates textarea without auto-submitting", async () => {
      const suggestDeferred = createDeferred<SuggestResponse>();
      const { panel, ws } = await mountPanel({
        state: {
          can_undo: true,
          can_redo: true,
          revision_index: 0,
          revision_count: 2,
        },
        agents: [
          { agent_id: "agent.one", name: "Agent One", is_default: false },
          { agent_id: "agent.two", name: "Agent Two", is_default: true },
        ],
        handlers: {
          "genie_dashboard/suggest": () => suggestDeferred.promise,
        },
      });

      const suggestBtn = getActionButton(panel, "suggest");
      const input = getPromptInput(panel);
      const select = getAgentSelect(panel);

      suggestBtn.click();
      await panel.updateComplete;

      // While pending: busy state disables controls and shows status indicator.
      expect(suggestBtn.disabled).toBe(true);
      expect(input.disabled).toBe(true);
      expect(select.disabled).toBe(true);
      expect(getActionButton(panel, "submit").disabled).toBe(true);
      expect(getActionButton(panel, "undo").disabled).toBe(true);
      expect(getActionButton(panel, "redo").disabled).toBe(true);

      const statusPill = panel.shadowRoot?.querySelector(".status-pill");
      expect(statusPill).not.toBeNull();
      expect(statusPill?.textContent).toContain("Generating suggestion...");

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/suggest",
        entry_id: DEFAULT_ENTRY_ID,
        agent_id: "agent.two",
      });

      suggestDeferred.resolve({
        suggestion: "Build a bedroom dashboard with climate and lights",
      });
      await flushMicrotasks(panel);

      expect(input.value).toBe(
        "Build a bedroom dashboard with climate and lights",
      );
      expect(suggestBtn.disabled).toBe(false);
      expect(input.disabled).toBe(false);
      expect(panel.shadowRoot?.querySelector(".status-pill")).toBeNull();

      // Ensure prompt was NOT auto-submitted.
      const promptCalls = ws.sendMessagePromise.mock.calls.filter(
        ([msg]) =>
          (msg as Record<string, unknown>).type === "genie_dashboard/prompt",
      );
      expect(promptCalls).toHaveLength(0);
    });
  });

  describe("5. Submitting a prompt", () => {
    it("disables Send when prompt is empty/whitespace and submits when text is entered", async () => {
      const nextCards: CardConfig[] = [
        { type: "entities", title: "Living Room Lights" },
        { type: "thermostat", entity: "climate.living_room" },
      ];
      const { panel, ws } = await mountPanel({
        agents: [
          { agent_id: "agent.default", name: "Default", is_default: true },
        ],
        handlers: {
          "genie_dashboard/prompt": (): PromptResponse => ({
            assistant_message: "Added living room lights and thermostat.",
            mutated: true,
            state: makeState({
              cards: nextCards,
              revision_index: 0,
              revision_count: 1,
              can_undo: true,
              can_redo: false,
              last_assistant_message:
                "Added living room lights and thermostat.",
            }),
          }),
        },
      });

      const input = getPromptInput(panel);
      const submitBtn = getActionButton(panel, "submit");

      expect(submitBtn.disabled).toBe(true);

      setTextareaValue(input, "   \n\t  ");
      await panel.updateComplete;
      expect(submitBtn.disabled).toBe(true);

      setTextareaValue(input, "Add living room lights and thermostat");
      await panel.updateComplete;
      expect(submitBtn.disabled).toBe(false);

      const form = panel.shadowRoot?.querySelector("form.prompt-bar");
      form?.dispatchEvent(
        new Event("submit", { bubbles: true, cancelable: true }),
      );
      await flushMicrotasks(panel);

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/prompt",
        entry_id: DEFAULT_ENTRY_ID,
        prompt: "Add living room lights and thermostat",
        agent_id: "agent.default",
      });

      expect(input.value).toBe("");
      expect(submitBtn.disabled).toBe(true);

      const boundaries = panel.shadowRoot?.querySelectorAll(
        "genie-card-boundary",
      );
      expect(boundaries).toHaveLength(2);

      const revisionBadge = panel.shadowRoot?.querySelector(".revision-badge");
      expect(revisionBadge?.textContent?.trim()).toBe("Rev 1/1");

      const bannerText = panel.shadowRoot
        ?.querySelector(".assistant-banner__text")
        ?.textContent?.trim();
      expect(bannerText).toBe("Added living room lights and thermostat.");
    });

    it("submits when pressing Enter without Shift, and does not submit on Shift+Enter", async () => {
      const { panel, ws } = await mountPanel({
        agents: [{ agent_id: "agent.main", name: "Main", is_default: true }],
      });

      const input = getPromptInput(panel);
      setTextareaValue(input, "Show security summary");
      await panel.updateComplete;

      // Shift+Enter should NOT submit.
      input.dispatchEvent(
        new KeyboardEvent("keydown", {
          key: "Enter",
          shiftKey: true,
          bubbles: true,
          cancelable: true,
        }),
      );
      await flushMicrotasks(panel);

      let promptCalls = ws.sendMessagePromise.mock.calls.filter(
        ([msg]) =>
          (msg as Record<string, unknown>).type === "genie_dashboard/prompt",
      );
      expect(promptCalls).toHaveLength(0);

      // Plain Enter submits.
      const enterEvent = new KeyboardEvent("keydown", {
        key: "Enter",
        shiftKey: false,
        bubbles: true,
        cancelable: true,
      });
      input.dispatchEvent(enterEvent);
      await flushMicrotasks(panel);

      expect(enterEvent.defaultPrevented).toBe(true);
      promptCalls = ws.sendMessagePromise.mock.calls.filter(
        ([msg]) =>
          (msg as Record<string, unknown>).type === "genie_dashboard/prompt",
      );
      expect(promptCalls).toHaveLength(1);
      expect(promptCalls[0][0]).toEqual({
        type: "genie_dashboard/prompt",
        entry_id: DEFAULT_ENTRY_ID,
        prompt: "Show security summary",
        agent_id: "agent.main",
      });
    });
  });

  describe("6. Undo & Redo", () => {
    it("clicks Undo and Redo to call WS commands and update cards/revision state", async () => {
      const initialCard: CardConfig = { type: "sensor", entity: "sensor.temp" };
      const redoneCard: CardConfig = {
        type: "entities",
        title: "All Lights",
      };

      const { panel, ws } = await mountPanel({
        state: {
          cards: [initialCard],
          revision_index: 1,
          revision_count: 2,
          can_undo: true,
          can_redo: false,
        },
        handlers: {
          "genie_dashboard/undo": (): UndoRedoResponse => ({
            state: makeState({
              cards: [],
              revision_index: 0,
              revision_count: 2,
              can_undo: true,
              can_redo: true,
            }),
          }),
          "genie_dashboard/redo": (): UndoRedoResponse => ({
            state: makeState({
              cards: [redoneCard],
              revision_index: 1,
              revision_count: 2,
              can_undo: true,
              can_redo: false,
            }),
          }),
        },
      });

      const undoBtn = getActionButton(panel, "undo");
      const redoBtn = getActionButton(panel, "redo");

      expect(undoBtn.disabled).toBe(false);
      expect(redoBtn.disabled).toBe(true);
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 2/2");

      undoBtn.click();
      await flushMicrotasks(panel);

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/undo",
        entry_id: DEFAULT_ENTRY_ID,
      });
      expect(panel.shadowRoot?.querySelector(".empty-state")).not.toBeNull();
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 1/2");
      expect(redoBtn.disabled).toBe(false);

      redoBtn.click();
      await flushMicrotasks(panel);

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/redo",
        entry_id: DEFAULT_ENTRY_ID,
      });
      const boundaries = panel.shadowRoot?.querySelectorAll<GenieCardBoundary>(
        "genie-card-boundary",
      );
      expect(boundaries).toHaveLength(1);
      expect(boundaries?.[0].config).toEqual(redoneCard);
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 2/2");
      expect(redoBtn.disabled).toBe(true);
    });

    it("blocks Undo and Redo while busy", async () => {
      const { panel, ws } = await mountPanel({
        state: {
          cards: [{ type: "entities", title: "Card" }],
          revision_index: 1,
          revision_count: 3,
          can_undo: true,
          can_redo: true,
          busy: true,
        },
      });

      const undoBtn = getActionButton(panel, "undo");
      const redoBtn = getActionButton(panel, "redo");

      expect(undoBtn.disabled).toBe(true);
      expect(redoBtn.disabled).toBe(true);

      undoBtn.click();
      redoBtn.click();
      await flushMicrotasks(panel);

      const undoRedoCalls = ws.sendMessagePromise.mock.calls.filter(([msg]) => {
        const type = (msg as Record<string, unknown>).type;
        return (
          type === "genie_dashboard/undo" || type === "genie_dashboard/redo"
        );
      });
      expect(undoRedoCalls).toHaveLength(0);
    });

    it("triggers undo when receiving a genie-card-undo event from a child <genie-card-boundary>", async () => {
      const { panel, ws } = await mountPanel({
        state: {
          cards: [{ type: "entities", title: "Broken Card" }],
          revision_index: 0,
          revision_count: 1,
          can_undo: true,
          can_redo: false,
        },
      });

      const boundary = panel.shadowRoot?.querySelector<GenieCardBoundary>(
        "genie-card-boundary",
      );
      expect(boundary).not.toBeNull();

      boundary?.dispatchEvent(
        new CustomEvent("genie-card-undo", {
          bubbles: true,
          composed: true,
        }),
      );
      await flushMicrotasks(panel);

      expect(ws.sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/undo",
        entry_id: DEFAULT_ENTRY_ID,
      });
    });
  });

  describe("7. Live WebSocket streaming events", () => {
    it("handles status events by updating busy status indicator and disabling controls", async () => {
      const { panel, ws } = await mountPanel({
        state: { can_undo: true, can_redo: true },
      });

      ws.emitEvent({
        type: "status",
        message: "Consulting conversation agent...",
        busy: true,
      });
      await panel.updateComplete;

      const pill = panel.shadowRoot?.querySelector(".status-pill");
      expect(pill).not.toBeNull();
      expect(pill?.textContent).toContain("Consulting conversation agent...");
      expect(getPromptInput(panel).disabled).toBe(true);
      expect(getActionButton(panel, "suggest").disabled).toBe(true);
      expect(getActionButton(panel, "undo").disabled).toBe(true);
      expect(getActionButton(panel, "redo").disabled).toBe(true);
      expect(getAgentSelect(panel).disabled).toBe(true);

      ws.emitEvent({
        type: "status",
        message: "",
        busy: false,
      });
      await panel.updateComplete;

      expect(panel.shadowRoot?.querySelector(".status-pill")).toBeNull();
      expect(getPromptInput(panel).disabled).toBe(false);
    });

    it("handles message events by displaying and updating the assistant banner", async () => {
      const { panel, ws } = await mountPanel();

      expect(panel.shadowRoot?.querySelector(".assistant-banner")).toBeNull();

      ws.emitEvent({
        type: "message",
        text: "Found 4 bedroom entities to include.",
      });
      await panel.updateComplete;

      const banner = panel.shadowRoot?.querySelector(".assistant-banner");
      expect(banner).not.toBeNull();
      expect(
        banner?.querySelector(".assistant-banner__text")?.textContent?.trim(),
      ).toBe("Found 4 bedroom entities to include.");
    });

    it("handles card_added by inserting the card and highlighting the new boundary", async () => {
      vi.useFakeTimers();

      const { panel, ws } = await mountPanel({
        state: {
          cards: [{ type: "sensor", entity: "sensor.one" }],
        },
      });

      const newCard: CardConfig = { type: "light", entity: "light.bedroom" };
      ws.emitEvent({
        type: "card_added",
        index: 1,
        card: newCard,
      });
      await panel.updateComplete;

      const boundaries = Array.from(
        panel.shadowRoot?.querySelectorAll<GenieCardBoundary>(
          "genie-card-boundary",
        ) ?? [],
      );
      expect(boundaries).toHaveLength(2);
      expect(boundaries[1].config).toEqual(newCard);
      expect(boundaries[0].hasAttribute("highlighted")).toBe(false);
      expect(boundaries[1].hasAttribute("highlighted")).toBe(true);

      await vi.advanceTimersByTimeAsync(CARD_HIGHLIGHT_MS);
      await panel.updateComplete;
      expect(boundaries[1].hasAttribute("highlighted")).toBe(false);
    });

    it("handles card_updated by updating the card in place and highlighting the updated boundary", async () => {
      const { panel, ws } = await mountPanel({
        state: {
          cards: [
            { type: "sensor", entity: "sensor.temp" },
            { type: "light", entity: "light.kitchen" },
          ],
        },
      });

      const updatedCard: CardConfig = {
        type: "gauge",
        entity: "sensor.temp",
        name: "Temperature",
      };
      ws.emitEvent({
        type: "card_updated",
        index: 0,
        card: updatedCard,
      });
      await panel.updateComplete;

      const boundaries = Array.from(
        panel.shadowRoot?.querySelectorAll<GenieCardBoundary>(
          "genie-card-boundary",
        ) ?? [],
      );
      expect(boundaries).toHaveLength(2);
      expect(boundaries[0].config).toEqual(updatedCard);
      expect(boundaries[0].hasAttribute("highlighted")).toBe(true);
      expect(boundaries[1].hasAttribute("highlighted")).toBe(false);
    });

    it("handles cards_replaced by replacing cards, layout (grid vs masonry), and revision metadata", async () => {
      const { panel, ws } = await mountPanel();

      ws.emitEvent({
        type: "cards_replaced",
        cards: [
          { type: "entities", title: "Card A" },
          { type: "entities", title: "Card B" },
        ],
        layout: { type: "grid", columns: 3 },
        revision_index: 1,
        revision_count: 3,
        can_undo: true,
        can_redo: true,
      });
      await panel.updateComplete;

      const gridCanvas = panel.shadowRoot?.querySelector<HTMLElement>("main");
      expect(gridCanvas?.classList.contains("canvas--grid")).toBe(true);
      expect(gridCanvas?.getAttribute("style")).toContain("--genie-columns: 3");
      expect(
        panel.shadowRoot?.querySelectorAll("genie-card-boundary"),
      ).toHaveLength(2);
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 2/3");
      expect(getActionButton(panel, "undo").disabled).toBe(false);
      expect(getActionButton(panel, "redo").disabled).toBe(false);

      // Switch to masonry layout.
      ws.emitEvent({
        type: "cards_replaced",
        cards: [{ type: "markdown", content: "Hello" }],
        layout: { type: "masonry" },
        revision_index: 2,
        revision_count: 3,
        can_undo: true,
        can_redo: false,
      });
      await panel.updateComplete;

      const masonryCanvas =
        panel.shadowRoot?.querySelector<HTMLElement>("main");
      expect(masonryCanvas?.classList.contains("canvas--masonry")).toBe(true);
      expect(masonryCanvas?.classList.contains("canvas--grid")).toBe(false);
      expect(
        panel.shadowRoot?.querySelectorAll("genie-card-boundary"),
      ).toHaveLength(1);
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 3/3");
      expect(getActionButton(panel, "redo").disabled).toBe(true);
    });

    it("handles done by clearing busy state, applying final DashboardState, and showing assistant_message", async () => {
      const { panel, ws } = await mountPanel();

      ws.emitEvent({
        type: "status",
        message: "Applying changes...",
        busy: true,
      });
      await panel.updateComplete;
      expect(panel.shadowRoot?.querySelector(".status-pill")).not.toBeNull();

      ws.emitEvent({
        type: "done",
        assistant_message: "All done! Added your energy overview.",
        state: makeState({
          cards: [{ type: "energy-distribution" }],
          revision_index: 0,
          revision_count: 1,
          can_undo: true,
          can_redo: false,
          busy: false,
          last_assistant_message: "All done! Added your energy overview.",
        }),
      });
      await panel.updateComplete;

      expect(panel.shadowRoot?.querySelector(".status-pill")).toBeNull();
      expect(
        panel.shadowRoot?.querySelectorAll("genie-card-boundary"),
      ).toHaveLength(1);
      expect(
        panel.shadowRoot
          ?.querySelector(".assistant-banner__text")
          ?.textContent?.trim(),
      ).toBe("All done! Added your energy overview.");
      expect(
        panel.shadowRoot?.querySelector(".revision-badge")?.textContent?.trim(),
      ).toBe("Rev 1/1");
    });

    it("handles error by clearing busy state and displaying a dismissible .error-banner", async () => {
      const { panel, ws } = await mountPanel();

      ws.emitEvent({
        type: "status",
        message: "Thinking...",
        busy: true,
      });
      await panel.updateComplete;
      expect(panel.shadowRoot?.querySelector(".status-pill")).not.toBeNull();

      ws.emitEvent({
        type: "error",
        code: "agent_error",
        message: "Conversation agent timed out.",
      });
      await panel.updateComplete;

      expect(panel.shadowRoot?.querySelector(".status-pill")).toBeNull();
      const errorBanner = panel.shadowRoot?.querySelector(".error-banner");
      expect(errorBanner).not.toBeNull();
      expect(
        errorBanner?.querySelector(".error-banner__text")?.textContent?.trim(),
      ).toBe("Conversation agent timed out.");

      getActionButton(panel, "dismiss-error").click();
      await panel.updateComplete;

      expect(panel.shadowRoot?.querySelector(".error-banner")).toBeNull();
    });
  });

  describe("8. Assistant banner collapse & dismiss", () => {
    it("toggles .assistant-banner__text--collapsed and re-shows banner on new message or done events after dismiss", async () => {
      const { panel, ws } = await mountPanel({
        state: {
          last_assistant_message: "Initial assistant summary.",
        },
      });

      const bannerText = () =>
        panel.shadowRoot?.querySelector(".assistant-banner__text");
      expect(bannerText()?.textContent?.trim()).toBe(
        "Initial assistant summary.",
      );
      expect(
        bannerText()?.classList.contains("assistant-banner__text--collapsed"),
      ).toBe(false);

      // Collapse
      const toggleBtn = getActionButton(panel, "toggle-banner");
      toggleBtn.click();
      await panel.updateComplete;
      expect(
        bannerText()?.classList.contains("assistant-banner__text--collapsed"),
      ).toBe(true);
      expect(toggleBtn.textContent?.trim()).toBe("Expand");

      // Expand
      toggleBtn.click();
      await panel.updateComplete;
      expect(
        bannerText()?.classList.contains("assistant-banner__text--collapsed"),
      ).toBe(false);
      expect(toggleBtn.textContent?.trim()).toBe("Collapse");

      // Dismiss hides the banner
      getActionButton(panel, "dismiss-banner").click();
      await panel.updateComplete;
      expect(panel.shadowRoot?.querySelector(".assistant-banner")).toBeNull();

      // New message event re-shows the banner
      ws.emitEvent({
        type: "message",
        text: "Streaming follow-up message.",
      });
      await panel.updateComplete;
      expect(
        panel.shadowRoot?.querySelector(".assistant-banner"),
      ).not.toBeNull();
      expect(bannerText()?.textContent?.trim()).toBe(
        "Streaming follow-up message.",
      );

      // Dismiss again, then done event re-shows the banner
      getActionButton(panel, "dismiss-banner").click();
      await panel.updateComplete;
      expect(panel.shadowRoot?.querySelector(".assistant-banner")).toBeNull();

      ws.emitEvent({
        type: "done",
        assistant_message: "Final done message.",
        state: makeState({
          last_assistant_message: "Final done message.",
        }),
      });
      await panel.updateComplete;
      expect(
        panel.shadowRoot?.querySelector(".assistant-banner"),
      ).not.toBeNull();
      expect(bannerText()?.textContent?.trim()).toBe("Final done message.");
    });
  });

  describe("9. Cleanup", () => {
    it("calls the WebSocket unsubscribe function when disconnected from the DOM", async () => {
      const { panel, ws } = await mountPanel();

      expect(ws.unsubscribe).not.toHaveBeenCalled();

      panel.remove();

      expect(ws.unsubscribe).toHaveBeenCalledTimes(1);
    });
  });

  describe("10. Full-width section headers", () => {
    it("marks separator and heading cards as full-width while leaving regular cards in grid columns", async () => {
      const { panel } = await mountPanel({
        state: {
          cards: [
            { type: "custom:bubble-card", card_type: "separator", name: "Audio" },
            { type: "custom:bubble-card", card_type: "button", entity: "light.desk" },
            { type: "heading", heading: "Video" },
            { type: "custom:mushroom-title-card", title: "Media" },
            { type: "custom:mushroom-media-player-card", entity: "media_player.tv" },
          ],
        },
      });

      const boundaries = Array.from(
        panel.shadowRoot?.querySelectorAll("genie-card-boundary") ?? [],
      );
      expect(boundaries).toHaveLength(5);
      expect(boundaries.map((b) => b.hasAttribute("full-width"))).toEqual([
        true,
        false,
        true,
        true,
        false,
      ]);
    });
  });
});
