import { Sparkles } from 'lucide-react';

export const SUGGESTIONS = [
  "What was the company's total revenue in FY2025?",
  'Calculate revenue growth between FY2024 and FY2025.',
  'What is the net profit margin?',
  'Compare revenue and net income across two years.',
  "Explain the company's financial performance.",
];

export function SuggestedQuestions({ onPick, disabled }: { onPick: (q: string) => void; disabled?: boolean }) {
  return (
    <div className="mx-auto flex h-full w-full max-w-2xl flex-col items-center justify-center px-4 py-10 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-accent-soft text-accent"><Sparkles className="h-6 w-6" /></div>
      <h2 className="text-xl font-semibold">Ask about your financial filings</h2>
      <p className="mt-1.5 max-w-md text-sm text-muted">Answers are drawn from the documents you've uploaded, with the evidence and calculations shown next to them.</p>
      <div className="mt-6 grid w-full gap-2 text-left">
        {SUGGESTIONS.map((s) => (
          <button key={s} disabled={disabled} onClick={() => onPick(s)} className="rounded-xl border border-line bg-surface px-4 py-3 text-sm transition-colors hover:border-accent/60 hover:bg-accent-soft disabled:opacity-50">
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}
