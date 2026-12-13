import React, { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Quote, Star, Wrench } from 'lucide-react';
import { getErrorMessage, intelligenceApi, reviewsApi } from '../services/api';
import type { ReviewDetail } from '../types';
import { EmptyState, LoadingSkeleton } from '../components/EmptyState';
import { SentimentBadge, StatusBadge } from '../components/SentimentBadge';
import { useToast } from '../components/ToastProvider';

export const ReviewDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const { showToast } = useToast();
  const [review, setReview] = useState<ReviewDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const loadReview = async () => {
    if (!id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await reviewsApi.getById(id);
      setReview(data);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load review details.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReview();
  }, [id]);

  const handleAnalyzeNow = async () => {
    if (!review) return;
    setRetrying(true);
    try {
      await intelligenceApi.triggerAnalyze({ review_ids: [review.id], sync: true });
      showToast('Review analyzed successfully.', 'success');
      await loadReview();
    } catch (err) {
      showToast(getErrorMessage(err, 'Analysis failed.'), 'error');
    } finally {
      setRetrying(false);
    }
  };

  if (loading) return <LoadingSkeleton rows={6} />;
  if (error || !review) {
    return (
      <EmptyState
        title="Review not found"
        description={error || 'The requested review could not be loaded.'}
        action={
          <Link to="/reviews" className="text-sm font-medium text-indigo-600 hover:underline">
            Back to Reviews
          </Link>
        }
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link
            to="/reviews"
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="h-4 w-4" /> Back
          </Link>
          <div>
            <h1 className="text-xl font-bold text-slate-900">
              Review {review.external_review_id}
            </h1>
            <p className="text-xs text-slate-500">
              {review.business_name} · {review.business_category} · {review.review_date || 'No date'}
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {review.is_mock_analysis && (
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
              Demo / Mock Analysis
            </span>
          )}
          <StatusBadge status={review.processing_status} />
          <SentimentBadge sentiment={review.overall_sentiment} />
          {(review.processing_status === 'pending' || review.processing_status === 'failed') && (
            <button
              onClick={handleAnalyzeNow}
              disabled={retrying}
              className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {retrying ? 'Analyzing...' : 'Run Analysis'}
            </button>
          )}
        </div>
      </div>

      {/* Original Review Card */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <div className="text-sm font-semibold text-slate-900">
            Customer Review {review.reviewer_name ? `by ${review.reviewer_name}` : ''}
          </div>
          <div className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-700">
            <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
            {review.star_rating} / 5
          </div>
        </div>
        <p className="mt-3 text-sm leading-relaxed text-slate-800">{review.review_text}</p>
        {review.processing_error && (
          <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
            <strong>Processing Error:</strong> {review.processing_error}
          </div>
        )}
      </div>

      {/* Level 1: Overall Analysis */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-slate-900">Level 1: Overall Review Analysis</h2>
          {review.overall_sentiment_score !== null && (
            <span className="text-xs text-slate-500">
              Model Confidence Estimate: <strong>{(review.overall_sentiment_score * 100).toFixed(0)}%</strong>
            </span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Customer Experience</div>
            <p className="mt-1 text-sm text-slate-700">{review.customer_experience || '—'}</p>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">AI Analysis</div>
            <p className="mt-1 text-sm text-slate-700">{review.ai_analysis || '—'}</p>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Customer Intent</div>
            <p className="mt-1 text-sm text-slate-700">{review.customer_intent || '—'}</p>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Complaint Category</div>
            <p className="mt-1 text-sm text-slate-700">{review.complaint_category || 'None'}</p>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3 pt-2 border-t border-slate-100">
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-slate-400">Key Topics</div>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {(review.key_topics || []).length === 0 ? (
                <span className="text-xs text-slate-400">None</span>
              ) : (
                review.key_topics.map((t, idx) => (
                  <span key={idx} className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
                    {t}
                  </span>
                ))
              )}
            </div>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-emerald-600">Positive Aspects</div>
            <ul className="mt-1.5 list-disc list-inside text-xs text-slate-700 space-y-1">
              {(review.positive_aspects || []).length === 0 ? (
                <li className="list-none text-slate-400">None identified</li>
              ) : (
                review.positive_aspects.map((p, idx) => <li key={idx}>{p}</li>)
              )}
            </ul>
          </div>
          <div>
            <div className="text-xs font-semibold uppercase tracking-wide text-rose-600">Negative Aspects</div>
            <ul className="mt-1.5 list-disc list-inside text-xs text-slate-700 space-y-1">
              {(review.negative_aspects || []).length === 0 ? (
                <li className="list-none text-slate-400">None identified</li>
              ) : (
                review.negative_aspects.map((n, idx) => <li key={idx}>{n}</li>)
              )}
            </ul>
          </div>
        </div>
      </div>

      {/* Level 2: Attribute-Level Breakdown */}
      <div className="space-y-3">
        <h2 className="text-base font-semibold text-slate-900">
          Level 2: Identified Attributes ({review.attributes.length})
        </h2>
        {review.attributes.length === 0 ? (
          <EmptyState
            title="No specific attributes identified"
            description="No configured or implicit business attributes were mentioned in this review."
          />
        ) : (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {review.attributes.map((attr) => (
              <div key={attr.id} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm space-y-2.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="font-semibold text-slate-900">{attr.attribute_name}</div>
                    <div className="text-xs text-slate-500">
                      {attr.attribute_category || 'General'}
                      {attr.parent_attribute ? ` · Parent: ${attr.parent_attribute}` : ''}
                      {` · Importance: ${attr.attribute_importance}`}
                    </div>
                  </div>
                  <SentimentBadge sentiment={attr.sentiment} />
                </div>

                <p className="text-sm text-slate-700">{attr.customer_feedback}</p>

                {attr.evidence_text && (
                  <div className="flex items-start gap-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-600">
                    <Quote className="h-3.5 w-3.5 text-slate-400 shrink-0 mt-0.5" />
                    <span className="italic">"{attr.evidence_text}"</span>
                  </div>
                )}

                <div className="flex items-center justify-between text-xs text-slate-500 pt-1">
                  <span>Confidence Estimate</span>
                  <span className="font-semibold text-slate-700">
                    {(attr.sentiment_confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className="h-full bg-indigo-500 rounded-full"
                    style={{ width: `${Math.min(100, Math.round(attr.sentiment_confidence * 100))}%` }}
                  />
                </div>

                {attr.recommended_improvement_area && (
                  <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-xs text-amber-900">
                    <Wrench className="h-3.5 w-3.5 text-amber-600 shrink-0 mt-0.5" />
                    <span>{attr.recommended_improvement_area}</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
