import { useEffect } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { z } from 'zod';
import { Modal } from '@/components/common/Dialog';
import { Button } from '@/components/common/Button';
import { Field, TextInput } from '@/components/common/Fields';
import type { DocumentRecord } from '@/types';

const schema = z.object({
  company: z.string().trim().max(120),
  fiscalYear: z.string().trim().regex(/^(FY)?\s?\d{4}$|^$/i, 'Use a year such as 2025 or FY2025'),
  documentType: z.string().trim().max(60),
});
type Values = z.infer<typeof schema>;

export function EditDocumentModal({ doc, open, saving, onClose, onSave }: { doc: DocumentRecord; open: boolean; saving: boolean; onClose: () => void; onSave: (v: Values) => void }) {
  const { register, handleSubmit, reset, formState: { errors } } = useForm<Values>({ resolver: zodResolver(schema) });
  useEffect(() => {
    if (open) reset({ company: doc.company ?? '', fiscalYear: doc.fiscalYear ?? '', documentType: doc.documentType ?? '' });
  }, [open, doc, reset]);
  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Edit document details"
      footer={
        <>
          <Button onClick={onClose} disabled={saving}>Cancel</Button>
          <Button variant="primary" loading={saving} onClick={handleSubmit(onSave)}>Save changes</Button>
        </>
      }
    >
      <form className="space-y-3" onSubmit={handleSubmit(onSave)}>
        <Field label="Company" error={errors.company?.message}><TextInput {...register('company')} /></Field>
        <Field label="Fiscal year" error={errors.fiscalYear?.message}><TextInput {...register('fiscalYear')} placeholder="2025" /></Field>
        <Field label="Document type" error={errors.documentType?.message}><TextInput {...register('documentType')} placeholder="10-K" /></Field>
      </form>
    </Modal>
  );
}
