import React, { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { attributesApi, getErrorMessage, intelligenceApi } from '../services/api';
import type { AttributeIntelligenceResponse } from '../types';
import { EmptyState, LoadingSkeleton } from '../components/EmptyState';

export const AttributeIntelligencePage: React.FC = () => {
  const [data, setData] = useState<AttributeIntelligenceResponse | null>(null);
  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    attributesApi.categories().then(setCategories).catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await intelligenceApi.getAttributes(
          selectedCategory ? { business_category: selectedCategory } : undefined
        );
        if (active) setData(res);
      } catch (err) {
        if (active) setError(getErrorMessage(err, 'Failed to load attribute intelligence.'));
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [selectedCategory]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Attribute Intelligence</h1>
          <p className="text-sm text-slate-500">
            Attribute-level sentiment breakdown, frequency, category insights, and improvement priorities.
          </p>
        </div>

        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Business Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : error || !data ? (
        <EmptyState title="Unable to load attribute intelligence" description={error || 'Unknown error'} />
      ) : data.attributes.length === 0 ? (
        <EmptyState
          title="No attribute data yet"
          description="Analyze imported reviews to see attribute-level sentiment distributions and improvement areas."
        />
      ) : (
        <>
          {/* Stacked Bar Chart */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-semibold text-slate-900">
              Top Mentioned Attributes by Sentiment
            </h2>
            <div className="mt-4 h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.attributes.slice(0, 12)}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="attribute_name" tick={{ fontSize: 11 }} interval={0} angle={-15} textAnchor="end" height={55} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="positive" stackId="a" name="Positive" fill="#10b981" />
                  <Bar dataKey="mixed" stackId="a" name="Mixed" fill="#f59e0b" />
                  <Bar dataKey="neutral" stackId="a" name="Neutral" fill="#64748b" />
                  <Bar dataKey="negative" stackId="a" name="Negative" fill="#f43f5e" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Category-wise Insights */}
          {data.category_breakdown.length > 0 && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {data.category_breakdown.map((cat) => (
                <div key={cat.business_category} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="text-sm font-semibold text-slate-900">{cat.business_category}</div>
                  <div className="mt-1 text-xs text-slate-500">{cat.total_mentions} total attribute mentions</div>
                  <div className="mt-3 flex flex-wrap gap-2 text-xs">
                    <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700">
                      +{cat.positive}
                    </span>
                    <span className="rounded bg-rose-50 px-2 py-0.5 font-medium text-rose-700">
                      -{cat.negative}
                    </span>
                    <span className="rounded bg-amber-50 px-2 py-0.5 font-medium text-amber-700">
                      Mixed: {cat.mixed}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Detailed Attribute Table */}
          <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
            <div className="overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-200 text-sm">
                <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                  <tr>
                    <th className="px-4 py-3">Attribute</th>
                    <th className="px-4 py-3">Mentions</th>
                    <th className="px-4 py-3">Positive</th>
                    <th className="px-4 py-3">Negative</th>
                    <th className="px-4 py-3">Positive %</th>
                    <th className="px-4 py-3">Avg Conf.</th>
                    <th className="px-4 py-3">Recommended Improvement Areas</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.attributes.map((attr) => (
                    <tr key={attr.attribute_name} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="font-semibold text-slate-900">{attr.attribute_name}</div>
                        <div className="text-xs text-slate-500">
                          {attr.attribute_category}
                          {attr.parent_attribute ? ` · Parent: ${attr.parent_attribute}` : ''}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-medium">{attr.total_mentions}</td>
                      <td className="px-4 py-3 text-emerald-700 font-medium">{attr.positive}</td>
                      <td className="px-4 py-3 text-rose-700 font-medium">{attr.negative}</td>
                      <td className="px-4 py-3">{attr.positive_rate}%</td>
                      <td className="px-4 py-3">{(attr.avg_confidence * 100).toFixed(0)}%</td>
                      <td className="px-4 py-3 text-xs text-slate-600 max-w-md">
                        {attr.improvement_areas.length === 0 ? (
                          <span className="text-slate-400">No issues flagged</span>
                        ) : (
                          <ul className="list-disc list-inside space-y-0.5">
                            {attr.improvement_areas.map((imp, idx) => (
                              <li key={idx}>{imp}</li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
