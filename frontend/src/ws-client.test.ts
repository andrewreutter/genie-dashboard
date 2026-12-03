import { describe, expect, it, vi } from "vitest";
import type {
  AgentInfo,
  DashboardState,
  GenieWsError,
  GenieWsEvent,
  HassConnection,
  ListAgentsResponse,
  PromptResponse,
  SuggestResponse,
  UndoRedoResponse,
} from "./types";
import { GenieDashboardWsClient } from "./ws-client";

function makeDashboardState(
  overrides: Partial<DashboardState> = {},
): DashboardState {
  return {
    entry_id: "entry_123",
    title: "Living Room Genie",
    icon: "mdi:magic-staff",
    url_path: "living-room-genie",
    cards: [{ type: "entities", entities: ["light.living_room"] }],
    layout: { type: "grid", columns: 2, max_columns: 4 },
    revision_index: 0,
    revision_count: 1,
    can_undo: true,
    can_redo: false,
    busy: false,
    last_assistant_message: "Added living room lights.",
    default_agent_id: "conversation.home_assistant",
    ...overrides,
  };
}

function createMockConnection() {
  const sendMessagePromise = vi.fn(
    (_message: Record<string, unknown>): Promise<unknown> =>
      Promise.resolve(undefined),
  );
  const subscribeMessage = vi.fn(
    (
      _callback: (event: unknown) => void,
      _subscribeMessage: Record<string, unknown>,
    ): Promise<() => Promise<void> | void> => Promise.resolve(() => undefined),
  );
  const connection: HassConnection = {
    sendMessagePromise: sendMessagePromise as HassConnection["sendMessagePromise"],
    subscribeMessage: subscribeMessage as HassConnection["subscribeMessage"],
  };
  return { connection, sendMessagePromise, subscribeMessage };
}

