<template>
  <div class="mt-12 flex-1">
    <div
      class="flex min-h-[50vh] w-full flex-col items-center justify-center text-center"
    >
      <ReceivedStamp class="mb-10" />
      <h1>{{ confirmationMessage }}</h1>

      <div class="mt-6 flex flex-col gap-2">
        <NuxtLink v-for="link in links" :key="link.to" :to="link.to">
          {{ link.text }}
        </NuxtLink>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useRoute } from "vue-router";
import { useHead, useRobotsRule } from "#imports";
import ReceivedStamp from "@/components/ui/ReceivedStamp.vue";
import { isInternalPath } from "@/utils/internalPath";

useHead({
  title: "Confirmed — CoLD",
});

// This is a one-off workflow result, not a page that belongs in search.
useRobotsRule({ noindex: true, nofollow: true });

interface ConfirmationLink {
  text: string;
  to: string;
}

/** The links come from the URL, so anyone can craft them: allow only paths on this site. */
function isInternalLink(link: unknown): link is ConfirmationLink {
  if (typeof link !== "object" || link === null) return false;
  const { text, to } = link as Partial<Record<keyof ConfirmationLink, unknown>>;
  return (
    typeof text === "string" &&
    text !== "" &&
    typeof to === "string" &&
    isInternalPath(to)
  );
}

const route = useRoute();
const confirmationMessage = String(
  route.query.message || "We have received your submission.",
);

let links: ConfirmationLink[] = [{ text: "Take me back to Home", to: "/" }];
if (route.query.links) {
  try {
    const parsed: unknown = JSON.parse(String(route.query.links));
    if (Array.isArray(parsed)) links = parsed.filter(isInternalLink);
  } catch {
    /* noop */
  }
}
</script>
