/**
 * Shared UI component types
 */

/** A related record, or a part of one, as a link */
export interface RelatedItem {
  id: string;
  title: string;
  badge?: {
    label: string;
    color: string;
  };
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
  /** Alpha-3 code of the country whose flag leads the row */
  flag?: string;
}

/** A short labelled value of a record */
export interface RecordFact {
  key: string;
  label: string;
  value: string;
  tooltip?: string;
}
