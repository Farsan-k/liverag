import axios, { AxiosError } from 'axios';
import { ENV } from '@/config/env';
import { readJSON } from '@/utils/storage';

export type ApiErrorKind = 'network' | 'timeout' | 'http' | 'unknown';

export class ApiError extends Error {
  kind: ApiErrorKind;
  status?: number;
  constructor(message: string, kind: ApiErrorKind, status?: number) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = status;
  }
}

/** The base URL can be overridden at runtime from Settings (stored in this browser). */
export function getApiBaseUrl(): string {
  const override = readJSON<{ apiBaseUrl?: string }>('settings', {}).apiBaseUrl?.trim();
  return (override || ENV.apiBaseUrl).replace(/\/+$/, '');
}

function describeDetail(detail: unknown): string | undefined {
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((d) => {
        if (d && typeof d === 'object' && 'msg' in d) {
          const loc = Array.isArray((d as { loc?: unknown[] }).loc) ? (d as { loc: unknown[] }).loc.slice(1).join('.') : '';
          return `${loc ? loc + ': ' : ''}${String((d as { msg: unknown }).msg)}`;
        }
        return JSON.stringify(d);
      })
      .join('; ');
  }
  return undefined;
}

export function toApiError(err: unknown): ApiError {
  if (err instanceof ApiError) return err;
  if (axios.isAxiosError(err)) {
    const e = err as AxiosError<{ detail?: unknown; message?: string }>;
    if (e.code === 'ECONNABORTED') return new ApiError('The request took too long. The backend may still be working – try again shortly.', 'timeout');
    if (!e.response) return new ApiError(`Cannot reach the backend at ${getApiBaseUrl()}. Check that it is running and that CORS allows this origin.`, 'network');
    const status = e.response.status;
    const detail = describeDetail(e.response.data?.detail) ?? e.response.data?.message;
    return new ApiError(detail ?? `The backend returned an error (HTTP ${status}).`, 'http', status);
  }
  return new ApiError(err instanceof Error ? err.message : 'Something went wrong.', 'unknown');
}

export const api = axios.create({ timeout: 30_000, headers: { Accept: 'application/json' } });

api.interceptors.request.use((config) => {
  config.baseURL = getApiBaseUrl();
  return config;
});
api.interceptors.response.use(
  (r) => r,
  (e) => Promise.reject(toApiError(e)),
);
