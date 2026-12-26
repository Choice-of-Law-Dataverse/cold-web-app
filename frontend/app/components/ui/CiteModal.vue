<!-- eslint-disable vue/no-v-html -->
<template>
  <UModal v-model:open="isOpen" title="Cite This Page" :ui="{ content: 'p-6' }">
    <template #content>
      <h2 class="mb-4">Cite This Page</h2>
      <div class="citation">
        <!-- eslint-disable-next-line vue/no-v-html -->
        <p
          class="result-value-small-citation leading-relaxed break-words"
          v-html="citationTextDisplay"
        />
        <Transition name="citation-marks">
          <div v-if="copied" class="citation__marks" aria-hidden="true">
            <span class="citation__mark citation__mark--open">“</span>
            <span class="citation__mark citation__mark--close">”</span>
          </div>
        </Transition>
      </div>
      <div class="mt-2">
        <button
          type="button"
          class="text-cold-purple mb-2 cursor-pointer p-0 text-sm leading-[1.6] font-normal no-underline transition-colors duration-200 hover:text-[color-mix(in_srgb,var(--color-cold-purple)_85%,#000)]"
          :disabled="copying"
          @click="copyToClipboard()"
        >
          <UIcon
            :name="
              copied
                ? 'i-material-symbols:check-circle-outline'
                : 'i-material-symbols:content-copy-outline'
            "
            class="relative top-[1px] inline-block"
          />
          {{ copied ? "Copied" : "Copy to Clipboard" }}
        </button>
      </div>
    </template>
  </UModal>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onBeforeUnmount } from "vue";
import { useRoute } from "vue-router";
import { getEntityConfig } from "@/config/entityRegistry";

const props = defineProps<{
  modelValue?: boolean;
  title?: string;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: boolean];
}>();

const isOpen = computed({
  get: () => props.modelValue,
  set: (v) => emit("update:modelValue", v),
});

const route = useRoute();

const pageTitle = ref("");
const currentURL = ref("");
let titleObserver: MutationObserver | undefined;
const copied = ref(false);
const copying = ref(false);

onMounted(() => {
  pageTitle.value = typeof document !== "undefined" ? document.title || "" : "";
  currentURL.value = typeof window !== "undefined" ? window.location.href : "";

  if (
    typeof window !== "undefined" &&
    typeof MutationObserver !== "undefined"
  ) {
    const titleEl = document.querySelector("title");
    if (titleEl) {
      titleObserver = new MutationObserver(() => {
        pageTitle.value = document.title || "";
      });
      titleObserver.observe(titleEl, {
        subtree: true,
        characterData: true,
        childList: true,
      });
    }
  }
});

onBeforeUnmount(() => {
  if (titleObserver) {
    titleObserver.disconnect();
    titleObserver = undefined;
  }
});

/**
 * Page type named in a citation for the page's first path segment. Entity
 * pages use their registry label; jurisdiction pages are cited as country
 * reports; other pages fall back to the title-cased segment.
 */
function slugToPageType(slug: string): string {
  if (!slug) return "Page";
  if (slug === "jurisdiction") return "Country Report";
  return (
    getEntityConfig(`/${slug}`)?.singularLabel ??
    slug
      .split("-")
      .map((s: string) => s.charAt(0).toUpperCase() + s.slice(1))
      .join(" ")
  );
}

const pageType = computed(() => {
  const segments = route.path.split("/").filter(Boolean);
  return slugToPageType(segments[0] || "");
});

const accessDate = computed(() => {
  const d = new Date();
  const day = d.getDate();
  const month = d.toLocaleString("en-US", { month: "long" });
  const year = d.getFullYear();
  return `${day} ${month} ${year}`;
});

const getTitle = (rawTitle: string, pageType: string): string => {
  const tokens = rawTitle
    .split("—")
    .map((s: string) => s.trim())
    .filter((t: string) => t !== pageType);

  let title = "";
  switch (pageType) {
    case "Question":
      title = `'${tokens[1] ?? ""}'  — ${tokens[0] ?? ""}`;
      break;
    case "Literature":
      title = `'${tokens[0] ?? ""}'`;
      break;
    default:
      title = tokens[0] ?? "";
  }
  return `${title} — ${pageType}`;
};

const citationTextDisplay = computed(() => {
  const rawTitle = (props.title && props.title.trim()) || pageTitle.value || "";
  const title = getTitle(rawTitle, pageType.value);
  const url = currentURL.value;
  return `${title}, <em>Choice of Law Dataverse</em>, &lt;${url}&gt; accessed ${accessDate.value}.`;
});

const citationText = computed(() => {
  const rawTitle = (props.title && props.title.trim()) || pageTitle.value || "";
  const title = getTitle(rawTitle, pageType.value);
  const url = currentURL.value;
  return `${title}, Choice of Law Dataverse, <${url}> accessed ${accessDate.value}.`;
});

async function copyToClipboard() {
  if (copying.value) return;
  copying.value = true;
  const htmlText = citationTextDisplay.value;
  const plainText = citationText.value;

  try {
    if (navigator?.clipboard?.write) {
      const clipboardItem = new ClipboardItem({
        "text/html": new Blob([htmlText], { type: "text/html" }),
        "text/plain": new Blob([plainText], { type: "text/plain" }),
      });
      await navigator.clipboard.write([clipboardItem]);
    } else if (navigator?.clipboard?.writeText) {
      await navigator.clipboard.writeText(plainText);
    } else {
      const ta = document.createElement("textarea");
      ta.value = plainText;
      ta.setAttribute("readonly", "");
      ta.style.position = "absolute";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      document.body.removeChild(ta);
    }
    copied.value = true;
    setTimeout(() => (copied.value = false), 1500);
  } catch {
    // noop
  } finally {
    copying.value = false;
  }
}
</script>

<style scoped>
.citation {
  position: relative;
}

.citation__marks {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.citation__mark {
  position: absolute;
  height: 1.5rem;
  font-size: 3.5rem;
  font-weight: 600;
  line-height: 1;
  color: var(--color-cold-purple);
}

.citation__mark--open {
  top: -0.75rem;
  left: -0.625rem;
}

.citation__mark--close {
  right: -0.625rem;
  bottom: -0.75rem;
}

.citation-marks-leave-active {
  transition: opacity 260ms ease;
}

.citation-marks-leave-to {
  opacity: 0;
}

@media (prefers-reduced-motion: no-preference) {
  .citation__mark {
    animation: citation-mark-in 420ms cubic-bezier(0.3, 1.7, 0.5, 1) both;
  }

  .citation__mark--open {
    --mark-from: translate(-26px, -14px) rotate(-24deg);
  }

  .citation__mark--close {
    --mark-from: translate(26px, 14px) rotate(24deg);
    animation-delay: 70ms;
  }
}

@keyframes citation-mark-in {
  from {
    opacity: 0;
    transform: var(--mark-from);
  }
}
</style>
