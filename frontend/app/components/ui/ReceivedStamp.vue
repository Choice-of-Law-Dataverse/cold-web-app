<template>
  <div class="received" aria-hidden="true">
    <span
      v-for="(width, index) in LINE_WIDTHS"
      :key="index"
      class="received__line"
      :style="{ width }"
    />
    <svg class="received__seal" viewBox="0 0 120 120">
      <defs>
        <path
          id="received-seal-ring"
          d="M17 60a43 43 0 1 1 86 0a43 43 0 1 1-86 0"
        />
      </defs>
      <circle cx="60" cy="60" r="56" stroke-width="3" />
      <circle cx="60" cy="60" r="35" stroke-width="1.5" />
      <text font-size="11.5" textLength="262">
        <textPath href="#received-seal-ring">
          Choice of Law Dataverse • Lucerne •
        </textPath>
      </text>
      <text x="60" y="64" text-anchor="middle" font-size="13">Received</text>
    </svg>
  </div>
</template>

<script setup lang="ts">
const LINE_WIDTHS = ["60%", "100%", "100%", "72%", "100%"];
</script>

<style scoped>
.received {
  position: relative;
  width: 8.25rem;
  height: 10.5rem;
  padding: 1.25rem 1.125rem;
  background: white;
  border: 1px solid color-mix(in srgb, var(--color-cold-night) 10%, white);
  border-radius: 6px;
  box-shadow: 0 10px 24px -14px
    color-mix(in srgb, var(--color-cold-night) 45%, transparent);
}

.received__line {
  display: block;
  height: 5px;
  margin-bottom: 9px;
  border-radius: 3px;
  background: color-mix(in srgb, var(--color-cold-night) 10%, white);
}

.received__line:first-child {
  margin-bottom: 14px;
  background: color-mix(in srgb, var(--color-cold-night) 26%, white);
}

.received__seal {
  position: absolute;
  right: -2.375rem;
  bottom: -0.875rem;
  width: 7rem;
  height: 7rem;
  transform: rotate(-13deg);
  mix-blend-mode: multiply;
}

.received__seal circle {
  fill: none;
  stroke: var(--color-cold-purple);
}

.received__seal text {
  font-weight: 700;
  fill: var(--color-cold-purple);
}

@media (prefers-reduced-motion: no-preference) {
  .received {
    animation: received-thump 420ms 650ms ease-out;
  }

  .received__seal {
    animation: received-stamp 360ms 400ms both;
  }
}

@keyframes received-stamp {
  from {
    opacity: 0;
    transform: translate(10px, -46px) rotate(-3deg) scale(1.7);
    animation-timing-function: cubic-bezier(0.6, 0, 0.9, 0.4);
  }
  70% {
    opacity: 1;
    transform: rotate(-13deg) scale(0.94);
  }
}

@keyframes received-thump {
  20% {
    transform: translateY(5px) rotate(1.6deg);
  }
  55% {
    transform: translateY(-1px) rotate(-0.5deg);
  }
}
</style>
