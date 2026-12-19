import { useState } from 'react';
import { NavLink, useNavigate, useParams } from 'react-router-dom';
import { Check, MessageSquare, Pencil, Plus, Trash2, X } from 'lucide-react';
import { useResearch } from '@/context/ResearchContext';
import { Button, IconButton } from '@/components/common/Button';
import { ConfirmDialog } from '@/components/common/Dialog';
import { TextInput } from '@/components/common/Fields';
import { relativeTime } from '@/utils/format';
import { cn } from '@/utils/cn';

export function ConversationSidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { conversations, deleteConversation, renameConversation } = useResearch();
  const { conversationId } = useParams();
  const nav = useNavigate();
  const [editing, setEditing] = useState<string | null>(null);
  const [draft, setDraft] = useState('');
  const [toDelete, setToDelete] = useState<string | null>(null);
  const sorted = [...conversations].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));

  return (
    <div className="flex h-full flex-col">
      <div className="p-3">
        <Button variant="primary" className="w-full" onClick={() => { nav('/chat'); onNavigate?.(); }}>
          <Plus className="h-4 w-4" />
          New conversation
        </Button>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto px-2 pb-3">
        {sorted.length === 0 ? (
          <p className="px-3 py-6 text-center text-sm text-muted">Your conversations are saved in this browser.</p>
        ) : (
          <ul className="space-y-0.5">
            {sorted.map((c) => (
              <li key={c.id}>
                {editing === c.id ? (
                  <form className="flex items-center gap-1 px-1 py-1" onSubmit={(e) => { e.preventDefault(); renameConversation(c.id, draft); setEditing(null); }}>
                    <TextInput value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus className="h-8" aria-label="Conversation title" />
                    <IconButton label="Save title" type="submit"><Check className="h-4 w-4" /></IconButton>
                    <IconButton label="Cancel" type="button" onClick={() => setEditing(null)}><X className="h-4 w-4" /></IconButton>
                  </form>
                ) : (
                  <div className={cn('group flex items-center rounded-lg', conversationId === c.id ? 'bg-accent-soft' : 'hover:bg-surface-2')}>
                    <NavLink to={`/chat/${c.id}`} onClick={onNavigate} className="flex min-w-0 flex-1 items-start gap-2.5 px-3 py-2.5">
                      <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-muted" />
                      <span className="min-w-0">
                        <span className="block truncate text-sm font-medium">{c.title}</span>
                        <span className="block text-xs text-muted">{relativeTime(c.updatedAt)}</span>
                      </span>
                    </NavLink>
                    <div className="flex pr-1 opacity-100 lg:opacity-0 lg:group-hover:opacity-100 lg:group-focus-within:opacity-100">
                      <IconButton label="Rename" className="h-8 w-8" onClick={() => { setEditing(c.id); setDraft(c.title); }}><Pencil className="h-3.5 w-3.5" /></IconButton>
                      <IconButton label="Delete conversation" className="h-8 w-8 hover:text-bad" onClick={() => setToDelete(c.id)}><Trash2 className="h-3.5 w-3.5" /></IconButton>
                    </div>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this conversation?"
        message="The questions and answers in it will be removed from this browser. This can't be undone."
        onCancel={() => setToDelete(null)}
        onConfirm={() => {
          if (toDelete) {
            deleteConversation(toDelete);
            if (toDelete === conversationId) nav('/chat');
          }
          setToDelete(null);
        }}
      />
    </div>
  );
}
