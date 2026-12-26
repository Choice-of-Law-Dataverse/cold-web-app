<template>
  <UCard class="h-full w-full" :ui="{ body: '!p-0' }">
    <GradientTopBorder />
    <div class="flex flex-col gap-4 p-4 sm:p-6">
      <div>
        <h2 class="card-title">{{ title }}</h2>
        <p class="card-subtitle">
          Compare legal frameworks across jurisdictions
        </p>
      </div>

      <div v-for="(comparison, index) in comparisons" :key="index">
        <NuxtLink
          :to="`/jurisdiction/${comparison.left}?compare=${comparison.right}#questions-and-answers`"
          class="comparison-link block no-underline"
        >
          <div class="comparison-row">
            <div class="comparison-side">
              <JurisdictionFlag
                class="comparison-flag"
                :iso3="comparison.left"
                size="lg"
                :alt="`${comparison.left} flag`"
              />
              <span class="jurisdiction-code">{{ comparison.left }}</span>
            </div>

            <span class="comparison-vs">vs</span>

            <div class="comparison-side">
              <JurisdictionFlag
                class="comparison-flag"
                :iso3="comparison.right"
                size="lg"
                :alt="`${comparison.right} flag`"
              />
              <span class="jurisdiction-code">{{ comparison.right }}</span>
            </div>
          </div>
        </NuxtLink>
      </div>
    </div>
  </UCard>
</template>

<script setup lang="ts">
import JurisdictionFlag from "@/components/ui/JurisdictionFlag.vue";
import GradientTopBorder from "@/components/ui/GradientTopBorder.vue";

interface Comparison {
  left: string;
  right: string;
}

withDefaults(
  defineProps<{
    title?: string;
    comparisons: Comparison[];
  }>(),
  { title: "Compare Jurisdictions" },
);
</script>

<style scoped>
@reference "@/assets/styles.css";

.comparison-row {
  @apply flex items-center justify-center gap-6 rounded-lg px-4 py-3 shadow-sm transition-all duration-150;
  background: var(--gradient-subtle);
}

.comparison-row:hover {
  @apply shadow;
  background: var(--gradient-subtle-emphasis);
}

.comparison-side {
  @apply flex w-20 flex-col items-center gap-1;
}

.jurisdiction-code {
  @apply text-sm font-semibold;
  color: var(--color-cold-night);
}

.comparison-vs {
  @apply text-sm font-medium text-gray-400;
}

@media (prefers-reduced-motion: no-preference) {
  .comparison-flag,
  .comparison-vs {
    transition: transform 520ms var(--motion-spring);
  }

  .comparison-link:is(:hover, :focus-visible) {
    .comparison-side:first-child .comparison-flag {
      transform: translateX(52px) rotate(7deg);
    }

    .comparison-side:last-child .comparison-flag {
      transform: translateX(-52px) rotate(-7deg);
    }

    .comparison-vs {
      transform: translateY(12px);
    }
  }
}
</style>
