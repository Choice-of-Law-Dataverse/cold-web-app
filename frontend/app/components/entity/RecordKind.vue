<template>
  <NuxtLink v-if="type?.to" :to="type.to" class="record-kind__type">
    {{ type.label }}
  </NuxtLink>
  <span v-else-if="type" class="record-kind__type">{{ type.label }}</span>
  <NuxtLink
    v-for="jurisdiction in jurisdictions"
    :key="jurisdiction.coldId"
    :to="`/jurisdiction/${jurisdiction.coldId}`"
    class="record-kind__jurisdiction"
  >
    <JurisdictionFlag
      :iso3="jurisdiction.coldId"
      alt=""
      class="record-kind__flag"
    />
    <span>{{ jurisdiction.name }}</span>
  </NuxtLink>
</template>

<script setup lang="ts">
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";

/**
 * What kind of record this is and its country, in the header of its page and of
 * the side panel, and on search results. The row around it sets `--type-color` and lays it out.
 */
defineProps<{
  type: { label: string; to: string } | null;
  jurisdictions: { name: string; coldId: string }[];
}>();
</script>

<style scoped>
.record-kind__type {
  flex-shrink: 0;
  font-weight: 600;
  color: color-mix(
    in srgb,
    var(--type-color, var(--color-cold-purple)) 80%,
    black
  );
}

.record-kind__jurisdiction {
  display: flex;
  align-items: center;
  gap: 0.375rem;
  min-width: 0;
  color: var(--color-cold-night);
}

.record-kind__jurisdiction span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

a.record-kind__type:hover,
.record-kind__jurisdiction:hover span {
  text-decoration: underline;
  text-underline-offset: 0.2em;
}

.record-kind__flag {
  flex-shrink: 0;
  width: auto;
  height: 0.6875rem;
}
</style>
