<template>
  <div class="loading-card space-y-3" role="status" aria-label="Loading">
    <div class="loading-skeleton loading-skeleton--sm w-28" />
    <div class="loading-skeleton w-96 max-w-full" />
    <div class="loading-skeleton w-72 max-w-full" />
    <span class="sr-only">Loading content</span>
  </div>
</template>

<style scoped>
.loading-card {
  padding: 1.25rem 1.5rem;
  border-radius: 0.5rem;
  background: white;
}

.loading-skeleton {
  height: 16px;
  border-radius: 4px;
  background: linear-gradient(
    135deg,
    color-mix(in srgb, var(--color-cold-purple) 8%, white),
    color-mix(in srgb, var(--color-cold-green) 6%, white)
  );
  position: relative;
  overflow: hidden;
}

.loading-skeleton--sm {
  height: 12px;
}

.loading-skeleton::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(
    90deg,
    transparent 0%,
    color-mix(in srgb, var(--color-cold-purple) 12%, white) 50%,
    transparent 100%
  );
  animation: shimmer 1.8s ease-in-out infinite;
  transform: translateX(-100%);
}

@keyframes shimmer {
  0% {
    transform: translateX(-100%);
  }
  100% {
    transform: translateX(100%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .loading-skeleton::after {
    animation: none;
    transform: none;
    background: color-mix(in srgb, var(--color-cold-purple) 4%, transparent);
  }
}
</style>
