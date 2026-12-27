<template>
  <nav
    aria-label="Main navigation"
    class="border-cold-gray nav-scrolled sticky top-0 z-50 w-full border-b bg-white px-3 sm:px-6"
    :class="{ 'bg-purple-active': isExpanded }"
  >
    <div class="nav-inner max-w-container mx-auto w-full py-3 sm:py-6 sm:pt-8">
      <div
        class="relative flex items-center justify-between space-x-4 sm:space-x-8"
      >
        <NavSearchBar
          :search-text="searchText"
          :class="{ 'max-sm:hidden': isMenuOpen }"
          :is-scrolled="true"
          @update:search-text="searchText = $event"
          @update:is-expanded="isExpanded = $event"
        />

        <NuxtLink
          v-if="!isExpanded"
          to="/"
          class="nav-logo flex items-center justify-center"
          :class="{ 'max-sm:hidden': isMenuOpen }"
          aria-label="Home"
        >
          <ColdLogo class="logo-img" :is-rolling="isLoading || waits > 0" />
        </NuxtLink>

        <NavMenu v-if="!isExpanded" ref="navMenu" />
      </div>
    </div>
  </nav>
</template>

<script setup lang="ts">
import { computed, ref, onMounted, onUnmounted, watch } from "vue";
import { useRoute } from "vue-router";
import { useLoadingIndicator } from "#imports";
import { useLogoWaits } from "@/composables/useLogoWait";
import eventBus from "@/eventBus";
import ColdLogo from "@/components/logo/ColdLogo.vue";
import NavSearchBar from "@/components/layout/NavSearchBar.vue";
import NavMenu from "@/components/layout/NavMenu.vue";

const route = useRoute();
const { isLoading } = useLoadingIndicator({ hideDelay: 0 });
const waits = useLogoWaits();

const searchText = ref("");
const isExpanded = ref(false);
const navMenu = ref<InstanceType<typeof NavMenu> | null>(null);
const isMenuOpen = computed(() => navMenu.value?.showMenu ?? false);

function updateSearchFromEvent(query: unknown): void {
  searchText.value = typeof query === "string" ? query : "";
}

watch(
  () => route.query.q,
  (newQ) => {
    searchText.value = typeof newQ === "string" ? newQ : "";
  },
);

onMounted(() => {
  const q = route.query.q;
  if (typeof q === "string") {
    searchText.value = q;
  }

  eventBus.on("update-search", updateSearchFromEvent);
});

onUnmounted(() => {
  eventBus.off("update-search", updateSearchFromEvent);
});
</script>

<style scoped>
.logo-img {
  width: auto;
  height: 1.5rem;
}

a {
  color: var(--color-cold-night);
  text-decoration: none;
}

.bg-purple-active {
  background-color: color-mix(in srgb, var(--color-cold-purple) 5%, white);
}

nav {
  min-height: var(--nav-height);
  max-height: var(--nav-height);
  transition:
    min-height 0.2s ease,
    max-height 0.2s ease;
}

.nav-inner {
  transition: padding 0.2s ease;
}

nav.nav-scrolled {
  min-height: var(--nav-height-scrolled);
  max-height: var(--nav-height-scrolled);
  background: rgba(255, 255, 255, 0.88);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

nav.nav-scrolled .nav-inner {
  padding-top: 0.5rem;
  padding-bottom: 0.5rem;
}

@media (min-width: 640px) {
  nav.nav-scrolled .nav-inner {
    padding-top: 0.75rem;
    padding-bottom: 0.75rem;
  }

  .nav-logo {
    position: absolute;
    top: 50%;
    left: 50%;
    z-index: 10;
    transform: translate(-50%, -50%);
  }

  .logo-img {
    height: 2rem;
  }
}

@media (max-width: 639px) {
  .nav-logo {
    flex: 0 0 auto;
    margin-left: 0.3rem;
    margin-right: 0.5rem;
  }
}
</style>
