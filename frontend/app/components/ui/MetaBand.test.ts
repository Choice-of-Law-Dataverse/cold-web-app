import { afterEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { ref } from "vue";
import MetaBand from "./MetaBand.vue";

vi.mock("vue-router", () => ({
  useRoute: () => ({
    path: "/court-decision/CD-CHE-1319",
    fullPath: "/court-decision/CD-CHE-1319",
  }),
  useRouter: () => ({ push: vi.fn() }),
}));

vi.mock("@/composables/useJurisdictions", () => ({
  useJurisdictions: () => ({ data: ref([]) }),
  useJurisdictionLookup: () => ({
    findJurisdictionByCode: () => undefined,
    findJurisdictionByName: () => undefined,
  }),
}));

const RECORD_URL =
  "https://nocodb.cold.global/nc/p1q5x3pj29vkrdr/mdmls7kc3a3w1vu?rowId=1312";

async function nocoDbLink(user: Record<string, unknown> | undefined) {
  vi.stubGlobal("useUser", () => ref(user));
  const wrapper = mount(MetaBand, {
    props: {
      cardType: "Court Decisions",
      resultData: { sourceTable: "Court Decisions", id: 1312 },
    },
    global: {
      stubs: {
        UButton: { props: ["to"], template: "<a :href='to'><slot /></a>" },
        EntityFeedback: true,
        RecordKind: true,
      },
    },
  });
  await flushPromises();
  return wrapper.find(`a[href="${RECORD_URL}"]`);
}

describe("MetaBand", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it.each(["editor", "Admin"])(
    "links the record in NocoDB for the role %s",
    async (role) => {
      const link = await nocoDbLink({ "https://cold.global/roles": [role] });

      expect(link.text()).toBe("NocoDB");
    },
  );

  it.each([
    ["a signed-out reader", undefined],
    ["a user without roles", { email: "reader@example.com" }],
    ["a user with another role", { "https://cold.global/roles": ["reader"] }],
  ])("shows no NocoDB link to %s", async (_, user) => {
    expect((await nocoDbLink(user)).exists()).toBe(false);
  });
});
