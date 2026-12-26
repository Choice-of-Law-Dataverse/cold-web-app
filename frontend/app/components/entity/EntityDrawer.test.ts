import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { ref, inject, computed, toValue, type Component } from "vue";
import EntityDrawer from "./EntityDrawer.vue";
import * as entityDrawerModule from "@/composables/useEntityDrawer";
import * as entityDataModule from "@/composables/useEntityData";
import {
  RECORD_THEMES_KEY,
  IN_ENTITY_DRAWER_KEY,
} from "@/composables/useEntityDrawer";
import { getEntityConfig, type ProcessedEntity } from "@/config/entityRegistry";

vi.stubGlobal(
  "useRoute",
  vi.fn().mockReturnValue({
    fullPath: "/current-path",
    path: "/current-path",
    params: {},
  }),
);

const BRAZIL = { name: "Brazil", coldId: "BRA" };

vi.mock("@/composables/useJurisdictions", () => ({
  useJurisdictionLookup: () => ({
    findJurisdictionByCode: (code: string) =>
      code === "BRA" ? BRAZIL : undefined,
    findJurisdictionByName: (name: string) =>
      name === "Brazil" ? BRAZIL : undefined,
  }),
}));

const { navigateFromElement } = vi.hoisted(() => ({
  navigateFromElement: vi.fn(),
}));
vi.mock("@/composables/useSurfaceNavigation", () => ({
  useSurfaceNavigation: () => ({ navigateFromElement }),
}));

