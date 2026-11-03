/** Read-only overlay; independent of the original Catalog and Link types. */
export type ReviewSupportStatus = 'saved_context_support' | 'catalog_only' | 'unresolved' | 'external_evidence_support'
export interface SavedContext {
  source_id: string
  url?: string | null
  excerpt?: string | null
  published_at?: string | null
  published_date_shanghai?: string | null
  published_precision?: string | null
  sample_source?: string | null
  frozen_body_sha256?: string | null
  frozen_body_chars?: number | null
  excerpt_start?: number | null
  excerpt_end?: number | null
  excerpt_is_full_frozen_body?: boolean | null
}
export interface ExternalEvidence {
  url?: string | null
  title?: string | null
  excerpt?: string | null
  supported_claim?: string | null
  not_supported?: string | null
}
export interface WordSense { key: string; meaning: string; usage_function?: string | null }
export interface ProposedCorrection { field: string; proposal: string; reason?: string | null }
export interface EvidenceReview {
  source_id: string
  reading?: string | null
  reason?: string | null
  supports_sense_keys?: string[] | null
  context?: SavedContext | null
}
export interface WordReview {
  id: string
  reading_summary?: string | null
  senses?: WordSense[] | null
  boundary_notes?: string[] | null
  proposed_corrections?: ProposedCorrection[] | null
  evidence_reviews?: EvidenceReview[] | null
  support_status?: ReviewSupportStatus | null
  external_evidence?: ExternalEvidence[] | null
  /** Optional overview count is not proof and never fabricates detailed records. */
  evidence_count?: number | null
}
export type SemanticRelationType = 'duplicate_entry' | 'lexical_variant' | 'shared_referent' | 'near_meaning' | 'contextual_contrast' | 'derived_expression' | 'shared_origin' | 'paired_quotation' | 'construction_extension' | 'evaluative_application'
export interface ReviewMeta {
  status: 'ready' | 'unavailable' | 'invalid' | 'real_only'
  message?: string
  reviewer_kind?: string
  definition_count?: number
  accepted_relations?: number
  structural_relations?: number
  semantic_relations?: number
  isolated_nodes?: number
  relation_decisions?: Partial<Record<RelationStatus, number>>
  source_snapshot?: {
    start_date: string
    end_date: string
    time_zone: string
    sample_posts: number
    source_bundle_sha256?: string
  } | null
}
export interface WordReviewResponse { review: WordReview | null; review_meta: ReviewMeta }
export type RelationConfidence = 'high' | 'medium' | 'low'
export type RelationStatus = 'accepted' | 'candidate' | 'pending' | 'rejected' | 'downgraded'
/** Original catalog values are displayed as quotations, not verified semantic facts. */
export type CatalogJsonValue = string | number | boolean | null | CatalogJsonValue[] | { [key: string]: CatalogJsonValue }
export interface CatalogEvidence {
  definition_id: string
  quoted_fields: Record<string, CatalogJsonValue>
}
export interface SemanticRelation {
  id?: string
  source: string
  target: string
  type: SemanticRelationType
  claim: string
  rationale: string
  source_sense?: string | null
  target_sense?: string | null
  source_sense_label?: string | null
  target_sense_label?: string | null
  counterexample_or_limit: string
  /** Qualitative AI judgment, never a probability or measured accuracy. */
  confidence: RelationConfidence
  status: RelationStatus
  cross_review?: { reviewer: string; decision: string; reason: string } | null
  /** Not the old Link.evidence string; integration must adapt explicitly. */
  evidence_details?: SavedContext[] | null
  catalog_evidence?: CatalogEvidence[] | null
  external_evidence?: ExternalEvidence[] | null
}
