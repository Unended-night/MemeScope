export type AnnualScope = 'all' | 'campaign'
export interface AnnualCohort { scope: AnnualScope; available: boolean; all_sample_posts: number; current_campaign_posts: number; other_real_posts: number }
export interface AnnualMonth { month: string; start_date: string; end_date: string; days: number; sample_posts: number | null; current_campaign_posts: number; other_real_posts: number }
export interface AnnualMonthly { month: string; sample_posts: number; matched_posts: number | null; occurrences: number | null; per_1000: number | null }
export interface AnnualExample { source_id: string; text: string; text_truncated: boolean; url: string; published_date_shanghai: string; published_at: string | null; published_precision: string; query: string; current_campaign: boolean }
export interface AnnualMonthlyExamples {
  generated_at: string; time_zone: 'Asia/Shanghai'; data_mode: 'real'; platform: 'wb'; cohort: AnnualCohort;
  meme_id: string; name: string; source_row: number | null; month: string; start_date: string; end_date: string;
  sample_posts: number; matched_posts: number | null; occurrences: number | null; per_1000: number | null;
  current_campaign_posts: number; other_real_posts: number; limit: 10;
  examples: (AnnualExample & { body_truncated: boolean | null })[]; warning: string | null; methodology: string;
}
export interface AnnualItem {
  id: string; name: string; aliases: string[]; provenance: { file: string; sheet: string; row: number }; original_meaning: string; current_meaning: string;
  matched_posts: number | null; occurrences: number | null; per_1000: number | null; monthly: AnnualMonthly[];
  daily_posts: (number | null)[]; daily_occurrences: (number | null)[]; examples: AnnualExample[];
}
export interface AnnualCoverageCell { month: string; status: 'pending' | 'partial' | 'blocked' | 'visible_end'; visible_end: boolean; pages: number; tasks: number; requested: boolean }
export interface AnnualSamplingQuality {
  days_without_samples: number; days_with_1_to_5_posts: number;
  month_slice_end_sample_posts: number; month_slice_end_sample_share: number | null;
  // Shares are fractions in [0, 1]; an unsampled end day retains null, not a platform zero.
  month_slice_ends: { month: string; end_date: string; sample_posts: number | null; share_of_month: number | null }[];
  items_with_literal_evidence: number;
}
export interface AnnualReport {
  start_date: string; end_date: string; time_zone: string; days: number; data_mode: 'real'; platform: 'wb'; catalog_count: number; unique_names: number; query_plan_available: boolean;
  cohort: AnnualCohort;
  generated_at: string; data_revision?: string | null; dates: string[]; daily_sample_posts: (number | null)[]; months: AnnualMonth[];
  summary: { sample_posts: number; matched_posts: number; occurrences: number; current_campaign_posts: number; other_real_posts: number; days_with_samples: number; months_with_samples: number; requested_keyword_months: number; visible_end_keyword_months: number; keyword_months: number; excluded: Record<string, number>; sampling_quality?: AnnualSamplingQuality };
  campaign: { campaign_id: string | null; status: string; updated_at: string | null; request_count: number; task_count: number; query_count: number | null; window_complete: false };
  coverage: { keyword: string; meme_ids: string[]; months: AnnualCoverageCell[] }[]; items: AnnualItem[]; warning: string | null; methodology: string;
}
