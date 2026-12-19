import { Component, lazy, Suspense, type ErrorInfo, type ReactNode } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { SettingsProvider } from '@/context/SettingsContext';
import { NotificationProvider } from '@/context/NotificationContext';
import { DocumentsProvider } from '@/context/DocumentsContext';
import { ResearchProvider } from '@/context/ResearchContext';
import { AppShell } from '@/components/layout/AppShell';
import { Skeleton } from '@/components/common/Feedback';

const Dashboard = lazy(() => import('@/pages/Dashboard'));
const Documents = lazy(() => import('@/pages/Documents'));
const DocumentDetails = lazy(() => import('@/pages/DocumentDetails'));
const ResearchChat = lazy(() => import('@/pages/ResearchChat'));
const FinancialAnalysis = lazy(() => import('@/pages/FinancialAnalysis'));
const CompanyComparison = lazy(() => import('@/pages/CompanyComparison'));
const ResearchHistory = lazy(() => import('@/pages/ResearchHistory'));
const Evidence = lazy(() => import('@/pages/Evidence'));
const Settings = lazy(() => import('@/pages/Settings'));
const NotFound = lazy(() => import('@/pages/NotFound'));

class Boundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) { return { error }; }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error(error, info); }
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="flex min-h-screen items-center justify-center bg-bg p-6">
        <div className="card max-w-md p-6 text-center">
          <h1 className="text-lg font-semibold">This page hit an unexpected error</h1>
          <p className="mt-2 break-words text-sm text-muted">{this.state.error.message}</p>
          <button className="mt-4 h-10 rounded-lg bg-accent px-4 text-sm font-medium text-white dark:text-navy-950" onClick={() => window.location.assign('/')}>Reload the app</button>
        </div>
      </div>
    );
  }
}

const Fallback = () => <div className="space-y-4 p-6"><Skeleton className="h-9 w-64" /><Skeleton className="h-40" /><Skeleton className="h-64" /></div>;

export default function App() {
  return (
    <Boundary>
      <SettingsProvider>
        <NotificationProvider>
          <DocumentsProvider>
            <ResearchProvider>
              <BrowserRouter>
                <Suspense fallback={<Fallback />}>
                  <Routes>
                    <Route element={<AppShell />}>
                      <Route index element={<Dashboard />} />
                      <Route path="documents" element={<Documents />} />
                      <Route path="documents/:documentId" element={<DocumentDetails />} />
                      <Route path="chat" element={<ResearchChat />} />
                      <Route path="chat/:conversationId" element={<ResearchChat />} />
                      <Route path="analysis" element={<FinancialAnalysis />} />
                      <Route path="comparison" element={<CompanyComparison />} />
                      <Route path="history" element={<ResearchHistory />} />
                      <Route path="evidence" element={<Evidence />} />
                      <Route path="evidence/:messageId" element={<Evidence />} />
                      <Route path="settings" element={<Settings />} />
                      <Route path="*" element={<NotFound />} />
                    </Route>
                  </Routes>
                </Suspense>
              </BrowserRouter>
            </ResearchProvider>
          </DocumentsProvider>
        </NotificationProvider>
      </SettingsProvider>
    </Boundary>
  );
}
