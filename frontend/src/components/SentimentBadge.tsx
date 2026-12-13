import React from 'react';

const SENTIMENT_STYLES: Record<string, string> = {
  Positive: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Negative: 'bg-rose-50 text-rose-700 border-rose-200',
  Neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  Mixed: 'bg-amber-50 text-amber-700 border-amber-200',
};

export const SentimentBadge: React.FC<{ sentiment?: string | null }> = ({ sentiment }) => {
  if (!sentiment) {
    return (
      <span className="inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-500">
        Pending
      </span>
    );
  }
  const style = SENTIMENT_STYLES[sentiment] || SENTIMENT_STYLES.Neutral;
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${style}`}>
      {sentiment}
    </span>
  );
};

const STATUS_STYLES: Record<string, string> = {
  completed: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  completed_with_errors: 'bg-amber-50 text-amber-700 border-amber-200',
  processing: 'bg-blue-50 text-blue-700 border-blue-200',
  pending: 'bg-slate-100 text-slate-700 border-slate-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
};

export const StatusBadge: React.FC<{ status: string }> = ({ status }) => {
  const style = STATUS_STYLES[status] || STATUS_STYLES.pending;
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${style}`}>
      {status.replace(/_/g, ' ')}
    </span>
  );
};
