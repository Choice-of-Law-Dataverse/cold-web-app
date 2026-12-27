import { RELATION_RENDERERS } from "@/config/entityRegistry";
import type { components } from "@/types/api-schema";

/** Test data: the relations of a record that is linked to nothing. */
export const NO_RELATIONS = Object.fromEntries(
  Object.keys(RELATION_RENDERERS).map((key) => [key, []]),
) as unknown as components["schemas"]["EntityRelations"];
