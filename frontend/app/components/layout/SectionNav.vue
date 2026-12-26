<template>
  <nav>
    <div
      ref="bar"
      class="nav-wrapper scrollbar-hidden relative overflow-x-auto"
    >
      <ul class="relative z-0 inline-flex list-none items-center gap-1">
        <li
          v-for="link in links"
          :key="link.key"
          class="section-nav-item"
          :class="{ 'section-nav-item-active': activeTab === link.key }"
          :data-active-tab="activeTab === link.key || undefined"
          @click="setActiveTab(link.path)"
        >
          {{ link.label }}
          <span
            v-if="activeTab === link.key"
            class="section-nav-underline"
            data-tab-underline
            aria-hidden="true"
          />
        </li>
      </ul>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "#imports";
import { useTabUnderline } from "@/composables/useTabUnderline";
import { aboutNavLinks } from "@/config/navigation";

interface NavLink {
  label: string;
  key: string;
  path: string;
}

interface Props {
  links?: NavLink[];
}

const props = withDefaults(defineProps<Props>(), {
  links: () => aboutNavLinks,
});

const router = useRouter();
const route = useRoute();
const bar = ref<HTMLElement | null>(null);

const activeTab = computed(() => {
  const segment = route.path.split("/").pop();
  return segment || props.links[0]?.key || "";
});

useTabUnderline({
  bar,
  tabKeys: () => props.links.map((link) => link.key),
  activeKey: () => activeTab.value,
});

function setActiveTab(path: string): void {
  void router.push(path);
}
</script>

<style scoped>
.nav-wrapper {
  position: relative;
  z-index: 0;
  margin-bottom: 1rem;
  overflow-x: auto;
  -ms-overflow-style: none;
  scrollbar-width: none;
}

.nav-wrapper::-webkit-scrollbar {
  display: none;
}

ul {
  display: inline-flex;
  width: max-content;
  min-width: 100%;
  white-space: nowrap;
  position: relative;
  border-bottom: 2px solid rgb(229 231 235);
}

ul::-webkit-scrollbar {
  display: none;
}
</style>

<style>
@reference "@/assets/styles.css";

.nav-tab,
.section-nav-item {
  @apply text-cold-night relative -mb-0.5 cursor-pointer rounded-t-lg px-4 py-2.5 text-sm font-medium whitespace-nowrap transition-colors duration-150;
}

.nav-tab:hover,
.section-nav-item:hover {
  background: var(--gradient-subtle);
}

.nav-tab:focus-visible,
.section-nav-item:focus-visible {
  @apply outline-cold-purple outline-2 -outline-offset-2;
}

.nav-tab--bordered {
  @apply border-b-2 border-gray-200;
}

.nav-tab--active {
  @apply border-cold-purple text-cold-purple border-b-2 font-semibold;
}

.section-nav-item-active {
  @apply text-cold-purple font-semibold;
}

.section-nav-underline {
  @apply bg-cold-purple pointer-events-none absolute inset-x-0 bottom-0 z-1 h-0.5 origin-left;
}
</style>
