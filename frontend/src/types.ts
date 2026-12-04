export interface CardConfig {
  type: string;
  [key: string]: unknown;
}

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
  revision_index: number;
  revision_count: number;
  can_undo: boolean;
  can_redo: boolean;
  busy: boolean;
  last_assistant_message: string | null;
  default_agent_id: string | null;
}

export interface AgentInfo {
  agent_id: string;
  name: string;
  is_default: boolean;
}

export interface PromptResponse {
  assistant_message: string;
  mutated: boolean;
  state: DashboardState;
}

export interface SuggestResponse {
  suggestion: string;
}

export interface UndoRedoResponse {
  state: DashboardState;
}

export interface ListAgentsResponse {
  agents: AgentInfo[];
}

export interface FrontendCardCatalogEntry {
  card_type: string;
  name?: string;
  description?: string;
  stub_config?: Record<string, unknown>;
  form_keys?: string[];
}

export interface CustomCardMeta {
  type?: string;
  name?: string;
  description?: string;
  preview?: boolean;
}

export type GenieWsErrorCode =
  | "not_found"
  | "busy"
  | "invalid_prompt"
  | "validation_failed"
  | "agent_error"
  | "nothing_to_undo"
  | "nothing_to_redo"
  | (string & {});

export interface GenieWsError {
  code: GenieWsErrorCode;
  message: string;
}

export type GenieWsEvent =
  | {
      type: "status";
      message: string;
      busy: boolean;
    }
  | {
      type: "message";
      text: string;
    }
  | {
      type: "card_added";
      index: number;
      card: CardConfig;
    }
  | {
      type: "card_updated";
      index: number;
      card: CardConfig;
    }
  | {
      type: "cards_replaced";
      cards: CardConfig[];
      layout: LayoutMetadata;
      revision_index: number;
      revision_count: number;
      can_undo: boolean;
      can_redo: boolean;
    }
  | {
      type: "done";
      state: DashboardState;
      assistant_message: string;
    }
  | {
      type: "error";
      code: GenieWsErrorCode;
      message: string;
    };

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
  last_changed?: string;
  last_updated?: string;
}

export interface HassConnection {
  sendMessagePromise<T = unknown>(message: Record<string, unknown>): Promise<T>;
  subscribeMessage<T = unknown>(
    callback: (event: T) => void,
    subscribeMessage: Record<string, unknown>,
  ): Promise<() => Promise<void> | void>;
}

export interface HomeAssistant {
  connection: HassConnection;
  states: Record<string, HassEntity>;
  language?: string;
  themes?: Record<string, unknown>;
  callWS?<T = unknown>(message: Record<string, unknown>): Promise<T>;
  callService?(
    domain: string,
    service: string,
    serviceData?: Record<string, unknown>,
  ): Promise<unknown>;
}

export interface PanelRoute {
  prefix: string;
  path: string;
}

export interface GeniePanelConfig {
  entry_id?: string;
  title?: string;
  _panel_custom?: {
    name: string;
    module_url: string;
    embed_iframe: boolean;
  };
}

export interface PanelInfo<T = GeniePanelConfig> {
  component_name: string;
  config: T;
  icon: string | null;
  title: string | null;
  url_path: string;
}

export interface LovelaceCardElement extends HTMLElement {
  hass?: HomeAssistant;
  setConfig?(config: CardConfig): void;
  getCardSize?(): number | Promise<number>;
}

export interface CardHelpers {
  createCardElement(
    config: CardConfig,
  ): LovelaceCardElement | Promise<LovelaceCardElement>;
}

declare global {
  interface Window {
    loadCardHelpers?: () => Promise<CardHelpers>;
    customCards?: CustomCardMeta[];
  }
}
