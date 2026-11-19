import type { SemanticRelation, WordReview, ReviewMeta } from './semantic-review-types'

export type DataMode = 'real' | 'demo'
export type Page = 'catalog' | 'atlas' | 'analysis' | 'annotations'
export type Label = 'normal' | 'benign_meme' | 'harmful' | 'uncertain'
export type Platform = 'bili' | 'wb' | 'xhs' | 'dy' | 'ks' | 'tieba' | 'zhihu'
export interface Count { name: string; count: number }
export interface Series { date: string; count: number }
export interface Meme {
  id: string; name: string; aliases: string[]; category: string; mechanism: string; period: string;
  original_meaning: string; current_meaning: string; risk_note: string; source_status: string;
  provenance: { file: string; sheet: string; row: number };
  notes?: string[] | string;
  stats: { mentions: number; posts: number; interactions: number; heat_score: number | null; trend_pct: number | null; series: Series[]; platforms: Count[]; data_mode: string; coverage_start: string | null; coverage_end: string | null }
}
export interface GraphNode { id: string; name: string; category: string; value: number; heat_score: number | null; mentions: number; literal_posts?: number | null; original_meaning: string; current_meaning: string; review?: WordReview | null }
export interface Link extends SemanticRelation { weight?: number; weight_interpretation?: string; evidence?: string }
export interface GraphData { nodes: GraphNode[]; links: Link[]; data_mode: string; methodology: string; review_meta?: ReviewMeta | null }
export interface Example { text: string; context: string; platform: string; published_at: string; url: string; kind: 'post' | 'comment'; data_mode: string }
export interface MemeDetail { meme: Meme; examples: Example[]; relations: Link[]; notes?: string[] | string; review?: WordReview | null; review_meta?: ReviewMeta | null }
export interface Catalog { items: Meme[]; total: number; categories: string[]; data_mode: string; notes?: string[] | string }
export interface Overview { data_mode: string; total_mentions: number; total_posts: number; total_comments: number; coverage_start: string | null; coverage_end: string | null; series: Series[]; platforms: Count[]; categories: Count[]; top: { id: string; name: string; count: number }[]; methodology: string }
export interface CatalogWithOverview extends Catalog { overview: Overview }
export interface CrawlerStatus { installed: boolean; ready: boolean; path: string; message: string; jobs?: Job[] }
export interface CrawlerPlanItem { keyword: string; meme_ids: string[]; source_rows: number[]; status: 'pending' | 'covered' | 'review'; reason: string }
export interface CrawlerPlan { platform: 'wb'; source_count: number; unique_keywords: number; items: CrawlerPlanItem[]; limits: { max_posts: number; max_comments: number; request_interval_seconds: number; min_job_gap_seconds: number }; warning: string }
export interface Status { catalog_count: number; real_posts: number; real_comments: number; demo_posts: number; demo_comments: number; llm_configured: boolean; source_workbook: string; crawler: CrawlerStatus }
export interface Config { configured: boolean; base_url: string; model: string; has_key: boolean }
export interface ImportResult { imported_posts: number; imported_comments: number; matched_records: number; skipped: number; warnings: string[] }
export interface Job { id: string; status: string; platform: string; keywords: string; purpose?: 'login' | 'crawl'; collection_mode?: 'pilot' | 'window'; campaign_id?: string; log: string[]; message: string; import_result?: ImportResult }
export interface WindowPlanQuery { keyword: string; meme_ids: string[]; source_rows: number[]; aliases_omitted: string[] }
export interface WindowPlan { start_date: string; end_date: string; time_zone: string; source_count: number; query_count: number; queries: WindowPlanQuery[]; warning: string }
export type WindowCampaignStatus = 'ready' | 'running' | 'budget_paused' | 'visible_results_ended' | 'review' | 'risk_stopped' | 'transport_interrupted'
export interface WindowDateExample { source_id: string; published_at: string; relation: 'before_window' | 'after_window' | 'in_window' }
export interface WindowTransportReview { campaign_id: string; job_id: string; index: number; page: number; error_class: string; reviewed_at: string; authorization: string; prior_request_outcome: string }
export interface WindowQuery { keyword: string; next_page: number; pages_scanned: number; status: 'pending' | 'in_progress' | 'visible_end' | 'repeat_stopped' | 'unusable_response' | 'request_unconfirmed'; observed_posts: number; outside_window: number; unknown_dates: number; aliases_omitted: string[]; earliest_seen_at?: string | null; latest_seen_at?: string | null; date_examples?: WindowDateExample[]; dated_candidates_recorded?: number; candidate_ids_without_date_diagnostics?: number }
export interface WindowTermStatistic { keyword: string; records_with_wordform: number | null; wordform_occurrences: number | null; sample_per_1000: number | null }
export interface WindowReport { id: string; status: WindowCampaignStatus; start_date: string; end_date: string; query_count: number; queried_count: number; observed_posts: number; imported_observed_posts: number; unimported_observed_posts: number; search_pages: number; window_complete: false; first_round_complete: boolean; queries: WindowQuery[]; statistics: { sample_denominator_posts: number; per_term: WindowTermStatistic[]; global_frequency: null; methodology: string }; warning: string; jobs: string[]; last_job_status: string | null; last_job_message?: string | null; returned_candidate_posts?: number; outside_window_candidates_by_query?: number; visible_queries_ended?: number; unconfirmed_pages?: number; transport_reviews?: WindowTransportReview[] }
export interface WindowBatchResult { campaign: WindowReport; job: Job }
export interface Match { meme_id: string; term: string; start: number; end: number; label: Label; meaning: string; evidence: string[]; reason: string }
export interface ReviewedReference { reference_id: string; case_id: string; meme_id: string; source_id: string; url: string; text: string; context: string; reading: string; reason: string; reviewer_kind: string }
export interface ReviewedExamples { enabled: boolean; snapshot_id: string; status: 'ready' | 'empty'; reviewer_kind: string; examples: ReviewedReference[]; methodology: string; prompt_version: string }
export interface Analysis { engine: 'llm' | 'rules'; model: string | null; warning: string | null; overall_label: Label; summary: string; matches: Match[]; request_id: string; reviewed_examples?: ReviewedExamples }
