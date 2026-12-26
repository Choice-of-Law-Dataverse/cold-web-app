<template>
  <div class="w-full">
    <div
      ref="tableElement"
      class="entity-list-table border-cold-gray relative border-y"
      :class="[
        getTypeColorClass(props.linkBase),
        { 'entity-list-table--loading': props.loading },
      ]"
      :style="widthVars"
      :aria-busy="props.loading || undefined"
    >
      <div
        v-if="props.loading"
        class="entity-list-table__progress"
        aria-hidden="true"
      >
        <span class="entity-list-table__progress-shuttle" />
      </div>
      <div class="entity-list-table__body">
        <UTable :columns="utableColumns" :data="props.rows" :ui="utableUi">
          <template
            v-for="(col, index) in props.columns"
            #[`${col.key}-cell`]="{ row }"
            :key="col.key"
          >
            <component
              :is="row.original.coldId ? 'a' : 'span'"
              :href="
                row.original.coldId ? rowHref(row.original.coldId) : undefined
              "
              data-testid="entity-row-link"
              :aria-current="
                row.original.coldId &&
                isOpenRecord(props.linkBase, row.original.coldId)
                  ? 'true'
                  : undefined
              "
              class="table-row-link"
              :class="row.original.coldId ? '' : 'text-gray-400'"
              @click="
                row.original.coldId &&
                handleRowClick($event, row.original.coldId)
              "
            >
              <slot :name="`cell-${col.key}`" :row="row.original" :column="col">
                <span
                  :data-record-title="index === 0 || undefined"
                  class="text-cold-night block overflow-hidden text-sm font-medium text-ellipsis whitespace-nowrap"
                >
                  {{ row.original[col.key] || "—" }}
                </span>
              </slot>
            </component>
          </template>

          <template #empty>
            <span v-if="!props.loading">
              {{
                props.emptyMessage ?? "No results match the selected filters."
              }}
            </span>
          </template>
        </UTable>
      </div>
    </div>

    <EntityListPagination
      v-if="props.total && props.pageSize && props.total > props.pageSize"
      :page="page ?? 1"
      :total="props.total"
      :page-size="props.pageSize"
      @update:page="page = $event"
    />
  </div>
</template>

<script setup lang="ts">
import {
  computed,
  h,
  reactive,
  resolveComponent,
  useTemplateRef,
  watch,
  watchEffect,
  type CSSProperties,
} from "vue";
import EntityListPagination from "@/components/layout/EntityListPagination.vue";
import { useEntityDrawer } from "@/composables/useEntityDrawer";
import { useOpenRecord } from "@/composables/useOpenRecord";
import {
  getEntityConfig,
  getPluralNoun,
  getTypeColorClass,
} from "@/config/entityRegistry";
import { prefersReducedMotion } from "@/utils/reducedMotion";

export interface EntityListColumn {
  key: string;
  header: string;
  width?: string;
  sortable?: boolean | string;
  /** Leaves a narrow window to the columns people recognise a record by. */
  isHiddenOnPhones?: boolean;
}

const ICON_SORT_NONE = "i-material-symbols:unfold-more";
const ICON_SORT_ASC = "i-material-symbols:arrow-upward-rounded";
const ICON_SORT_DESC = "i-material-symbols:arrow-downward-rounded";

const COL_WIDTH_CLASSES =
  "[&_th:nth-child(1)]:w-[var(--el-col-1-w,auto)] [&_td:nth-child(1)]:w-[var(--el-col-1-w,auto)] " +
  "[&_th:nth-child(2)]:w-[var(--el-col-2-w,auto)] [&_td:nth-child(2)]:w-[var(--el-col-2-w,auto)] " +
  "[&_th:nth-child(3)]:w-[var(--el-col-3-w,auto)] [&_td:nth-child(3)]:w-[var(--el-col-3-w,auto)] " +
  "[&_th:nth-child(4)]:w-[var(--el-col-4-w,auto)] [&_td:nth-child(4)]:w-[var(--el-col-4-w,auto)] " +
  "[&_th:nth-child(5)]:w-[var(--el-col-5-w,auto)] [&_td:nth-child(5)]:w-[var(--el-col-5-w,auto)]";

const SORT_BTN_CLASSES =
  "px-1.5 py-1 -ml-1.5 rounded text-[11px] font-bold uppercase tracking-[0.06em] text-cold-night-alpha hover:bg-cold-purple-alpha hover:text-cold-night";

const props = withDefaults(
  defineProps<{
    columns: EntityListColumn[];
    rows: Array<{ coldId?: string } & Record<string, unknown>>;
    linkBase: string;
    total?: number;
    pageSize?: number;
    loading?: boolean;
    emptyMessage?: string;
  }>(),
  { pageSize: 100 },
);

const page = defineModel<number>("page");
const orderBy = defineModel<string | undefined>("orderBy");
const orderDir = defineModel<"asc" | "desc" | undefined>("orderDir");

watchEffect(() => {
  if (import.meta.server || props.loading || props.total == null || !page.value)
    return;
  const lastPage = Math.max(1, Math.ceil(props.total / props.pageSize));
  if (page.value > lastPage) page.value = lastPage;
});

const UButton = resolveComponent("UButton");

const tableElement = useTemplateRef("tableElement");
const { openDrawer, entity: openEntity } = useEntityDrawer();
const { isOpenRecord } = useOpenRecord();

const listedIds = computed(() => props.rows.flatMap((row) => row.coldId || []));

