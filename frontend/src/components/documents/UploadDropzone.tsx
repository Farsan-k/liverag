
import { useRef, useState, type DragEvent } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import {
  CheckCircle2,
  FileUp,
  Loader2,
  UploadCloud,
  X,
  XCircle,
} from 'lucide-react';

import { ENV } from '@/config/env';
import { useDocuments } from '@/context/DocumentsContext';
import { useNotify } from '@/context/NotificationContext';
import { toApiError } from '@/services/api';
import { uploadFinancialDocument } from '@/services/documentService';
import { Field, TextInput } from '@/components/common/Fields';
import { Card } from '@/components/common/Card';
import { formatBytes, uid } from '@/utils/format';
import { cn } from '@/utils/cn';

const schema = z.object({
  company: z
    .string()
    .trim()
    .max(120, 'Keep the company name under 120 characters')
    .optional(),

  expectedCik: z
    .string()
    .trim()
    .regex(/^\d{1,10}$/, 'CIK must contain 1–10 digits')
    .optional()
    .or(z.literal('')),
});

type FormValues = z.infer<typeof schema>;

interface QueueItem {
  id: string;
  file: File;
  progress: number;
  status: 'waiting' | 'uploading' | 'done' | 'error';
  error?: string;
}

function validate(file: File): string | null {
  const isPdf =
    file.type === 'application/pdf' ||
    file.name.toLowerCase().endsWith('.pdf');

  if (!isPdf) return 'Only PDF files are supported.';
  if (file.size === 0) return 'This file is empty.';

  if (file.size > ENV.maxUploadMb * 1024 * 1024) {
    return `File is ${formatBytes(file.size)}; the limit here is ${ENV.maxUploadMb} MB.`;
  }

  return null;
}

