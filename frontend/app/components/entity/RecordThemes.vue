<template>
  <div
    v-if="themes.length > 0"
    class="record-themes"
    role="group"
    aria-label="Themes"
  >
    <SchipTheme
      v-for="theme in themes"
      :key="theme"
      :to="themeSearchPath(theme)"
      compact
    >
      {{ theme }}
    </SchipTheme>
  </div>
</template>

<script setup lang="ts">
import { computed, inject } from "vue";
import SchipTheme from "@/components/ui/SchipTheme.vue";
import { RECORD_THEMES_KEY } from "@/composables/useEntityDrawer";
import { themeSearchPath } from "@/composables/useRecordTags";

/** The themes of a record, under its title on its page and in the side panel. */
const props = defineProps<{
  /** Title of the record; a provision's theme often only repeats it */
  title: string;
}>();

const provided = inject(RECORD_THEMES_KEY, undefined);
const themes = computed(
  () => provided?.value.filter((theme) => theme !== props.title) ?? [],
);
</script>

<style scoped>
.record-themes {
  display: flex;
  flex-wrap: wrap;
  gap: 0.375rem;
  margin-top: 0.75rem;
}
</style>
