import { useEffect, useState } from 'react';
import { CheckCircle2, Loader2, RefreshCw, XCircle } from 'lucide-react';
import { ENV } from '@/config/env';
import { useDocuments } from '@/context/DocumentsContext';
import { useNotify } from '@/context/NotificationContext';
import { useResearch } from '@/context/ResearchContext';
import { useSettings, type Density, type ThemePref } from '@/context/SettingsContext';
import { getApiBaseUrl } from '@/services/api';
import { CONTRACT } from '@/services/apiContract';
import { checkHealth, runContractCheck, type ContractCheckRow, type HealthResult } from '@/services/healthService';
import { Badge } from '@/components/common/Badge';
import { Button } from '@/components/common/Button';
import { Card, PageHeader } from '@/components/common/Card';
import { ConfirmDialog } from '@/components/common/Dialog';
import { Banner } from '@/components/common/Feedback';
import { Field, Select, TextInput } from '@/components/common/Fields';
import { cn } from '@/utils/cn';

function Toggle({ checked, onChange, label, hint }: { checked: boolean; onChange: (v: boolean) => void; label: string; hint?: string }) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div><p className="text-sm font-medium">{label}</p>{hint && <p className="text-sm text-muted">{hint}</p>}</div>
      <button role="switch" aria-checked={checked} aria-label={label} onClick={() => onChange(!checked)} className={cn('relative mt-0.5 h-6 w-11 shrink-0 rounded-full transition-colors', checked ? 'bg-accent' : 'bg-line')}>
        <span className={cn('absolute top-0.5 h-5 w-5 rounded-full bg-white shadow transition-[left]', checked ? 'left-[22px]' : 'left-0.5')} />
      </button>
    </div>
  );
}

