export type SentimentType = 'Positive' | 'Negative' | 'Neutral' | 'Mixed' | '';
export type ProcessingStatus = 'pending' | 'processing' | 'completed' | 'failed';

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface Business {
  id: number;
  business_name: string;
  brand_name: string;
  business_category: string;
  description: string;
  location: string;
  review_count: number;
  created_at: string;
  updated_at: string;
}

export interface AttributeDefinition {
  id: number;
  business_category: string;
  attribute_name: string;
  parent_attribute: number | null;
  parent_attribute_name: string | null;
  attribute_category: string;
  description: string;
  business: number | null;
  business_name: string | null;
  is_system_defined: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReviewAttributeItem {
  id: number;
  attribute_definition: number | null;
  attribute_name: string;
  parent_attribute: string;
  attribute_category: string;
  sentiment: 'Positive' | 'Negative' | 'Neutral' | 'Mixed';
  sentiment_confidence: number;
  customer_feedback: string;
  evidence_text: string;
  attribute_importance: 'High' | 'Medium' | 'Low';
  recommended_improvement_area: string | null;
  created_at: string;
}

export interface ReviewListItem {
  id: number;
  external_review_id: string;
  business: number;
  business_name: string;
  brand_name: string;
  business_category: string;
  reviewer_name: string;
  review_text: string;
  star_rating: number;
  review_date: string | null;
  overall_sentiment: SentimentType;
  overall_sentiment_score: number | null;
  processing_status: ProcessingStatus;
  is_mock_analysis: boolean;
  processing_date: string | null;
  attribute_count: number;
  created_at: string;
}

export interface ReviewDetail extends ReviewListItem {
  location: string;
  import_batch: number | null;
  raw_source_data: Record<string, unknown>;
  customer_experience: string;
  key_topics: string[];
  positive_aspects: string[];
  negative_aspects: string[];
  customer_intent: string;
  complaint_category: string;
  ai_analysis: string;
  analysis_provider: string;
  processing_error: string;
  attributes: ReviewAttributeItem[];
}

export interface ImportErrorRow {
  row_number: number | null;
  review_id: string;
  error: string;
  error_type: string;
}

export interface ImportBatch {
  id: number;
  file_name: string;
  total_records: number;
  processed_records: number;
  successful_records: number;
  failed_records: number;
  skipped_duplicates: number;
  status: string;
  progress_percent: number;
  error_summary: ImportErrorRow[];
  celery_task_id: string;
  created_at: string;
  completed_at: string | null;
}

export interface ImportPreviewResult {
  file_name: string;
  total_rows: number;
  valid_count: number;
  error_count: number;
  duplicate_count: number;
  preview_rows: Array<{
    row_number: number;
    review_id: string;
    business_name: string;
    brand_name: string;
    business_category: string;
    review_text: string;
    star_rating: number;
    reviewer_name: string;
    review_date: string | null;
  }>;
  errors: ImportErrorRow[];
}

export interface DashboardSummary {
  ai_provider: string;
  mock_reviews_count: number;
  total_businesses: number;
  total_reviews: number;
  total_reviews_analyzed: number;
  pending_reviews: number;
  failed_reviews: number;
  positive_reviews: number;
  negative_reviews: number;
  neutral_reviews: number;
  mixed_reviews: number;
  overall_sentiment_distribution: Array<{ name: string; value: number }>;
  attribute_sentiment_distribution: Array<{ name: string; value: number }>;
  most_appreciated_attributes: Array<{ attribute_name: string; count: number; avg_confidence: number }>;
  most_problematic_attributes: Array<{ attribute_name: string; count: number; avg_confidence: number }>;
  recent_batches: Array<{
    id: number;
    file_name: string;
    status: string;
    total_records: number;
    successful_records: number;
    failed_records: number;
    created_at: string;
    completed_at: string | null;
  }>;
  recent_reviews: Array<{
    id: number;
    external_review_id: string;
    business__business_name: string;
    business__business_category: string;
    star_rating: number;
    overall_sentiment: string;
    is_mock_analysis: boolean;
    processing_date: string | null;
  }>;
}

export interface AttributeIntelligenceItem {
  attribute_name: string;
  parent_attribute: string;
  attribute_category: string;
  total_mentions: number;
  positive: number;
  negative: number;
  neutral: number;
  mixed: number;
  avg_confidence: number;
  positive_rate: number;
  improvement_areas: string[];
}

export interface AttributeIntelligenceResponse {
  attributes: AttributeIntelligenceItem[];
  category_breakdown: Array<{
    business_category: string;
    total_mentions: number;
    positive: number;
    negative: number;
    neutral: number;
    mixed: number;
  }>;
}

export interface TrendPoint {
  date: string;
  Positive: number;
  Negative: number;
  Neutral: number;
  Mixed: number;
  total: number;
}
