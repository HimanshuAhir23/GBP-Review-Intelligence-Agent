import React, { useEffect, useState } from 'react';
import { Download, FileSpreadsheet, Layers } from 'lucide-react';
import { attributesApi, businessesApi, exportsApi, getErrorMessage } from '../services/api';
import type { Business } from '../types';
import { useToast } from '../components/ToastProvider';

export const ExportsPage: React.FC = () => {
  const { showToast } = useToast();
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [businessId, setBusinessId] = useState('');
  const [category, setCategory] = useState('');
  const [sentiment, setSentiment] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [downloading, setDownloading] = useState<string | null>(null);

  useEffect(() => {
    businessesApi.list({ page_size: 100 }).then((d) => setBusinesses(d.results)).catch(() => {});
    attributesApi.categories().then(setCategories).catch(() => {});
  }, []);

  const handleDownload = async (kind: 'full' | 'reviews' | 'attributes') => {
    setDownloading(kind);
    try {
      await exportsApi.downloadWorkbook(kind, {
        business_id: businessId,
        business_category: category,
        overall_sentiment: sentiment,
        date_from: dateFrom,
        date_to: dateTo,
      });
      showToast('Excel report downloaded.', 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to export Excel report.'), 'error');
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Exports</h1>
        <p className="text-sm text-slate-500">
          Download formatted Excel workbooks containing Review Summary and Attribute-Level Sentiment sheets.
        </p>
      </div>

      {/* Optional Filters */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <h2 className="text-sm font-semibold text-slate-900">Export Filters (Optional)</h2>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <select
            value={businessId}
            onChange={(e) => setBusinessId(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Businesses</option>
            {businesses.map((b) => (
              <option key={b.id} value={String(b.id)}>
                {b.business_name}
              </option>
            ))}
          </select>

          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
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
            onChange={(e) => setSentiment(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Sentiments</option>
            <option value="Positive">Positive</option>
            <option value="Negative">Negative</option>
            <option value="Neutral">Neutral</option>
            <option value="Mixed">Mixed</option>
          </select>

          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />

          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
      </div>

      {/* Export Cards */}
      <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
        <div className="rounded-xl border-2 border-indigo-200 bg-white p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="inline-flex rounded-lg bg-indigo-50 p-2.5 text-indigo-600">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-900">Full Two-Sheet Report</h3>
            <p className="mt-1 text-xs text-slate-500">
              Primary enterprise workbook containing both <strong>Review Summary</strong> (13 columns) and{' '}
              <strong>Attribute-Level Sentiment</strong> (11 columns).
            </p>
          </div>
          <button
            onClick={() => handleDownload('full')}
            disabled={downloading !== null}
            className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloading === 'full' ? 'Generating...' : 'Download Full Excel'}
          </button>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="inline-flex rounded-lg bg-slate-100 p-2.5 text-slate-700">
              <FileSpreadsheet className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-900">Review Summary Only</h3>
            <p className="mt-1 text-xs text-slate-500">
              Downloads Sheet 1 with review-level overall sentiment, topics, aspects, intent, and AI analysis.
            </p>
          </div>
          <button
            onClick={() => handleDownload('reviews')}
            disabled={downloading !== null}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloading === 'reviews' ? 'Generating...' : 'Download Review Summary'}
          </button>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between space-y-4">
          <div>
            <div className="inline-flex rounded-lg bg-slate-100 p-2.5 text-slate-700">
              <Layers className="h-5 w-5" />
            </div>
            <h3 className="mt-3 text-base font-semibold text-slate-900">Attribute Analysis Only</h3>
            <p className="mt-1 text-xs text-slate-500">
              Downloads Sheet 2 with one row per detected attribute, confidence scores, evidence quotes, and improvement areas.
            </p>
          </div>
          <button
            onClick={() => handleDownload('attributes')}
            disabled={downloading !== null}
            className="inline-flex items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <Download className="h-4 w-4" />
            {downloading === 'attributes' ? 'Generating...' : 'Download Attribute Sheet'}
          </button>
        </div>
      </div>
    </div>
  );
};
