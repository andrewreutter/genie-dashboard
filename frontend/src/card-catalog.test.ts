import { afterEach, describe, expect, it, vi } from "vitest";
import { collectFrontendCardCatalog } from "./card-catalog";
import type { HomeAssistant } from "./types";

function makeHass(): HomeAssistant {
  return {
    connection: {
      sendMessagePromise: vi.fn(),
      subscribeMessage: vi.fn(),
    },
    states: {
      "climate.living_room": {
        entity_id: "climate.living_room",
        state: "heat",
        attributes: {},
      },
    },
  };
}

describe("collectFrontendCardCatalog", () => {
  afterEach(() => {
    delete window.customCards;
  });

  it("returns [] when window.customCards is not present", async () => {
    expect(await collectFrontendCardCatalog(makeHass())).toEqual([]);
  });

  it("extracts sync/async getStubConfig, getConfigForm keys, strips ephemeral keys, and tolerates errors", async () => {
    const syncTag = "genie-catalog-sync-card";
    const asyncTag = "genie-catalog-async-card";
    const throwingTag = "genie-catalog-throw-card";

    if (!customElements.get(syncTag)) {
      class SyncCard extends HTMLElement {
        static getStubConfig() {
          return {
            area: "kitchen",
            hide_sections: [],
            instance_id: "random-123",
          };
        }
        static getConfigForm() {
          return {
            schema: [
              { name: "area" },
              { name: "hide_sections" },
              { name: "instance_id" },
            ],
          };
        }
      }
      customElements.define(syncTag, SyncCard);
    }

    if (!customElements.get(asyncTag)) {
      class AsyncCard extends HTMLElement {
        static async getStubConfig() {
          return {
            entities: [{ entity: "climate.living_room" }],
          };
        }
      }
      customElements.define(asyncTag, AsyncCard);
    }

    if (!customElements.get(throwingTag)) {
      class ThrowingCard extends HTMLElement {
        static getStubConfig() {
          throw new Error("boom");
        }
        static getConfigForm() {
          throw new Error("boom");
        }
      }
      customElements.define(throwingTag, ThrowingCard);
    }

    window.customCards = [
      { type: syncTag, name: "Sync Card", description: "A sync card" },
      { type: `custom:${asyncTag}`, name: "Async Card" },
      { type: throwingTag, name: "Throwing Card" },
      { type: syncTag, name: "Duplicate Sync Card" },
    ];

    const catalog = await collectFrontendCardCatalog(makeHass());
    expect(catalog).toEqual([
      {
        card_type: `custom:${syncTag}`,
        name: "Sync Card",
        description: "A sync card",
        stub_config: {
          type: `custom:${syncTag}`,
          area: "kitchen",
          hide_sections: [],
        },
        form_keys: ["area", "hide_sections"],
      },
      {
        card_type: `custom:${asyncTag}`,
        name: "Async Card",
        stub_config: {
          type: `custom:${asyncTag}`,
          entities: [{ entity: "climate.living_room" }],
        },
      },
      {
        card_type: `custom:${throwingTag}`,
        name: "Throwing Card",
      },
    ]);
  });
});
