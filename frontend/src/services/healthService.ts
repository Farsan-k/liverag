import axios from 'axios';
import { getApiBaseUrl } from './api';

export interface HealthResult {
  ok: boolean;
  latencyMs?: number;
  message: string;
  payload?: unknown;
}

export async function checkHealth(): Promise<HealthResult> {
  const started = performance.now();
  try {
    const res = await axios.get(`${getApiBaseUrl()}/`, { timeout: 6000 });
    return { ok: true, latencyMs: Math.round(performance.now() - started), message: 'Backend reachable', payload: res.data };
  } catch (e) {
    if (axios.isAxiosError(e) && e.response) {
      return { ok: false, latencyMs: Math.round(performance.now() - started), message: `Backend responded with HTTP ${e.response.status}` };
    }
    return { ok: false, message: `Cannot reach ${getApiBaseUrl()}` };
  }
}

/* ---------- API contract check against the backend's own OpenAPI document ---------- */

export interface ContractCheckRow {
  id: string;
  label: string;
  method: string;
  path: string;
  pathFound: boolean;
  schemaFields: string[];
  missingFields: string[];
}

type Json = Record<string, unknown>;
const asRec = (v: unknown): Json => (v && typeof v === 'object' ? (v as Json) : {});

function resolveRef(spec: Json, node: unknown, depth = 0): Json {
  const n = asRec(node);
  const ref = n.$ref;
  if (typeof ref === 'string' && ref.startsWith('#/') && depth < 6) {
    let cur: unknown = spec;
    for (const part of ref.slice(2).split('/')) cur = asRec(cur)[part];
    return resolveRef(spec, cur, depth + 1);
  }
  return n;
}

export async function runContractCheck(contract: { id: string; label: string; method: string; path: string; sends: string[] }[]): Promise<ContractCheckRow[]> {
  const { data } = await axios.get(`${getApiBaseUrl()}/openapi.json`, { timeout: 8000 });
  const spec = asRec(data);
  const paths = asRec(spec.paths);
  return contract.map((c) => {
    const op = asRec(asRec(paths[c.path])[c.method.toLowerCase()]);
    const pathFound = Object.keys(op).length > 0;
    const fields = new Set<string>();
    const content = asRec(asRec(op.requestBody).content);
    for (const media of Object.values(content)) {
      const schema = resolveRef(spec, asRec(media).schema);
      for (const k of Object.keys(asRec(schema.properties))) fields.add(k);
    }
    const schemaFields = [...fields];
    const missingFields = pathFound && schemaFields.length ? c.sends.filter((f) => !fields.has(f)) : [];
    return { id: c.id, label: c.label, method: c.method, path: c.path, pathFound, schemaFields, missingFields };
  });
}