describe("GenieDashboardWsClient", () => {
  describe("get", () => {
    it("sends genie_dashboard/get with entry_id and returns DashboardState", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const expected = makeDashboardState();
      sendMessagePromise.mockResolvedValueOnce(expected);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.get("entry_123");

      expect(sendMessagePromise).toHaveBeenCalledTimes(1);
      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/get",
        entry_id: "entry_123",
      });
      expect(result).toEqual(expected);
    });
  });

  describe("subscribe", () => {
    it("subscribes via connection.subscribeMessage, forwards all GenieWsEvent types, and returns a working unsubscribe function", async () => {
      const { connection, subscribeMessage } = createMockConnection();
      let capturedCallback: ((event: GenieWsEvent) => void) | undefined;
      let active = true;
      const unsubscribeSpy = vi.fn(async () => {
        active = false;
      });

      subscribeMessage.mockImplementationOnce(async (callback) => {
        capturedCallback = callback as (event: GenieWsEvent) => void;
        return unsubscribeSpy;
      });

      const received: GenieWsEvent[] = [];
      const client = new GenieDashboardWsClient(connection);
      const unsubscribe = await client.subscribe("entry_123", (event) => {
        if (active) {
          received.push(event);
        }
      });

      expect(subscribeMessage).toHaveBeenCalledTimes(1);
      expect(subscribeMessage).toHaveBeenCalledWith(expect.any(Function), {
        type: "genie_dashboard/subscribe",
        entry_id: "entry_123",
      });
      expect(capturedCallback).toBeDefined();

      const state = makeDashboardState({ revision_index: 1, revision_count: 2 });
      const events: GenieWsEvent[] = [
        { type: "status", message: "Thinking...", busy: true },
        { type: "message", text: "Updating your dashboard..." },
        {
          type: "card_added",
          index: 0,
          card: { type: "tile", entity: "light.kitchen" },
        },
        {
          type: "card_updated",
          index: 0,
          card: { type: "tile", entity: "light.kitchen", name: "Kitchen" },
        },
        {
          type: "cards_replaced",
          cards: state.cards,
          layout: state.layout,
          revision_index: state.revision_index,
          revision_count: state.revision_count,
          can_undo: state.can_undo,
          can_redo: state.can_redo,
        },
        {
          type: "done",
          state,
          assistant_message: "All set!",
        },
        {
          type: "error",
          code: "agent_error",
          message: "Agent timed out",
        },
      ];

      for (const evt of events) {
        capturedCallback!(evt);
      }

      expect(received).toEqual(events);

      await unsubscribe();
      expect(unsubscribeSpy).toHaveBeenCalledTimes(1);
    });
  });

  describe("prompt", () => {
    it("omits agent_id when agentId is undefined", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const expected: PromptResponse = {
        assistant_message: "Added thermostat card.",
        mutated: true,
        state: makeDashboardState(),
      };
      sendMessagePromise.mockResolvedValueOnce(expected);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.prompt("entry_123", "Add a thermostat card");

      expect(sendMessagePromise).toHaveBeenCalledTimes(1);
      const [payload] = sendMessagePromise.mock.calls[0];
      expect(payload).toEqual({
        type: "genie_dashboard/prompt",
        entry_id: "entry_123",
        prompt: "Add a thermostat card",
      });
      expect("agent_id" in payload).toBe(false);
      expect(result).toEqual(expected);
    });

    it("omits agent_id when agentId is null or empty string", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const response: PromptResponse = {
        assistant_message: "The lights are on.",
        mutated: false,
        state: makeDashboardState(),
      };
      sendMessagePromise.mockResolvedValue(response);

      const client = new GenieDashboardWsClient(connection);
      await client.prompt("entry_123", "Are the lights on?", null);
      await client.prompt("entry_123", "Are the lights on?", "");

      expect(sendMessagePromise).toHaveBeenCalledTimes(2);
      for (const [payload] of sendMessagePromise.mock.calls) {
        expect(payload).toEqual({
          type: "genie_dashboard/prompt",
          entry_id: "entry_123",
          prompt: "Are the lights on?",
        });
        expect("agent_id" in payload).toBe(false);
      }
    });

    it("includes agent_id when provided and returns PromptResponse", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const expected: PromptResponse = {
        assistant_message: "Done.",
        mutated: true,
        state: makeDashboardState({ revision_index: 2, revision_count: 3 }),
      };
      sendMessagePromise.mockResolvedValueOnce(expected);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.prompt(
        "entry_123",
        "Add energy graph",
        "conversation.openai",
      );

      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/prompt",
        entry_id: "entry_123",
        prompt: "Add energy graph",
        agent_id: "conversation.openai",
      });
      expect(result).toEqual(expected);
    });
  });

  describe("suggest", () => {
    it("omits agent_id when undefined, null, or empty string", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const expected: SuggestResponse = {
        suggestion: "Add a weather forecast card for your home",
      };
      sendMessagePromise.mockResolvedValue(expected);

      const client = new GenieDashboardWsClient(connection);
      const r1 = await client.suggest("entry_123");
      const r2 = await client.suggest("entry_123", null);
      const r3 = await client.suggest("entry_123", "");

      expect(sendMessagePromise).toHaveBeenCalledTimes(3);
      for (const [payload] of sendMessagePromise.mock.calls) {
        expect(payload).toEqual({
          type: "genie_dashboard/suggest",
          entry_id: "entry_123",
        });
        expect("agent_id" in payload).toBe(false);
      }
      expect(r1).toEqual(expected);
      expect(r2).toEqual(expected);
      expect(r3).toEqual(expected);
    });

    it("includes agent_id when provided and returns SuggestResponse", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const expected: SuggestResponse = {
        suggestion: "Group all bedroom lights into a Mushroom card",
      };
      sendMessagePromise.mockResolvedValueOnce(expected);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.suggest("entry_123", "conversation.claude");

      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/suggest",
        entry_id: "entry_123",
        agent_id: "conversation.claude",
      });
      expect(result).toEqual(expected);
    });
  });

  describe("undo", () => {
    it("sends genie_dashboard/undo and unwraps { state } response", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const state = makeDashboardState({
        revision_index: -1,
        can_undo: false,
        can_redo: true,
        cards: [],
      });
      const response: UndoRedoResponse = { state };
      sendMessagePromise.mockResolvedValueOnce(response);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.undo("entry_123");

      expect(sendMessagePromise).toHaveBeenCalledTimes(1);
      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/undo",
        entry_id: "entry_123",
      });
      expect(result).toEqual(state);
    });

    it("handles direct DashboardState response defensively", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const state = makeDashboardState({
        revision_index: 0,
        can_undo: true,
        can_redo: true,
      });
      sendMessagePromise.mockResolvedValueOnce(state);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.undo("entry_123");

      expect(result).toEqual(state);
    });
  });

  describe("redo", () => {
    it("sends genie_dashboard/redo and unwraps { state } response", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const state = makeDashboardState({
        revision_index: 1,
        revision_count: 2,
        can_undo: true,
        can_redo: false,
      });
      const response: UndoRedoResponse = { state };
      sendMessagePromise.mockResolvedValueOnce(response);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.redo("entry_123");

      expect(sendMessagePromise).toHaveBeenCalledTimes(1);
      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/redo",
        entry_id: "entry_123",
      });
      expect(result).toEqual(state);
    });

    it("handles direct DashboardState response defensively", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const state = makeDashboardState({
        revision_index: 1,
        revision_count: 2,
      });
      sendMessagePromise.mockResolvedValueOnce(state);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.redo("entry_123");

      expect(result).toEqual(state);
    });
  });

  describe("listAgents", () => {
    it("sends genie_dashboard/list_agents and returns AgentInfo[]", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const agents: AgentInfo[] = [
        {
          agent_id: "conversation.home_assistant",
          name: "Home Assistant",
          is_default: true,
        },
        {
          agent_id: "conversation.openai",
          name: "OpenAI",
          is_default: false,
        },
      ];
      const response: ListAgentsResponse = { agents };
      sendMessagePromise.mockResolvedValueOnce(response);

      const client = new GenieDashboardWsClient(connection);
      const result = await client.listAgents();

      expect(sendMessagePromise).toHaveBeenCalledTimes(1);
      expect(sendMessagePromise).toHaveBeenCalledWith({
        type: "genie_dashboard/list_agents",
      });
      expect(result).toEqual(agents);
    });

    it("returns an empty array when agents is empty or missing", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      sendMessagePromise.mockResolvedValueOnce({ agents: [] });
      sendMessagePromise.mockResolvedValueOnce({} as ListAgentsResponse);

      const client = new GenieDashboardWsClient(connection);
      expect(await client.listAgents()).toEqual([]);
      expect(await client.listAgents()).toEqual([]);
    });
  });

  describe("error propagation", () => {
    it("propagates busy error from prompt", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const err: GenieWsError = {
        code: "busy",
        message: "Dashboard is currently processing another prompt",
      };
      sendMessagePromise.mockRejectedValueOnce(err);

      const client = new GenieDashboardWsClient(connection);
      await expect(client.prompt("entry_123", "Add card")).rejects.toEqual(err);
    });

    it("propagates nothing_to_undo and nothing_to_redo errors", async () => {
      const { connection, sendMessagePromise } = createMockConnection();
      const undoErr: GenieWsError = {
        code: "nothing_to_undo",
        message: "No revisions to undo",
      };
      const redoErr: GenieWsError = {
        code: "nothing_to_redo",
        message: "No revisions to redo",
      };
      sendMessagePromise.mockRejectedValueOnce(undoErr);
      sendMessagePromise.mockRejectedValueOnce(redoErr);

      const client = new GenieDashboardWsClient(connection);
      await expect(client.undo("entry_123")).rejects.toEqual(undoErr);
      await expect(client.redo("entry_123")).rejects.toEqual(redoErr);
    });

    it("propagates not_found errors from get, suggest, and subscribe", async () => {
      const { connection, sendMessagePromise, subscribeMessage } =
        createMockConnection();
      const notFoundErr: GenieWsError = {
        code: "not_found",
        message: "Unknown Genie Dashboard entry_id",
      };
      sendMessagePromise.mockRejectedValueOnce(notFoundErr);
      sendMessagePromise.mockRejectedValueOnce(notFoundErr);
      subscribeMessage.mockRejectedValueOnce(notFoundErr);

      const client = new GenieDashboardWsClient(connection);
      await expect(client.get("missing")).rejects.toEqual(notFoundErr);
      await expect(client.suggest("missing")).rejects.toEqual(notFoundErr);
      await expect(
        client.subscribe("missing", vi.fn()),
      ).rejects.toEqual(notFoundErr);
    });
  });
});
