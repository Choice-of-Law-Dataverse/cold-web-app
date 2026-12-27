<template>
  <svg
    ref="flag"
    class="footer-flag"
    viewBox="0 0 441 419"
    role="img"
    aria-label="Choice of Law Dataverse flag"
    @pointerenter="gust"
  >
    <path :d="coldFlag.pole" fill="#fff" />
    <path
      v-for="(part, index) in coldFlag.cloth"
      :key="index"
      :d="waveFlag(part.path, time, wind)"
      :fill="part.fill"
    />
  </svg>
</template>

<script setup lang="ts">
import { useTemplateRef } from "vue";
import coldFlag from "@/assets/coldFlag.json";
import { useFlagBreeze } from "@/composables/useFlagBreeze";
import { waveFlag } from "@/utils/flagWave";

const { wind, time, gust } = useFlagBreeze(useTemplateRef<SVGElement>("flag"));
</script>

<style scoped>
.footer-flag {
  overflow: visible;
}
</style>
