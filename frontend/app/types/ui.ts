/**
 * Shared UI component types
 */

/** Item structure for RelatedItemsList */
export interface RelatedItem {
  id: string;
  title: string;
  badge?: {
    label: string;
    color: string;
  };
}

/** Empty value behavior configuration */
export interface EmptyValueBehavior {
  action: "hide" | "display";
  fallback?: string;
}

/** A related record as a list row */
export interface RecordRow {
  id: string;
  title: string;
  /** Second line, such as an author or affiliation */
  detail?: string;
  /** Short fact on the right, such as an answer or a date */
  note?: string;
  badge?: string;
}
