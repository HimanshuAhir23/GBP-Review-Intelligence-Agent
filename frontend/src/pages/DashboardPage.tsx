import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  AreaChart,
  Area,
} from 'recharts';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Clock,
  Layers,
  Play,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react';
import { businessesApi, getErrorMessage, intelligenceApi } from '../services/api';
import type { Business, DashboardSummary, TrendPoint } from '../types';
import { EmptyState, LoadingSkeleton } from '../components/EmptyState';
import { SentimentBadge, StatusBadge } from '../components/SentimentBadge';
import { useToast } from '../components/ToastProvider';

const SENTIMENT_COLORS: Record<string, string> = {
  Positive: '#10b981',
  Negative: '#f43f5e',
  Neutral: '#64748b',
  Mixed: '#f59e0b',
};

export const DashboardPage: React.FC = () => {
  const { showToast } = useToast();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [trends, setTrends] = useState<TrendPoint[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [selectedBusiness, setSelectedBusiness] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [analyzing, setAnalyzing] = useState(false);

  const loadData = async (bizId: string) => {
    setLoading(true);
    setError(null);
    try {
      const params = bizId ? { business_id: bizId } : undefined;
      const [sumData, trendData, bizData] = await Promise.all([
        intelligenceApi.getSummary(params),
        intelligenceApi.getTrends(params),
        businessesApi.list({ page_size: 100 }),
      ]);
      setSummary(sumData);
      setTrends(trendData);
      setBusinesses(bizData.results);
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to load dashboard data.'));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(selectedBusiness);
  }, [selectedBusiness]);

  const handleAnalyzePending = async () => {
    setAnalyzing(true);
    try {
      const res = await intelligenceApi.triggerAnalyze({
        business_id: selectedBusiness ? Number(selectedBusiness) : undefined,
        sync: true,
      });
      showToast(`Processed ${res.processed ?? res.queued ?? 0} review(s).`, 'success');
      await loadData(selectedBusiness);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to trigger analysis.'), 'error');
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-56 rounded bg-slate-200 animate-pulse" />
        <LoadingSkeleton rows={5} />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <EmptyState
        title="Unable to load dashboard"
        description={error || 'Backend API did not return summary data.'}
        action={
          <button
            onClick={() => loadData(selectedBusiness)}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Retry
          </button>
        }
      />
    );
  }

  const statCards = [
    { label: 'Total Businesses', value: summary.total_businesses, icon: Building2, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Reviews Analyzed', value: summary.total_reviews_analyzed, icon: CheckCircle2, color: 'text-slate-700 bg-slate-100' },
    { label: 'Positive', value: summary.positive_reviews, icon: ThumbsUp, color: 'text-emerald-600 bg-emerald-50' },
    { label: 'Negative', value: summary.negative_reviews, icon: ThumbsDown, color: 'text-rose-600 bg-rose-50' },
    { label: 'Neutral', value: summary.neutral_reviews, icon: Layers, color: 'text-slate-600 bg-slate-100' },
    { label: 'Mixed', value: summary.mixed_reviews, icon: AlertTriangle, color: 'text-amber-600 bg-amber-50' },
  ];

  return (
    <div className="space-y-6">
      {/* Header & Filter */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Intelligence Dashboard</h1>
          <p className="text-sm text-slate-500">
            Real-time review and attribute sentiment insights from your database.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            value={selectedBusiness}
            onChange={(e) => setSelectedBusiness(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Businesses</option>
            {businesses.map((b) => (
              <option key={b.id} value={String(b.id)}>
                {b.business_name} ({b.business_category})
              </option>
            ))}
          </select>

          {summary.pending_reviews > 0 && (
            <button
              onClick={handleAnalyzePending}
              disabled={analyzing}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Play className="h-4 w-4" />
              {analyzing ? 'Analyzing...' : `Analyze ${summary.pending_reviews} Pending`}
            </button>
          )}
        </div>
      </div>

      {/* Demo Mode Disclosure Banner */}
      {(summary.ai_provider === 'mock' || summary.mock_reviews_count > 0) && (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
          <span>
            <strong>Demo / Mock AI Mode Active:</strong> Provider is set to{' '}
            <code className="rounded bg-amber-100 px-1.5 py-0.5 text-xs">{summary.ai_provider}</code>.{' '}
            {summary.mock_reviews_count > 0 &&
              `${summary.mock_reviews_count} analyzed review(s) were generated using local heuristic demo analysis, not a live LLM.`}
          </span>
        </div>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div key={card.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{card.label}</span>
                <span className={`rounded-lg p-1.5 ${card.color}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-2 text-2xl font-bold text-slate-900">{card.value}</div>
            </div>
          );
        })}
      </div>

      {summary.total_reviews_analyzed === 0 ? (
        <EmptyState
          title="No analyzed reviews yet"
          description="Upload a Google Business Profile Excel sheet to run two-level AI sentiment and attribute analysis."
          action={
            <Link
              to="/import"
              className="inline-flex items-center rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              Go to Excel Import
            </Link>
          }
        />
      ) : (
        <>
          {/* Charts Row */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Overall Sentiment Distribution</h2>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={summary.overall_sentiment_distribution}
                      dataKey="value"
                      nameKey="name"
                      cx="50%"
                      cy="50%"
                      innerRadius={55}
                      outerRadius={88}
                      paddingAngle={3}
                    >
                      {summary.overall_sentiment_distribution.map((entry) => (
                        <Cell key={entry.name} fill={SENTIMENT_COLORS[entry.name] || '#64748b'} />
                      ))}
                    </Pie>
                    <Tooltip />
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Attribute Sentiment Distribution</h2>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={summary.attribute_sentiment_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="value" name="Mentions" radius={[6, 6, 0, 0]}>
                      {summary.attribute_sentiment_distribution.map((entry) => (
                        <Cell key={entry.name} fill={SENTIMENT_COLORS[entry.name] || '#6366f1'} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Trends Chart */}
          {trends.length > 0 && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Sentiment Trend Over Time</h2>
              <div className="mt-4 h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={trends}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fontSize: 12 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Legend />
                    <Area type="monotone" dataKey="Positive" stackId="1" stroke="#10b981" fill="#10b981" fillOpacity={0.6} />
                    <Area type="monotone" dataKey="Mixed" stackId="1" stroke="#f59e0b" fill="#f59e0b" fillOpacity={0.6} />
                    <Area type="monotone" dataKey="Neutral" stackId="1" stroke="#64748b" fill="#64748b" fillOpacity={0.5} />
                    <Area type="monotone" dataKey="Negative" stackId="1" stroke="#f43f5e" fill="#f43f5e" fillOpacity={0.6} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {/* Appreciated vs Problematic Attributes */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Most Appreciated Attributes</h2>
              {summary.most_appreciated_attributes.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">No positive attribute mentions yet.</p>
              ) : (
                <div className="mt-3 divide-y divide-slate-100">
                  {summary.most_appreciated_attributes.map((item) => (
                    <div key={item.attribute_name} className="flex items-center justify-between py-2.5 text-sm">
                      <span className="font-medium text-slate-800">{item.attribute_name}</span>
                      <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                        {item.count} positive
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h2 className="text-sm font-semibold text-slate-900">Most Problematic Attributes</h2>
              {summary.most_problematic_attributes.length === 0 ? (
                <p className="mt-3 text-sm text-slate-500">No negative or mixed attribute mentions yet.</p>
              ) : (
                <div className="mt-3 divide-y divide-slate-100">
                  {summary.most_problematic_attributes.map((item) => (
                    <div key={item.attribute_name} className="flex items-center justify-between py-2.5 text-sm">
                      <span className="font-medium text-slate-800">{item.attribute_name}</span>
                      <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
                        {item.count} issues
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {/* Recent Processing Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Recent Import Batches</h2>
            <Link to="/import" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
              Upload new
            </Link>
          </div>
          {summary.recent_batches.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No import batches recorded yet.</p>
          ) : (
            <div className="mt-3 divide-y divide-slate-100">
              {summary.recent_batches.map((b) => (
                <div key={b.id} className="flex items-center justify-between py-2.5 text-sm">
                  <div className="min-w-0 pr-3">
                    <div className="truncate font-medium text-slate-800">{b.file_name}</div>
                    <div className="flex items-center gap-1.5 text-xs text-slate-500">
                      <Clock className="h-3 w-3" />
                      <span>
                        {b.successful_records}/{b.total_records} succeeded
                      </span>
                    </div>
                  </div>
                  <StatusBadge status={b.status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">Recently Analyzed Reviews</h2>
            <Link to="/reviews" className="text-xs font-medium text-indigo-600 hover:text-indigo-700">
              View all
            </Link>
          </div>
          {summary.recent_reviews.length === 0 ? (
            <p className="mt-3 text-sm text-slate-500">No analyzed reviews yet.</p>
          ) : (
            <div className="mt-3 divide-y divide-slate-100">
              {summary.recent_reviews.map((r) => (
                <Link
                  key={r.id}
                  to={`/reviews/${r.id}`}
                  className="flex items-center justify-between py-2.5 text-sm hover:bg-slate-50 rounded px-1 -mx-1"
                >
                  <div className="min-w-0 pr-3">
                    <div className="font-medium text-slate-800">
                      {r.external_review_id} · {r.business__business_name}
                    </div>
                    <div className="text-xs text-slate-500">
                      {r.business__business_category} · {r.star_rating}★
                    </div>
                  </div>
                  <SentimentBadge sentiment={r.overall_sentiment} />
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
