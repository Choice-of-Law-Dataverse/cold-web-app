<template>
  <blockquote class="quoted-text"><slot /></blockquote>
</template>

<style scoped>
.quoted-text {
  position: relative;
  max-width: 38em;
  padding-left: 1.5rem;
  font-size: var(--prose-size, 0.9375rem);
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: break-word;
}

/* A quotation mark, because a bar at the side stands for a record type */
.quoted-text::before {
  content: "\201C" / "";
  position: absolute;
  top: 0.05em;
  left: 0;
  font-size: 2.25rem;
  font-weight: 600;
  line-height: 1;
  color: color-mix(in srgb, var(--color-cold-purple) 45%, white);
}
</style>
