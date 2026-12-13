import React, { useEffect, useState } from 'react';
import { AlertCircle, CheckCircle2, FileSpreadsheet, Play, RefreshCw, UploadCloud } from 'lucide-react';
import { getErrorMessage, importsApi, intelligenceApi } from '../services/api';
import type { ImportBatch, ImportPreviewResult } from '../types';
import { StatusBadge } from '../components/SentimentBadge';
import { useToast } from '../components/ToastProvider';

export const ExcelImportPage: React.FC = () => {
  const { showToast } = useToast();
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [preview, setPreview] = useState<ImportPreviewResult | null>(null);
  const [previewing, setPreviewing] = useState(false);
  const [importing, setImporting] = useState(false);
  const [activeBatch, setActiveBatch] = useState<ImportBatch | null>(null);
  const [batches, setBatches] = useState<ImportBatch[]>([]);

  const loadBatches = async () => {
    try {
      const data = await importsApi.list({ page_size: 10 });
      setBatches(data.results);
    } catch {
      // handled gracefully
    }
  };

  useEffect(() => {
    loadBatches();
  }, []);

  // Poll active batch progress while pending/processing
  useEffect(() => {
    if (!activeBatch || !['pending', 'processing'].includes(activeBatch.status)) return;
    const timer = setInterval(async () => {
      try {
        const updated = await importsApi.getStatus(activeBatch.id);
        setActiveBatch(updated);
        if (!['pending', 'processing'].includes(updated.status)) {
          loadBatches();
        }
      } catch {
        // stop silently on transient error
      }
    }, 2500);
    return () => clearInterval(timer);
  }, [activeBatch]);

  const handleFileChosen = async (file: File) => {
    setSelectedFile(file);
    setPreview(null);
    setPreviewing(true);
    try {
      const res = await importsApi.preview(file);
      setPreview(res);
    } catch (err) {
      showToast(getErrorMessage(err, 'Excel validation failed.'), 'error');
      setSelectedFile(null);
    } finally {
      setPreviewing(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!selectedFile) return;
    setImporting(true);
    try {
      const batch = await importsApi.upload(selectedFile);
      setActiveBatch(batch);
      showToast(`Import batch #${batch.id} created.`, 'success');
      setSelectedFile(null);
      setPreview(null);
      await loadBatches();
    } catch (err) {
      showToast(getErrorMessage(err, 'Import failed.'), 'error');
    } finally {
      setImporting(false);
    }
  };

  const handleProcessSync = async (batchId: number) => {
    try {
      await intelligenceApi.triggerAnalyze({ batch_id: batchId, sync: true });
      const updated = await importsApi.getStatus(batchId);
      setActiveBatch(updated);
      await loadBatches();
      showToast(`Batch #${batchId} analysis completed.`, 'success');
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to process batch.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Excel Import</h1>
        <p className="text-sm text-slate-500">
          Upload <code className="rounded bg-slate-100 px-1">.xlsx</code> or{' '}
          <code className="rounded bg-slate-100 px-1">.xls</code> review files, preview row-level validation, and track background AI processing.
        </p>
      </div>

      {/* Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragActive(false);
          const f = e.dataTransfer.files?.[0];
          if (f) handleFileChosen(f);
        }}
        className={`flex flex-col items-center justify-center rounded-xl border-2 border-dashed p-8 text-center transition-colors ${
          dragActive ? 'border-indigo-500 bg-indigo-50/50' : 'border-slate-300 bg-white'
        }`}
      >
        <div className="rounded-full bg-indigo-50 p-3 text-indigo-600">
          <UploadCloud className="h-7 w-7" />
        </div>
        <h2 className="mt-3 text-sm font-semibold text-slate-900">
          Drag and drop your Excel file here
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Required columns: Review ID, Business Name, Business Category, Review Text, Star Rating
        </p>
        <label className="mt-4 cursor-pointer rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700">
          Select Excel File
          <input
            type="file"
            accept=".xlsx,.xls"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) handleFileChosen(f);
            }}
          />
        </label>
        {previewing && <p className="mt-3 text-xs text-indigo-600">Validating and parsing Excel rows...</p>}
      </div>

      {/* Preview & Validation Summary */}
      {preview && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              <FileSpreadsheet className="h-5 w-5 text-indigo-600" />
              <div>
                <div className="text-sm font-semibold text-slate-900">{preview.file_name}</div>
                <div className="text-xs text-slate-500">
                  Total: {preview.total_rows} · Valid: {preview.valid_count} · Errors/Skipped: {preview.error_count}
                </div>
              </div>
            </div>

            <button
              onClick={handleConfirmImport}
              disabled={importing || preview.valid_count === 0}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-700 disabled:opacity-50"
            >
              <CheckCircle2 className="h-4 w-4" />
              {importing ? 'Importing...' : `Confirm & Import ${preview.valid_count} Valid Row(s)`}
            </button>
          </div>

          {preview.errors.length > 0 && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
              <div className="font-semibold flex items-center gap-1.5">
                <AlertCircle className="h-4 w-4 text-amber-600" />
                Row-Level Validation Warnings ({preview.errors.length})
              </div>
              <ul className="max-h-32 overflow-y-auto space-y-0.5 pl-5 list-disc">
                {preview.errors.map((err, idx) => (
                  <li key={idx}>
                    Row {err.row_number ?? '?'} ({err.review_id || 'no ID'}): {err.error}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {preview.preview_rows.length > 0 && (
            <div className="overflow-x-auto max-h-64 border border-slate-200 rounded-lg">
              <table className="min-w-full divide-y divide-slate-200 text-xs">
                <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                  <tr>
                    <th className="px-3 py-2">Row</th>
                    <th className="px-3 py-2">Review ID</th>
                    <th className="px-3 py-2">Business</th>
                    <th className="px-3 py-2">Category</th>
                    <th className="px-3 py-2">Rating</th>
                    <th className="px-3 py-2">Review Text</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {preview.preview_rows.map((r) => (
                    <tr key={r.row_number}>
                      <td className="px-3 py-2 text-slate-500">{r.row_number}</td>
                      <td className="px-3 py-2 font-medium text-slate-800">{r.review_id}</td>
                      <td className="px-3 py-2">{r.business_name}</td>
                      <td className="px-3 py-2">{r.business_category}</td>
                      <td className="px-3 py-2">{r.star_rating}★</td>
                      <td className="max-w-sm truncate px-3 py-2 text-slate-600">{r.review_text}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {/* Active Batch Progress */}
      {activeBatch && (
        <div className="rounded-xl border border-indigo-200 bg-white p-5 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-900">
                Batch #{activeBatch.id}: {activeBatch.file_name}
              </h3>
              <p className="text-xs text-slate-500">
                Processed {activeBatch.processed_records} / {activeBatch.total_records} · Success:{' '}
                {activeBatch.successful_records} · Failed/Skipped: {activeBatch.failed_records}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatusBadge status={activeBatch.status} />
              {activeBatch.status === 'pending' && (
                <button
                  onClick={() => handleProcessSync(activeBatch.id)}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                >
                  <Play className="h-3.5 w-3.5" /> Process Now
                </button>
              )}
            </div>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full bg-indigo-600 transition-all duration-300"
              style={{ width: `${activeBatch.progress_percent}%` }}
            />
          </div>
        </div>
      )}

      {/* Recent Import History */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">Import History</h2>
          <button
            onClick={loadBatches}
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 hover:text-slate-900"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>
        {batches.length === 0 ? (
          <p className="text-sm text-slate-500">No imports yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50 text-left font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Batch</th>
                  <th className="px-3 py-2">File</th>
                  <th className="px-3 py-2">Total</th>
                  <th className="px-3 py-2">Success</th>
                  <th className="px-3 py-2">Failed/Skipped</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td className="px-3 py-2 font-medium">#{b.id}</td>
                    <td className="px-3 py-2">{b.file_name}</td>
                    <td className="px-3 py-2">{b.total_records}</td>
                    <td className="px-3 py-2 text-emerald-700 font-medium">{b.successful_records}</td>
                    <td className="px-3 py-2 text-rose-700">{b.failed_records}</td>
                    <td className="px-3 py-2">
                      <StatusBadge status={b.status} />
                    </td>
                    <td className="px-3 py-2">
                      {b.status === 'pending' && (
                        <button
                          onClick={() => handleProcessSync(b.id)}
                          className="text-indigo-600 hover:underline font-medium"
                        >
                          Run Sync
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
