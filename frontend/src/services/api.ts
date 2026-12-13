import axios from 'axios';
import type {
  AttributeDefinition,
  AttributeIntelligenceResponse,
  Business,
  DashboardSummary,
  ImportBatch,
  ImportPreviewResult,
  PaginatedResponse,
  ReviewDetail,
  ReviewListItem,
  TrendPoint,
} from '../types';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
});

export const getErrorMessage = (err: unknown, fallback = 'Request failed'): string => {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as Record<string, unknown> | undefined;
    if (data?.detail) {
      return typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
    }
    return err.message || fallback;
  }
  return err instanceof Error ? err.message : fallback;
};

export const intelligenceApi = {
  getSummary: async (params?: { business_id?: string; business_category?: string }) => {
    const { data } = await apiClient.get<DashboardSummary>('/intelligence/summary/', { params });
    return data;
  },
  getAttributes: async (params?: { business_id?: string; business_category?: string }) => {
    const { data } = await apiClient.get<AttributeIntelligenceResponse>('/intelligence/attributes/', { params });
    return data;
  },
  getTrends: async (params?: { business_id?: string; business_category?: string }) => {
    const { data } = await apiClient.get<{ trends: TrendPoint[] }>('/intelligence/trends/', { params });
    return data.trends;
  },
  triggerAnalyze: async (payload: { review_ids?: number[]; batch_id?: number; business_id?: number; sync?: boolean }) => {
    const { data } = await apiClient.post('/intelligence/analyze/', payload);
    return data;
  },
};

export const businessesApi = {
  list: async (params?: Record<string, string | number>) => {
    const { data } = await apiClient.get<PaginatedResponse<Business>>('/businesses/', { params });
    return data;
  },
};

export const reviewsApi = {
  list: async (params?: Record<string, string | number>) => {
    const { data } = await apiClient.get<PaginatedResponse<ReviewListItem>>('/reviews/', { params });
    return data;
  },
  getById: async (id: number | string) => {
    const { data } = await apiClient.get<ReviewDetail>(`/reviews/${id}/`);
    return data;
  },
};

export const importsApi = {
  preview: async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    const { data } = await apiClient.post<ImportPreviewResult>('/imports/preview/', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  upload: async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    const { data } = await apiClient.post<ImportBatch>('/reviews/import/', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    });
    return data;
  },
  list: async (params?: Record<string, string | number>) => {
    const { data } = await apiClient.get<PaginatedResponse<ImportBatch>>('/imports/', { params });
    return data;
  },
  getStatus: async (id: number) => {
    const { data } = await apiClient.get<ImportBatch>(`/imports/${id}/status/`);
    return data;
  },
};

export const attributesApi = {
  list: async (params?: Record<string, string | number | boolean>) => {
    const { data } = await apiClient.get<PaginatedResponse<AttributeDefinition>>('/attributes/', { params });
    return data;
  },
  categories: async () => {
    const { data } = await apiClient.get<{ categories: string[] }>('/attributes/categories/');
    return data.categories;
  },
  create: async (payload: Partial<AttributeDefinition>) => {
    const { data } = await apiClient.post<AttributeDefinition>('/attributes/', payload);
    return data;
  },
  update: async (id: number, payload: Partial<AttributeDefinition>) => {
    const { data } = await apiClient.put<AttributeDefinition>(`/attributes/${id}/`, payload);
    return data;
  },
  remove: async (id: number) => {
    await apiClient.delete(`/attributes/${id}/`);
  },
  seed: async () => {
    const { data } = await apiClient.post<{ seeded_created: number }>('/attributes/seed/');
    return data;
  },
};

export const exportsApi = {
  downloadWorkbook: async (
    kind: 'full' | 'reviews' | 'attributes',
    params?: { business_id?: string; business_category?: string; overall_sentiment?: string; date_from?: string; date_to?: string }
  ) => {
    const cleanParams = Object.fromEntries(
      Object.entries(params || {}).filter(([, v]) => v !== undefined && v !== '')
    );
    const response = await apiClient.get(`/exports/${kind}/`, {
      params: cleanParams,
      responseType: 'blob',
    });
    const filenameMap = {
      full: 'gbp_review_intelligence_report.xlsx',
      reviews: 'gbp_review_summary.xlsx',
      attributes: 'gbp_attribute_sentiment.xlsx',
    };
    const url = window.URL.createObjectURL(new Blob([response.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', filenameMap[kind]);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};
