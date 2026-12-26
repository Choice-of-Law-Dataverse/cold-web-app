<template>
  <svg class="cold-logo" viewBox="0 0 300.98 103.07" aria-hidden="true">
    <path
      d="M0,43.51C0,19.91,10.69,4.39,33.65,4.39c21.13,0,31.17,9,32.34,30.26h-18.52c-.65-10.17-4.7-14.74-13.82-14.74-12.52,0-15,9.13-15,23.6s2.48,23.6,15,23.6c9.65,0,13.17-4.43,13.82-14.61h18.52c-1.43,20.74-12.26,30.13-32.47,30.13C9.52,82.64,0,68.03,0,43.51Z"
    />
    <path
      class="cold-logo__o"
      d="M79.55,30.39C79.55,7.04,96.63,0,111.37,0c15.91,0,31.82,6.65,31.82,30.39s-17.08,30.52-31.82,30.52c-15.91,0-31.82-6.78-31.82-30.52ZM125.06,30.39c0-11.61-4.96-16.17-13.69-16.17s-13.7,4.56-13.7,16.17,4.96,16.17,13.7,16.17,13.69-4.57,13.69-16.17Z"
    />
    <path d="M162.23,5.82h18.13v60.38h38.73v15.13h-56.86V5.82Z" />
    <path
      class="cold-logo__d"
      d="M240.47,27.56h24.91c25.3,0,35.61,12.65,35.61,37.69,0,23.47-10.56,37.82-35.61,37.82h-24.91V27.56ZM258.6,87.94h6.78c13.69,0,16.95-7.69,16.95-22.69s-3.26-22.56-16.95-22.56h-6.78v45.25Z"
    />
  </svg>
</template>

<style scoped>
.cold-logo {
  display: block;
  overflow: visible;
  fill: var(--color-cold-night);
}

@media (prefers-reduced-motion: no-preference) {
  .cold-logo__o,
  .cold-logo__d {
    transition: transform 620ms var(--motion-spring);
  }

  .cold-logo__d {
    transition-delay: 60ms;
  }

  a:is(:hover, :focus-visible) .cold-logo__o {
    transform: translateY(20.4px);
  }

  a:is(:hover, :focus-visible) .cold-logo__d {
    transform: translateY(-21.7px);
  }
}
</style>
