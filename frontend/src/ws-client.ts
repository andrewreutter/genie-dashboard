import type {
  AgentInfo,
  DashboardState,
  FrontendCardCatalogEntry,
  GenieWsEvent,
  HassConnection,
  ListAgentsResponse,
  PromptResponse,
  SuggestResponse,
  UndoRedoResponse,
} from "./types";

export type UnsubscribeFn = () => Promise<void> | void;

export class GenieDashboardWsClient {
  private readonly _connection: HassConnection;

  constructor(connection: HassConnection) {
    this._connection = connection;
  }

  async get(entryId: string): Promise<DashboardState> {
    return this._connection.sendMessagePromise<DashboardState>({
      type: "genie_dashboard/get",
      entry_id: entryId,
    });
  }

  async subscribe(
    entryId: string,
    onEvent: (event: GenieWsEvent) => void,
  ): Promise<UnsubscribeFn> {
    return this._connection.subscribeMessage<GenieWsEvent>(onEvent, {
      type: "genie_dashboard/subscribe",
      entry_id: entryId,
    });
  }

  async prompt(
    entryId: string,
    prompt: string,
    agentId?: string | null,
  ): Promise<PromptResponse> {
    const payload: Record<string, unknown> = {
      type: "genie_dashboard/prompt",
      entry_id: entryId,
      prompt,
    };
    if (agentId) {
      payload.agent_id = agentId;
    }
    return this._connection.sendMessagePromise<PromptResponse>(payload);
  }

  async suggest(
    entryId: string,
    agentId?: string | null,
  ): Promise<SuggestResponse> {
    const payload: Record<string, unknown> = {
      type: "genie_dashboard/suggest",
      entry_id: entryId,
    };
    if (agentId) {
      payload.agent_id = agentId;
    }
    return this._connection.sendMessagePromise<SuggestResponse>(payload);
  }

  async undo(entryId: string): Promise<DashboardState> {
    const result = await this._connection.sendMessagePromise<
      UndoRedoResponse | DashboardState
    >({
      type: "genie_dashboard/undo",
      entry_id: entryId,
    });
    return "state" in result ? result.state : result;
  }

  async redo(entryId: string): Promise<DashboardState> {
    const result = await this._connection.sendMessagePromise<
      UndoRedoResponse | DashboardState
    >({
      type: "genie_dashboard/redo",
      entry_id: entryId,
    });
    return "state" in result ? result.state : result;
  }

  async listAgents(): Promise<AgentInfo[]> {
    const result =
      await this._connection.sendMessagePromise<ListAgentsResponse>({
        type: "genie_dashboard/list_agents",
      });
    return result.agents ?? [];
  }

  async syncCardCatalog(cards: FrontendCardCatalogEntry[]): Promise<void> {
    await this._connection.sendMessagePromise({
      type: "genie_dashboard/sync_card_catalog",
      cards,
    });
  }
}
