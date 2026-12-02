/**
 * Types for the JSON the exporter writes into `public/data/` (brief §5.7 / §6).
 * Filled in during Phase 7a so every metric on the site is typed against the export.
 */

export type PlaceholderExport = {
  /** Phase this file was generated for. */
  phase: string;
};