export default function Settings() {
  const s = useSettings();
  const { notify } = useNotify();
  const { refresh } = useDocuments();
  const { conversations, clearAll } = useResearch();
  const [health, setHealth] = useState<HealthResult | null>(null);
  const [checking, setChecking] = useState(false);
  const [url, setUrl] = useState(s.apiBaseUrl);
  const [urlError, setUrlError] = useState('');
  const [contract, setContract] = useState<ContractCheckRow[] | null>(null);
  const [contractErr, setContractErr] = useState('');
  const [contractLoading, setContractLoading] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);

  const runHealth = async () => { setChecking(true); setHealth(await checkHealth()); setChecking(false); };
  useEffect(() => { void runHealth(); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [s.apiBaseUrl]);

  const saveUrl = () => {
    const v = url.trim().replace(/\/+$/, '');
    if (v && !/^https?:\/\/.+/i.test(v)) return setUrlError('Enter a full URL, such as http://localhost:8000');
    setUrlError('');
    s.update({ apiBaseUrl: v });
    notify({ type: 'success', title: v ? 'Backend URL updated' : 'Using the URL from .env', message: v || ENV.apiBaseUrl });
    window.setTimeout(() => void refresh(), 50);
  };

  const check = async () => {
    setContractLoading(true); setContractErr(''); setContract(null);
    try { setContract(await runContractCheck(CONTRACT)); } catch { setContractErr(`Couldn't read ${getApiBaseUrl()}/openapi.json. FastAPI serves it by default; check the URL and CORS settings.`); }
    finally { setContractLoading(false); }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Settings" description="Appearance, backend connection and app information." />

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Appearance">
          <div className="space-y-4">
            <Field label="Theme"><Select value={s.theme} onChange={(e) => s.update({ theme: e.target.value as ThemePref })}><option value="system">Match system</option><option value="light">Light</option><option value="dark">Dark</option></Select></Field>
            <Field label="Table density"><Select value={s.density} onChange={(e) => s.update({ density: e.target.value as Density })}><option value="comfortable">Comfortable</option><option value="compact">Compact</option></Select></Field>
            <Toggle label="Collapse sidebar" hint="Show icons only on large screens." checked={s.sidebarCollapsed} onChange={(v) => s.update({ sidebarCollapsed: v })} />
            <Toggle label="Show sample data" hint="Fills financial charts with clearly labelled fictional figures where the backend has no endpoint." checked={s.demoData} onChange={(v) => s.update({ demoData: v })} />
          </div>
        </Card>

        <Card title="Backend connection" actions={<Button size="sm" onClick={() => void runHealth()} loading={checking}><RefreshCw className="h-4 w-4" />Check now</Button>}>
          <div className="space-y-4">
            <div className="flex items-center gap-3 rounded-xl border border-line px-4 py-3">
              {checking && !health ? <Loader2 className="h-5 w-5 animate-spin text-muted" /> : health?.ok ? <CheckCircle2 className="h-5 w-5 text-ok" /> : <XCircle className="h-5 w-5 text-bad" />}
              <div className="min-w-0">
                <p className="text-sm font-medium">{health ? health.message : 'Checking…'}</p>
                <p className="truncate font-mono text-xs text-muted">{getApiBaseUrl()}{health?.latencyMs !== undefined ? ` · ${health.latencyMs} ms` : ''}</p>
              </div>
            </div>
            {health?.ok && health.payload !== undefined && <pre className="max-h-32 overflow-auto rounded-lg bg-surface-2 p-3 font-mono text-xs">{JSON.stringify(health.payload, null, 2)}</pre>}
            <Field label="Backend URL for this browser" error={urlError} hint={`Leave empty to use VITE_API_BASE_URL (${ENV.apiBaseUrl}).`}>
              <div className="flex gap-2"><TextInput value={url} onChange={(e) => setUrl(e.target.value)} placeholder={ENV.apiBaseUrl} onKeyDown={(e) => e.key === 'Enter' && saveUrl()} /><Button onClick={saveUrl}>Save</Button></div>
            </Field>
          </div>
        </Card>
      </div>

      <Card title="API contract check" subtitle="Compares the endpoints and request fields this app uses with your backend's OpenAPI document." actions={<Button size="sm" onClick={() => void check()} loading={contractLoading}>Run check</Button>} bodyClassName="p-0">
        <div className="space-y-3 p-5 pt-3">
          <Banner tone="warn">The backend schemas weren't available when this frontend was built, so request field names are unverified assumptions. Run this check once and fix anything marked “mismatch” in <code className="font-mono text-xs">src/services/apiContract.ts</code>.</Banner>
          {contractErr && <p className="text-sm text-bad">{contractErr}</p>}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px]">
            <thead className="border-y border-line"><tr><th className="th">Endpoint</th><th className="th">Frontend sends</th><th className="th">Backend schema accepts</th><th className="th">Result</th></tr></thead>
            <tbody className="divide-y divide-line">
              {CONTRACT.map((c) => {
                const row = contract?.find((r) => r.id === c.id);
                return (
                  <tr key={c.id}>
                    <td className="td"><span className="font-mono text-xs"><b>{c.method}</b> {c.path}</span><span className="block text-xs text-muted">{c.label}</span></td>
                    <td className="td font-mono text-xs">{c.sends.length ? c.sends.join(', ') : <span className="text-muted">no body</span>}</td>
                    <td className="td font-mono text-xs">{row ? (row.schemaFields.length ? row.schemaFields.join(', ') : <span className="text-muted">none declared</span>) : <span className="text-muted">—</span>}</td>
                    <td className="td">{!row ? <Badge>Not checked</Badge> : !row.pathFound ? <Badge tone="bad">Endpoint missing</Badge> : row.missingFields.length ? <Badge tone="warn">Mismatch: {row.missingFields.join(', ')}</Badge> : <Badge tone="ok">Matches</Badge>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card title="Local data">
          <p className="text-sm text-muted">Conversations and notifications are stored in this browser ({conversations.length} conversation{conversations.length === 1 ? '' : 's'}). Documents live on your backend and aren't affected.</p>
          <Button className="mt-3" variant="danger" size="sm" onClick={() => setConfirmClear(true)} disabled={!conversations.length}>Clear research history</Button>
        </Card>
        <Card title="About">
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <div><dt className="text-xs text-muted">Application</dt><dd className="font-medium">LiveRAG frontend</dd></div>
            <div><dt className="text-xs text-muted">Version</dt><dd className="font-mono">{ENV.appVersion}</dd></div>
            <div><dt className="text-xs text-muted">Build mode</dt><dd className="font-mono">{ENV.mode}</dd></div>
            <div><dt className="text-xs text-muted">Max upload (client check)</dt><dd className="font-mono">{ENV.maxUploadMb} MB</dd></div>
          </dl>
          <p className="mt-3 text-xs text-muted">No sign-in or user accounts: this app talks directly to your backend.</p>
        </Card>
      </div>

      <ConfirmDialog open={confirmClear} title="Clear research history?" confirmLabel="Clear history" message="All saved conversations will be removed from this browser." onCancel={() => setConfirmClear(false)} onConfirm={() => { clearAll(); setConfirmClear(false); notify({ type: 'success', title: 'Research history cleared' }); }} />
    </div>
  );
}
