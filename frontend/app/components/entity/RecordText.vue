<template>
  <p class="record-text"><slot /></p>
</template>

<style scoped>
.record-text {
  max-width: 38em;
  font-size: var(--prose-size);
  line-height: 1.7;
  white-space: pre-line;
  overflow-wrap: break-word;
}
</style>