export function UploadDropzone() {
  const {
    register,
    handleSubmit,
    formState: { errors },
    getValues,
    trigger,
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: {
      company: '',
      expectedCik: '',
    },
  });

  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [dragging, setDragging] = useState(false);

  const input = useRef<HTMLInputElement>(null);

  const { refresh } = useDocuments();
  const { notify } = useNotify();

  const busy = queue.some((q) => q.status === 'uploading');

  const patch = (id: string, p: Partial<QueueItem>) => {
    setQueue((prev) =>
      prev.map((q) => (q.id === id ? { ...q, ...p } : q)),
    );
  };

  const startUpload = async (files: File[]) => {
    if (!(await trigger())) {
      notify({
        type: 'warning',
        title: 'Check the document details',
        message: 'Fix the highlighted field, then add the file again.',
      });
      return;
    }

    const meta = getValues();
    const items: QueueItem[] = [];

    for (const file of files) {
      const problem = validate(file);

      if (problem) {
        notify({
          type: 'error',
          title: `Can't upload ${file.name}`,
          message: problem,
        });
        continue;
      }

      items.push({
        id: uid(),
        file,
        progress: 0,
        status: 'waiting',
      });
    }

    if (!items.length) return;

    setQueue((prev) => [...items, ...prev].slice(0, 8));

    for (const item of items) {
      patch(item.id, { status: 'uploading' });

      try {
        await uploadFinancialDocument(
          item.file,
          {
            company: meta.company || undefined,
            expectedCik: meta.expectedCik || undefined,
          },
          (progress) => patch(item.id, { progress }),
        );

        patch(item.id, {
          status: 'done',
          progress: 100,
        });

        notify({
          type: 'success',
          title: 'Upload complete',
          message: `${item.file.name} was sent. Processing continues in the background.`,
        });

        void refresh();
      } catch (e) {
        const err = toApiError(e);

        patch(item.id, {
          status: 'error',
          error: err.message,
        });

        notify({
          type: 'error',
          title: `Upload failed: ${item.file.name}`,
          message: err.message,
        });
      }
    }
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);

    void startUpload(Array.from(e.dataTransfer.files));
  };

  return (
    <Card
      title="Upload financial documents"
      subtitle={`PDF only, up to ${ENV.maxUploadMb} MB each. Annual reports, 10-K and 10-Q filings work best.`}
    >
      <form
        className="grid gap-4 lg:grid-cols-[1fr_20rem]"
        onSubmit={handleSubmit(() => input.current?.click())}
      >
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
          className={cn(
            'flex min-h-44 flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-8 text-center transition-colors',
            dragging
              ? 'border-accent bg-accent-soft'
              : 'border-line bg-surface-2/50',
          )}
        >
          <UploadCloud className="mb-3 h-8 w-8 text-accent" />

          <p className="text-sm font-medium">Drag PDFs here</p>
          <p className="mt-1 text-sm text-muted">or</p>

          <button
            type="button"
            onClick={() => input.current?.click()}
            className="mt-2 inline-flex h-9 items-center gap-2 rounded-lg bg-accent px-4 text-sm font-medium text-white hover:bg-accent/90 dark:text-navy-950"
          >
            <FileUp className="h-4 w-4" />
            Choose files
          </button>

          <input
            ref={input}
            type="file"
            accept="application/pdf,.pdf"
            multiple
            hidden
            onChange={(e) => {
              const files = Array.from(e.target.files ?? []);
              e.target.value = '';

              if (files.length) {
                void startUpload(files);
              }
            }}
          />
        </div>

        <div className="space-y-3">
          <p className="text-sm text-muted">
            Optional details sent with the file. Leave blank to let the
            backend detect them.
          </p>

          <Field label="Company" error={errors.company?.message}>
            <TextInput
              {...register('company')}
              placeholder="e.g. Apple Inc."
            />
          </Field>

          <Field label="SEC CIK" error={errors.expectedCik?.message}>
            <TextInput
              {...register('expectedCik')}
              placeholder="e.g. 320193"
              inputMode="numeric"
            />
          </Field>
        </div>
      </form>

      {queue.length > 0 && (
        <ul className="mt-4 divide-y divide-line rounded-xl border border-line">
          {queue.map((q) => (
            <li
              key={q.id}
              className="flex items-center gap-3 px-4 py-3"
            >
              {q.status === 'done' ? (
                <CheckCircle2 className="h-5 w-5 shrink-0 text-ok" />
              ) : q.status === 'error' ? (
                <XCircle className="h-5 w-5 shrink-0 text-bad" />
              ) : (
                <Loader2
                  className={cn(
                    'h-5 w-5 shrink-0 text-accent',
                    q.status === 'uploading' && 'animate-spin',
                  )}
                />
              )}

              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium">
                  {q.file.name}
                </p>

                {q.status === 'error' ? (
                  <p className="text-xs text-bad">{q.error}</p>
                ) : (
                  <div className="mt-1.5 flex items-center gap-3">
                    <div
                      className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-2"
                      role="progressbar"
                      aria-valuenow={q.progress}
                      aria-valuemin={0}
                      aria-valuemax={100}
                    >
                      <div
                        className="h-full rounded-full bg-accent transition-[width]"
                        style={{ width: `${q.progress}%` }}
                      />
                    </div>

                    <span className="tnum w-20 text-right text-xs text-muted">
                      {q.status === 'waiting'
                        ? 'Waiting'
                        : q.status === 'done'
                          ? 'Sent'
                          : `${q.progress}%`}
                    </span>
                  </div>
                )}
              </div>

              <span className="hidden text-xs text-muted sm:block">
                {formatBytes(q.file.size)}
              </span>

              {!busy || q.status !== 'uploading' ? (
                <button
                  type="button"
                  aria-label="Remove from list"
                  className="rounded p-1 text-muted hover:bg-surface-2"
                  onClick={() =>
                    setQueue((p) => p.filter((x) => x.id !== q.id))
                  }
                >
                  <X className="h-4 w-4" />
                </button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
