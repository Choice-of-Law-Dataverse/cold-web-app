<template>
  <component :is="ownContent" v-if="ownContent" :data="data" />
  <EntityContent v-else :base-path="basePath" :data="data" />
</template>

<script setup lang="ts">
import { computed, type Component } from "vue";
import EntityContent from "@/components/entity/EntityContent.vue";
import CourtDecisionContent from "@/components/entity/content/CourtDecisionContent.vue";
import JurisdictionContent from "@/components/entity/content/JurisdictionContent.vue";
import LiteratureContent from "@/components/entity/content/LiteratureContent.vue";
import QuestionContent from "@/components/entity/content/QuestionContent.vue";
import type { ProcessedEntity } from "@/config/entityRegistry";

/** Records that show more than the fields the registry places. */
const OWN_CONTENT: Record<string, Component> = {
  "/court-decision": CourtDecisionContent,
  "/jurisdiction": JurisdictionContent,
  "/literature": LiteratureContent,
  "/question": QuestionContent,
};

/** What a record shows, on its page and in the side panel alike. */
const props = defineProps<{
  data: ProcessedEntity;
  basePath: string;
}>();

const ownContent = computed(() => OWN_CONTENT[props.basePath]);
</script>