describe("EntityDrawer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  function mountComponent(
    drawerState: Partial<
      ReturnType<typeof entityDrawerModule.useEntityDrawer>
    > = {},
    dataState: Partial<ReturnType<typeof entityDataModule.useEntityData>> = {},
    courtDecisionContent: Component | true = true,
  ) {
    const mockUseEntityDrawer = {
      isOpen: ref(false),
      entity: ref(null),
      canGoBack: computed(() => false),
      listPosition: computed(() => null),
      stepThroughList: vi.fn(),
      closeDrawer: vi.fn(),
      goBack: vi.fn(),
      openDrawer: vi.fn(),
      ...drawerState,
    };
    vi.spyOn(entityDrawerModule, "useEntityDrawer").mockReturnValue(
      mockUseEntityDrawer,
    );

    const mockUseEntityData = {
      data: ref(null),
      isLoading: ref(false),
      error: ref(null),
      config: ref({}),
      ...dataState,
    };
    vi.spyOn(entityDataModule, "useEntityData").mockReturnValue(
      mockUseEntityData as unknown as ReturnType<
        typeof entityDataModule.useEntityData
      >,
    );

    return mount(EntityDrawer, {
      global: {
        stubs: {
          USlideover: {
            name: "USlideover",
            template:
              '<div class="u-slideover" v-if="open"><slot name="content" /></div>',
            props: ["open"],
          },
          UButton: true,
          NuxtLink: { props: ["to"], template: '<a :href="to"><slot /></a>' },
          LoadingBar: true,
          InlineError: true,
          EntityContent: true,
          CourtDecisionContent: courtDecisionContent,
          JurisdictionDrawerQA: true,
        },
      },
    });
  }

  it("renders when open", () => {
    const wrapper = mountComponent({
      isOpen: ref(true),
    });
    expect(wrapper.find(".u-slideover").exists()).toBe(true);
  });

  it("calls goBack when back button is clicked", async () => {
    const mockGoBack = vi.fn();
    const wrapper = mountComponent({
      isOpen: ref(true),
      canGoBack: computed(() => true),
      goBack: mockGoBack,
    });

    const backBtn = wrapper.findComponent('[icon="i-lucide-arrow-left"]');
    expect(backBtn.exists()).toBe(true);
    await backBtn.trigger("click");

    expect(mockGoBack).toHaveBeenCalled();
  });

  it("steps through the list the record was opened from", async () => {
    const stepThroughList = vi.fn();
    const wrapper = mountComponent({
      isOpen: ref(true),
      listPosition: computed(() => ({
        index: 0,
        total: 3,
        label: "related questions",
      })),
      stepThroughList,
    });

    expect(wrapper.text()).toContain("1 of 3 related questions");
    const previous = wrapper.findComponent('[icon="i-lucide-chevron-up"]');
    expect(previous.attributes("disabled")).toBe("true");
    await wrapper
      .findComponent('[icon="i-lucide-chevron-down"]')
      .trigger("click");

    expect(stepThroughList).toHaveBeenCalledWith(1);
  });

  it("calls closeDrawer when close button is clicked", async () => {
    const mockCloseDrawer = vi.fn();
    const wrapper = mountComponent({
      isOpen: ref(true),
      closeDrawer: mockCloseDrawer,
    });

    const closeBtn = wrapper.findComponent('[icon="i-lucide-x"]');
    expect(closeBtn.exists()).toBe(true);
    await closeBtn.trigger("click");

    expect(mockCloseDrawer).toHaveBeenCalled();
  });

  it("widens into the full page, and leaves a new tab to the browser", async () => {
    const closeDrawer = vi.fn();
    const isOpen = ref(true);
    const wrapper = mountComponent(
      {
        isOpen,
        entity: ref({
          coldId: "CD-1",
          table: "Court Decisions" as const,
          basePath: "/court-decision",
        }),
        closeDrawer,
      },
      { config: computed(() => getEntityConfig("/court-decision")) },
    );
    const fullPage = wrapper.findComponent(
      '[leading-icon="i-lucide-maximize"]',
    );

    await fullPage.trigger("click", { metaKey: true });
    expect(navigateFromElement).not.toHaveBeenCalled();

    await fullPage.trigger("click");
    expect(navigateFromElement).toHaveBeenCalledWith(
      null,
      "/court-decision/CD-1",
      { beforeNavigate: closeDrawer, isStillWanted: expect.any(Function) },
    );
    const { isStillWanted } = navigateFromElement.mock.calls[0]?.[2] ?? {};
    expect(isStillWanted()).toBe(true);

    isOpen.value = false;
    expect(isStillWanted()).toBe(false);
  });

  it("shows loading bar when isLoading is true", () => {
    const wrapper = mountComponent(
      { isOpen: ref(true) },
      { isLoading: ref(true) },
    );
    expect(wrapper.findComponent({ name: "LoadingBar" }).exists()).toBe(true);
  });

  it("keeps the current preview and its links until the next record is ready", async () => {
    const entity = ref({
      coldId: "CD-1",
      table: "Court Decisions" as const,
      basePath: "/court-decision",
    });
    const data = ref<ProcessedEntity | null>({
      coldId: "CD-1",
      caseTitle: "First",
    } as ProcessedEntity);
    const pending = ref(false);
    const wrapper = mountComponent(
      { isOpen: ref(true), entity },
      {
        data: computed(() => data.value),
        config: computed(() => getEntityConfig("/court-decision")),
        isLoading: pending,
      },
    );
    const firstContent = wrapper.findComponent({
      name: "CourtDecisionContent",
    }).element;

    pending.value = true;
    data.value = null;
    entity.value = { ...entity.value, coldId: "CD-2" };
    await wrapper.vm.$nextTick();

    expect(
      wrapper.findComponent({ name: "CourtDecisionContent" }).element,
    ).toBe(firstContent);
    expect(
      wrapper
        .findComponent('[leading-icon="i-lucide-maximize"]')
        .attributes("to"),
    ).toBe("/court-decision/CD-1");
    expect(wrapper.findComponent({ name: "LoadingBar" }).exists()).toBe(false);
    expect(wrapper.find('[role="status"]').exists()).toBe(false);
    expect(
      wrapper.find('[data-testid="entity-drawer"]').attributes("aria-busy"),
    ).toBe("true");

    data.value = { coldId: "CD-2", caseTitle: "Second" } as ProcessedEntity;
    pending.value = false;
    await wrapper.vm.$nextTick();
    await wrapper.vm.$nextTick();

    expect(
      wrapper.findComponent({ name: "CourtDecisionContent" }).props("data"),
    ).toMatchObject({ coldId: "CD-2" });
    expect(
      wrapper
        .findComponent('[leading-icon="i-lucide-maximize"]')
        .attributes("to"),
    ).toBe("/court-decision/CD-2");
    expect(wrapper.find('[role="status"]').exists()).toBe(false);
  });

  it("heads a record with its type, colour and country, and hands on its themes", () => {
    let themes: unknown;
    const wrapper = mountComponent(
      {
        isOpen: ref(true),
        entity: ref({
          coldId: "CD-1",
          table: "Court Decisions" as const,
          basePath: "/court-decision",
        }),
      },
      {
        data: computed(
          () =>
            ({
              coldId: "CD-1",
              relations: {
                jurisdictions: [BRAZIL],
                themes: [{ theme: "Party autonomy" }],
              },
            }) as unknown as ProcessedEntity,
        ),
        config: computed(() => getEntityConfig("/court-decision")),
      },
      {
        setup() {
          themes = toValue(inject(RECORD_THEMES_KEY));
          return () => null;
        },
      },
    );

    const header = wrapper.find("header");
    expect(header.classes()).toContain("type-court-decision");
    expect(
      header.findAll("a").map((link) => [link.attributes("href"), link.text()]),
    ).toEqual([
      ["/court-decision", "Court Decision"],
      ["/jurisdiction/BRA", "Brazil"],
    ]);
    expect(themes).toEqual(["Party autonomy"]);
  });

  it("keeps the entity during exit and clears it after the drawer leaves", async () => {
    const isOpen = ref(true);
    const entity = ref({
      coldId: "CD-1",
      table: "Court Decisions" as const,
      basePath: "/court-decision",
    } as ReturnType<
      typeof entityDrawerModule.useEntityDrawer
    >["entity"]["value"]);
    const wrapper = mountComponent({ isOpen, entity });
    const slideover = wrapper.findComponent({ name: "USlideover" });
    const [basePath, coldId] = vi
      .mocked(entityDataModule.useEntityData)
      .mock.calls.at(-1)!;

    isOpen.value = false;
    entity.value = null;
    await wrapper.vm.$nextTick();

    expect(toValue(basePath)).toBe("/court-decision");
    expect(toValue(coldId)).toBe("CD-1");

    slideover.vm.$emit("after:leave");
    await wrapper.vm.$nextTick();

    expect(toValue(coldId)).toBe("");
  });

  it("does not clear a reopened drawer when an earlier exit finishes", async () => {
    const isOpen = ref(true);
    const entity = ref({
      coldId: "CD-1",
      table: "Court Decisions" as const,
      basePath: "/court-decision",
    } as ReturnType<
      typeof entityDrawerModule.useEntityDrawer
    >["entity"]["value"]);
    const wrapper = mountComponent({ isOpen, entity });
    const [, coldId] = vi
      .mocked(entityDataModule.useEntityData)
      .mock.calls.at(-1)!;

    isOpen.value = false;
    entity.value = null;
    await wrapper.vm.$nextTick();
    entity.value = {
      coldId: "CD-2",
      table: "Court Decisions",
      basePath: "/court-decision",
    };
    isOpen.value = true;
    await wrapper.vm.$nextTick();
    wrapper.findComponent({ name: "USlideover" }).vm.$emit("after:leave");
    await wrapper.vm.$nextTick();

    expect(toValue(coldId)).toBe("CD-2");
  });

  it("shows InlineError when error is present", () => {
    const wrapper = mountComponent(
      { isOpen: ref(true) },
      { error: ref(new Error("Test error")) },
    );
    expect(wrapper.findComponent({ name: "InlineError" }).exists()).toBe(true);
  });

  it("provides in-entity-drawer context to its children", () => {
    let providedValue: unknown;

    const mockUseEntityDrawer = {
      isOpen: ref(true),
      entity: ref(null),
      canGoBack: computed(() => false),
      listPosition: computed(() => null),
      stepThroughList: vi.fn(),
      closeDrawer: vi.fn(),
      openDrawer: vi.fn(),
      goBack: vi.fn(),
    };
    vi.spyOn(entityDrawerModule, "useEntityDrawer").mockReturnValue(
      mockUseEntityDrawer,
    );
    vi.spyOn(entityDataModule, "useEntityData").mockReturnValue({
      data: ref(null),
      isLoading: ref(false),
      error: ref(null),
      config: ref({}),
    } as unknown as ReturnType<typeof entityDataModule.useEntityData>);

    mount(EntityDrawer, {
      global: {
        stubs: {
          USlideover: {
            setup() {
              providedValue = inject(IN_ENTITY_DRAWER_KEY);
              return () => null;
            },
          },
        },
      },
    });

    expect(providedValue).toBe(true);
  });
});
