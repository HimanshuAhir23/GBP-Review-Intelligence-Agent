import React, { useEffect, useState } from 'react';
import { Edit2, Plus, Sparkles, Trash2 } from 'lucide-react';
import { attributesApi, getErrorMessage } from '../services/api';
import type { AttributeDefinition } from '../types';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { EmptyState, LoadingSkeleton } from '../components/EmptyState';
import { useToast } from '../components/ToastProvider';

export const AttributeConfigPage: React.FC = () => {
  const { showToast } = useToast();
  const [attributes, setAttributes] = useState<AttributeDefinition[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [selectedCategory, setSelectedCategory] = useState('');
  const [loading, setLoading] = useState(true);

  const [editingId, setEditingId] = useState<number | null>(null);
  const [formCategory, setFormCategory] = useState('Restaurant / Hotel');
  const [customCategory, setCustomCategory] = useState('');
  const [attrName, setAttrName] = useState('');
  const [attrCategory, setAttrCategory] = useState('Service');
  const [parentId, setParentId] = useState<string>('');
  const [description, setDescription] = useState('');
  const [isActive, setIsActive] = useState(true);
  const [saving, setSaving] = useState(false);

  const [deleteTarget, setDeleteTarget] = useState<AttributeDefinition | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [attrRes, catRes] = await Promise.all([
        attributesApi.list({
          page_size: 200,
          ...(selectedCategory ? { business_category: selectedCategory } : {}),
        }),
        attributesApi.categories(),
      ]);
      setAttributes(attrRes.results);
      setCategories(catRes);
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to load attributes.'), 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [selectedCategory]);

  const resetForm = () => {
    setEditingId(null);
    setAttrName('');
    setAttrCategory('Service');
    setParentId('');
    setDescription('');
    setIsActive(true);
    setCustomCategory('');
  };

  const startEdit = (attr: AttributeDefinition) => {
    setEditingId(attr.id);
    setFormCategory(attr.business_category);
    setCustomCategory('');
    setAttrName(attr.attribute_name);
    setAttrCategory(attr.attribute_category || 'General');
    setParentId(attr.parent_attribute ? String(attr.parent_attribute) : '');
    setDescription(attr.description || '');
    setIsActive(attr.is_active);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const effectiveCategory = customCategory.trim() || formCategory;
    if (!effectiveCategory || !attrName.trim()) {
      showToast('Business category and attribute name are required.', 'error');
      return;
    }
    setSaving(true);
    try {
      const payload = {
        business_category: effectiveCategory,
        attribute_name: attrName.trim(),
        attribute_category: attrCategory.trim() || 'General',
        parent_attribute: parentId ? Number(parentId) : null,
        description: description.trim(),
        is_active: isActive,
      };
      if (editingId) {
        await attributesApi.update(editingId, payload);
        showToast('Attribute updated.', 'success');
      } else {
        await attributesApi.create({ ...payload, is_system_defined: false });
        showToast('Custom attribute added.', 'success');
      }
      resetForm();
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to save attribute.'), 'error');
    } finally {
      setSaving(false);
    }
  };

  const handleToggleActive = async (attr: AttributeDefinition) => {
    try {
      await attributesApi.update(attr.id, { is_active: !attr.is_active });
      showToast(`${attr.attribute_name} ${!attr.is_active ? 'enabled' : 'disabled'}.`, 'success');
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to update status.'), 'error');
    }
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await attributesApi.remove(deleteTarget.id);
      showToast(`Deleted ${deleteTarget.attribute_name}.`, 'success');
      setDeleteTarget(null);
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to delete attribute.'), 'error');
    }
  };

  const handleSeedDefaults = async () => {
    try {
      const res = await attributesApi.seed();
      showToast(`Seeded defaults (${res.seeded_created} newly created).`, 'success');
      await loadData();
    } catch (err) {
      showToast(getErrorMessage(err, 'Failed to seed attributes.'), 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Attribute Configuration</h1>
          <p className="text-sm text-slate-500">
            Configure category-specific attributes, custom attributes, and parent-child hierarchies used by the AI engine.
          </p>
        </div>

        <button
          onClick={handleSeedDefaults}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
        >
          <Sparkles className="h-4 w-4 text-indigo-600" />
          Seed Default Categories
        </button>
      </div>

      {/* Form Card */}
      <form onSubmit={handleSave} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-900">
            {editingId ? 'Edit Attribute Definition' : 'Add Custom Attribute / Category'}
          </h2>
          {editingId && (
            <button type="button" onClick={resetForm} className="text-xs text-slate-500 hover:underline">
              Cancel edit
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Business Category</label>
            <select
              value={formCategory}
              onChange={(e) => setFormCategory(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            >
              {categories.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Or New Category Name</label>
            <input
              type="text"
              value={customCategory}
              onChange={(e) => setCustomCategory(e.target.value)}
              placeholder="e.g. Salon / Wellness"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Attribute Name *</label>
            <input
              type="text"
              required
              value={attrName}
              onChange={(e) => setAttrName(e.target.value)}
              placeholder="e.g. Packaging Quality"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Attribute Group</label>
            <input
              type="text"
              value={attrCategory}
              onChange={(e) => setAttrCategory(e.target.value)}
              placeholder="Service, Product, Hygiene, Value..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Parent Attribute</label>
            <select
              value={parentId}
              onChange={(e) => setParentId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            >
              <option value="">None (Top-level)</option>
              {attributes
                .filter((a) => a.id !== editingId)
                .map((a) => (
                  <option key={a.id} value={String(a.id)}>
                    {a.attribute_name} ({a.business_category})
                  </option>
                ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Description</label>
            <input
              type="text"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Short guidance for AI detection"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          <label className="inline-flex items-center gap-2 text-sm text-slate-700">
            <input
              type="checkbox"
              checked={isActive}
              onChange={(e) => setIsActive(e.target.checked)}
              className="rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
            />
            Active (included in AI analysis prompts)
          </label>

          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Plus className="h-4 w-4" />
            {saving ? 'Saving...' : editingId ? 'Update Attribute' : 'Add Attribute'}
          </button>
        </div>
      </form>

      {/* Filter & List */}
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-900">
          Configured Attributes ({attributes.length})
        </h2>
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
        >
          <option value="">All Categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
      </div>

      {loading ? (
        <LoadingSkeleton rows={5} />
      ) : attributes.length === 0 ? (
        <EmptyState
          title="No attributes configured"
          description="Click 'Seed Default Categories' or add a custom attribute above."
        />
      ) : (
        <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-sm">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Attribute</th>
                  <th className="px-4 py-3">Business Category</th>
                  <th className="px-4 py-3">Parent</th>
                  <th className="px-4 py-3">Group</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {attributes.map((attr) => (
                  <tr key={attr.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{attr.attribute_name}</div>
                      {attr.description && (
                        <div className="text-xs text-slate-500 max-w-xs truncate">{attr.description}</div>
                      )}
                    </td>
                    <td className="px-4 py-3 text-slate-700">{attr.business_category}</td>
                    <td className="px-4 py-3 text-slate-500">{attr.parent_attribute_name || '—'}</td>
                    <td className="px-4 py-3 text-slate-600">{attr.attribute_category}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                          attr.is_system_defined
                            ? 'bg-slate-100 text-slate-700'
                            : 'bg-indigo-50 text-indigo-700'
                        }`}
                      >
                        {attr.is_system_defined ? 'Default' : 'Custom'}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <button
                        onClick={() => handleToggleActive(attr)}
                        className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                          attr.is_active
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-slate-100 text-slate-500'
                        }`}
                      >
                        {attr.is_active ? 'Active' : 'Disabled'}
                      </button>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-2">
                        <button
                          onClick={() => startEdit(attr)}
                          className="rounded p-1 text-slate-500 hover:bg-slate-100 hover:text-indigo-600"
                          title="Edit"
                        >
                          <Edit2 className="h-4 w-4" />
                        </button>
                        <button
                          onClick={() => setDeleteTarget(attr)}
                          className="rounded p-1 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                          title="Delete"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Attribute Definition"
        message={`Are you sure you want to delete "${deleteTarget?.attribute_name}"?`}
        confirmLabel="Delete"
        danger
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
};