/** Follows the table, so the panel's arrows keep to the order it shows. */
const drawerList = reactive({
  label: computed(() =>
    (props.total ?? 0) > props.pageSize
      ? "on this page"
      : getPluralNoun(props.linkBase),
  ),
  coldIds: listedIds,
});

/** Keeps the row in sight as the panel's arrows step through the table. */
watch(
  () => openEntity.value?.coldId,
  (coldId, previous) => {
    if (!coldId || !previous) return;
    tableElement.value
      ?.querySelector("[aria-current]")
      ?.closest("tr")
      ?.scrollIntoView({
        block: "nearest",
        behavior: prefersReducedMotion() ? "instant" : "smooth",
      });
  },
  { flush: "post" },
);

const rowHref = (coldId: string) => `${props.linkBase}/${coldId}`;

const handleRowClick = (event: MouseEvent, coldId: string) => {
  if (event.metaKey || event.ctrlKey || event.shiftKey) return;
  const config = getEntityConfig(props.linkBase);
  if (!config) return;
  event.preventDefault();
  const source =
    event.currentTarget instanceof Element
      ? event.currentTarget.closest("tr")
      : null;
  return openDrawer(coldId, config.table, props.linkBase, {
    source,
    list: drawerList,
  });
};

const orderField = (col: EntityListColumn) =>
  typeof col.sortable === "string" ? col.sortable : col.key;

const toggleSort = (col: EntityListColumn) => {
  const field = orderField(col);
  if (orderBy.value !== field) {
    orderBy.value = field;
    orderDir.value = "asc";
  } else {
    orderDir.value = orderDir.value === "asc" ? "desc" : "asc";
  }
  page.value = 1;
};

const sortIcon = (col: EntityListColumn) => {
  if (orderBy.value !== orderField(col)) return ICON_SORT_NONE;
  return orderDir.value === "asc" ? ICON_SORT_ASC : ICON_SORT_DESC;
};

const utableColumns = computed(() => {
  return props.columns.map((col) => {
    const visibility = col.isHiddenOnPhones ? "max-sm:hidden" : "";
    const meta = { class: { th: visibility, td: visibility } };
    if (!col.sortable) {
      return {
        id: col.key,
        accessorKey: col.key,
        meta,
        header: col.header,
      };
    }
    return {
      id: col.key,
      accessorKey: col.key,
      meta,
      header: () =>
        h(UButton, {
          color: "neutral",
          variant: "ghost",
          size: "xs",
          label: col.header,
          trailingIcon: sortIcon(col),
          class: [
            SORT_BTN_CLASSES,
            orderBy.value === orderField(col) && "text-cold-night",
          ],
          onClick: () => toggleSort(col),
        }),
    };
  });
});

const utableUi = {
  base: `table-fixed w-full ${COL_WIDTH_CLASSES}`,
  thead: "border-b border-cold-gray",
  th: "overflow-hidden text-ellipsis whitespace-nowrap py-3.5 text-[11px] font-bold uppercase tracking-[0.06em] text-cold-night-alpha",
  tbody:
    "divide-cold-gray-alpha [&>tr]:h-16 [&>tr]:cursor-pointer [&>tr]:transition-colors [&>tr]:hover:bg-[image:var(--gradient-row-hover)]",
  td: "overflow-hidden text-ellipsis whitespace-nowrap h-16 align-middle !p-0",
  empty: "py-12 px-6 text-center text-sm text-cold-night-alpha",
};

const widthVars = computed<CSSProperties>(() => {
  const vars: Record<string, string> = {};
  props.columns.forEach((col, idx) => {
    if (col.width) vars[`--el-col-${idx + 1}-w`] = col.width;
  });
  return vars;
});
</script>

<style scoped>
.table-row-link {
  display: flex;
  align-items: center;
  text-decoration: none;
  color: inherit;
  width: 100%;
  height: 100%;
  padding: 0 1rem;
}

.entity-list-table :deep(tr:has([aria-current])) {
  scroll-margin-block: calc(var(--nav-height-scrolled) + 4rem) 4rem;
  background: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 10%,
    transparent
  );
}

.table-row-link[aria-current],
.table-row-link[aria-current] :deep(*) {
  color: var(--type-color, var(--color-cold-purple));
}

.entity-list-table--loading {
  cursor: progress;
}

.entity-list-table__body {
  transition: opacity 220ms ease;
}

.entity-list-table--loading .entity-list-table__body {
  opacity: 0.5;
  pointer-events: none;
}

.entity-list-table__progress {
  position: absolute;
  top: -1px;
  left: 0;
  right: 0;
  height: 1.5px;
  overflow: hidden;
  pointer-events: none;
  z-index: 2;
  background: color-mix(in srgb, var(--color-cold-purple) 8%, transparent);
}

.entity-list-table__progress-shuttle {
  position: absolute;
  inset: 0;
  background: linear-gradient(
    90deg,
    transparent 0%,
    color-mix(in srgb, var(--color-cold-purple) 70%, white) 40%,
    var(--color-cold-purple) 50%,
    var(--color-cold-green) 58%,
    transparent 100%
  );
  animation: entity-list-table-shuttle 1.3s cubic-bezier(0.45, 0, 0.55, 1)
    infinite;
  transform: translateX(-100%);
}

@keyframes entity-list-table-shuttle {
  0% {
    transform: translateX(-100%);
  }
  100% {
    transform: translateX(100%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .entity-list-table__body {
    transition: none;
  }
  .entity-list-table__progress-shuttle {
    animation: none;
    transform: none;
    background: color-mix(in srgb, var(--color-cold-purple) 50%, transparent);
  }
}
</style>
