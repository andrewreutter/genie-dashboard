import type {
  CustomCardMeta,
  FrontendCardCatalogEntry,
  HomeAssistant,
} from "./types";

const MAX_CATALOG_CARDS = 100;
const MAX_FORM_KEYS = 15;
const MAX_STUB_JSON_CHARS = 280;
const STUB_TIMEOUT_MS = 250;
const EPHEMERAL_KEYS = new Set(["instance_id"]);

interface CustomCardConstructor {
  getStubConfig?: (
    hass?: HomeAssistant,
    entities?: string[],
    entitiesFallback?: string[],
  ) => unknown;
  getConfigForm?: () => { schema?: Array<{ name?: unknown; type?: unknown }> } | null;
}

function normalizeCardType(rawType: string): { tag: string; cardType: string } | null {
  const trimmed = rawType.trim();
  if (!trimmed) {
    return null;
  }
  const tag = trimmed.toLowerCase().startsWith("custom:")
    ? trimmed.slice(7).trim()
    : trimmed;
  if (!tag) {
    return null;
  }
  return { tag, cardType: `custom:${tag}` };
}

function isPlainRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function compactStubConfig(
  rawStub: unknown,
  cardType: string,
): Record<string, unknown> | undefined {
  if (!isPlainRecord(rawStub)) {
    return undefined;
  }

  const cleaned: Record<string, unknown> = { type: cardType };
  for (const [key, val] of Object.entries(rawStub)) {
    if (key === "type" || EPHEMERAL_KEYS.has(key)) {
      continue;
    }
    cleaned[key] = val;
  }

  // Skip empty stubs that only contain `type` — they add no schema information.
  if (Object.keys(cleaned).length <= 1) {
    return undefined;
  }

  try {
    const serialized = JSON.stringify(cleaned);
    if (serialized.length <= MAX_STUB_JSON_CHARS) {
      return JSON.parse(serialized) as Record<string, unknown>;
    }
  } catch {
    return undefined;
  }

  // Summarize large stubs to top-level keys + shallow values so prompts stay concise.
  const shallow: Record<string, unknown> = { type: cardType };
  for (const [key, val] of Object.entries(cleaned)) {
    if (key === "type") {
      continue;
    }
    if (
      val === null ||
      typeof val === "boolean" ||
      typeof val === "number" ||
      (typeof val === "string" && val.length <= 80)
    ) {
      shallow[key] = val;
    } else if (Array.isArray(val)) {
      shallow[key] = val.length > 0 && typeof val[0] === "string" ? [val[0]] : ["..."];
    } else if (isPlainRecord(val)) {
      shallow[key] = "{...}";
    }
    try {
      if (JSON.stringify(shallow).length > MAX_STUB_JSON_CHARS) {
        delete shallow[key];
        break;
      }
    } catch {
      delete shallow[key];
    }
  }

  return Object.keys(shallow).length > 1 ? shallow : undefined;
}

function extractFormKeys(ctor: CustomCardConstructor): string[] | undefined {
  if (typeof ctor.getConfigForm !== "function") {
    return undefined;
  }
  try {
    const form = ctor.getConfigForm();
    if (!form || !Array.isArray(form.schema)) {
      return undefined;
    }
    const keys: string[] = [];
    for (const item of form.schema) {
      if (item && typeof item.name === "string" && item.name.trim()) {
        const name = item.name.trim();
        if (!EPHEMERAL_KEYS.has(name) && !keys.includes(name)) {
          keys.push(name);
          if (keys.length >= MAX_FORM_KEYS) {
            break;
          }
        }
      }
    }
    return keys.length > 0 ? keys : undefined;
  } catch {
    return undefined;
  }
}

async function resolveStubConfig(
  ctor: CustomCardConstructor,
  cardType: string,
  hass?: HomeAssistant,
  entityIds: string[] = [],
): Promise<Record<string, unknown> | undefined> {
  if (typeof ctor.getStubConfig !== "function") {
    return undefined;
  }
  try {
    const maybeResult = ctor.getStubConfig(hass, entityIds, entityIds);
    const resolved = await Promise.race([
      Promise.resolve(maybeResult),
      new Promise<undefined>((resolve) =>
        setTimeout(() => resolve(undefined), STUB_TIMEOUT_MS),
      ),
    ]);
    return compactStubConfig(resolved, cardType);
  } catch {
    return undefined;
  }
}

export async function collectFrontendCardCatalog(
  hass?: HomeAssistant,
): Promise<FrontendCardCatalogEntry[]> {
  if (typeof window === "undefined" || !Array.isArray(window.customCards)) {
    return [];
  }

  const entityIds = hass?.states ? Object.keys(hass.states) : [];
  const seen = new Set<string>();
  const metas: Array<{ meta: CustomCardMeta; tag: string; cardType: string }> = [];

  for (const meta of window.customCards) {
    if (!meta || typeof meta !== "object" || typeof meta.type !== "string") {
      continue;
    }
    const normalized = normalizeCardType(meta.type);
    if (!normalized) {
      continue;
    }
    const dedupKey = normalized.cardType.toLowerCase();
    if (seen.has(dedupKey)) {
      continue;
    }
    seen.add(dedupKey);
    metas.push({ meta, ...normalized });
    if (metas.length >= MAX_CATALOG_CARDS) {
      break;
    }
  }

  const entries = await Promise.all(
    metas.map(async ({ meta, tag, cardType }): Promise<FrontendCardCatalogEntry> => {
      const entry: FrontendCardCatalogEntry = { card_type: cardType };
      if (typeof meta.name === "string" && meta.name.trim()) {
        entry.name = meta.name.trim();
      }
      if (typeof meta.description === "string" && meta.description.trim()) {
        entry.description = meta.description.trim();
      }

      const ctor =
        typeof customElements !== "undefined"
          ? (customElements.get(tag) as CustomCardConstructor | undefined)
          : undefined;
      if (ctor) {
        const [stubConfig, formKeys] = await Promise.all([
          resolveStubConfig(ctor, cardType, hass, entityIds),
          Promise.resolve(extractFormKeys(ctor)),
        ]);
        if (stubConfig) {
          entry.stub_config = stubConfig;
        }
        if (formKeys) {
          entry.form_keys = formKeys;
        }
      }

      return entry;
    }),
  );

  return entries;
}
