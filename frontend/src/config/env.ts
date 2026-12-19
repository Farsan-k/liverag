const raw = import.meta.env.VITE_API_BASE_URL;

export const ENV = {
  apiBaseUrl: (raw && raw.trim() ? raw.trim() : 'http://localhost:8000').replace(/\/+$/, ''),
  demoDataDefault: String(import.meta.env.VITE_ENABLE_DEMO_DATA ?? 'true').toLowerCase() !== 'false',
  maxUploadMb: Number(import.meta.env.VITE_MAX_UPLOAD_MB ?? 20) || 20,
  appVersion: '1.0.0',
  mode: import.meta.env.MODE,
};
