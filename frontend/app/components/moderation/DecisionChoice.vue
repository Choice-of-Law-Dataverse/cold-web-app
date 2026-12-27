<template>
  <button
    type="button"
    class="match"
    :class="{
      'match--selected': selected && !isNew,
      'match--new': isNew,
      'match--new-selected': isNew && selected,
    }"
    :aria-pressed="selected"
  >
    <span class="text-cold-night text-sm font-medium">{{ title }}</span>
    <span class="text-cold-slate text-xs">{{ details }}</span>
  </button>
</template>

<script setup lang="ts">
defineProps<{
  title: string;
  details: string;
  selected: boolean;
  isNew?: boolean;
}>();
</script>

<style scoped>
.match {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: 0.125rem;
  padding: 0.625rem 0.875rem;
  border: 1px solid var(--color-cold-gray);
  border-radius: 8px;
  text-align: left;
  cursor: pointer;
}

.match:hover,
.match--selected {
  border-color: var(--color-cold-purple);
}

.match--selected {
  background: var(--gradient-subtle);
}

.match--new {
  margin-top: 0.5rem;
  border-style: dashed;
}

.match--new:hover,
.match--new-selected {
  border-color: var(--color-cold-green);
}

.match--new-selected {
  border-style: solid;
  background: var(--color-cold-green-alpha-10);
}
</style>
