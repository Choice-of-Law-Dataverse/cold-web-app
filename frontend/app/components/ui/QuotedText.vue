<template>
  <blockquote class="quoted-text"><slot /></blockquote>
</template>

<style scoped>
.quoted-text {
  max-width: 38em;
  padding-left: 1rem;
  border-left: 3px solid
    color-mix(in srgb, var(--color-cold-purple) 35%, transparent);
  font-size: var(--prose-size, 0.9375rem);
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: break-word;
}
</style>
