import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Search, Star } from 'lucide-react';
import { attributesApi, getErrorMessage, reviewsApi } from '../services/api';
import type { ReviewListItem } from '../types';
import { EmptyState, LoadingSkeleton } from '../components/EmptyState';
import { SentimentBadge, StatusBadge } from '../components/SentimentBadge';

export const ReviewsPage: React.FC = () => {
  const [reviews, setReviews] = useState<ReviewListItem[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [sentiment, setSentiment] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [category, setCategory] = useState('');
  const [categories, setCategories] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    attributesApi.categories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    const fetchReviews = async () => {
      setLoading(true);
      setError(null);
      try {
        const params: Record<string, string | number> = { page };
        if (search.trim()) params.search = search.trim();
        if (sentiment) params.overall_sentiment = sentiment;
        if (statusFilter) params.processing_status = statusFilter;
        if (category) params.business_category = category;
        const data = await reviewsApi.list(params);
        if (active) {
          setReviews(data.results);
          setCount(data.count);
        }
      } catch (err) {
        if (active) setError(getErrorMessage(err, 'Failed to load reviews.'));
      } finally {
        if (active) setLoading(false);
      }
    };
    fetchReviews();
    return () => {
      active = false;
    };
  }, [page, search, sentiment, statusFilter, category]);

  const totalPages = Math.max(1, Math.ceil(count / 20));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Reviews</h1>
        <p className="text-sm text-slate-500">
          Browse imported Google Business Profile reviews, sentiment classifications, and processing status.
        </p>
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
            placeholder="Search ID, business, or text..."
            className="w-full rounded-lg border border-slate-300 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <select
          value={category}
          onChange={(e) => {
            setPage(1);
            setCategory(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select
          value={sentiment}
          onChange={(e) => {
            setPage(1);
            setSentiment(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Sentiments</option>
          <option value="Positive">Positive</option>
          <option value="Negative">Negative</option>
          <option value="Neutral">Neutral</option>
          <option value="Mixed">Mixed</option>
        </select>

        <select
          value={statusFilter}
          onChange={(e) => {
            setPage(1);
            setStatusFilter(e.target.value);
          }}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Statuses</option>
          <option value="completed">Completed</option>
          <option value="pending">Pending</option>
          <option value="processing">Processing</option>
          <option value="failed">Failed</option>
        </select>
      </div>

      {/* Table */}
      {loading ? (
        <LoadingSkeleton rows={6} />
      ) : error ? (
        <EmptyState title="Failed to load reviews" description={error} />
      ) : reviews.length === 0 ? (
        <EmptyState
          title="No reviews found"
          description="Try adjusting your search/filter criteria or import a new Excel file."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Review ID</th>
                  <th className="px-4 py-3">Business</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Rating</th>
                  <th className="px-4 py-3">Review Text</th>
                  <th className="px-4 py-3">Sentiment</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Date</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {reviews.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50/80">
                    <td className="whitespace-nowrap px-4 py-3 font-medium text-indigo-600">
                      <Link to={`/reviews/${r.id}`} className="hover:underline">
                        {r.external_review_id}
                      </Link>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 font-medium text-slate-800">
                      {r.business_name}
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-600">{r.business_category}</td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <span className="inline-flex items-center gap-1 font-medium text-slate-800">
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                        {r.star_rating}
                      </span>
                    </td>
                    <td className="max-w-xs truncate px-4 py-3 text-slate-600" title={r.review_text}>
                      <Link to={`/reviews/${r.id}`} className="hover:text-slate-900">
                        {r.review_text}
                      </Link>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <SentimentBadge sentiment={r.overall_sentiment} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3">
                      <StatusBadge status={r.processing_status} />
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-500">
                      {r.review_date || '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-600">
            <span>
              Showing page <strong>{page}</strong> of <strong>{totalPages}</strong> ({count} total reviews)
            </span>
            <div className="flex items-center gap-2">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 hover:bg-slate-100 disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <button
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 hover:bg-slate-100 disabled:opacity-50"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
