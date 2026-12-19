import { useState } from 'react';
import { useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { MessagesSquare, PanelLeft, X } from 'lucide-react';
import { useResearch } from '@/context/ResearchContext';
import { ChatInput } from '@/components/chat/ChatInput';
import { ConversationSidebar } from '@/components/chat/ConversationSidebar';
import { MessageList } from '@/components/chat/MessageList';
import { SuggestedQuestions } from '@/components/chat/SuggestedQuestions';
import { EmptyState } from '@/components/common/Feedback';
import { Button, IconButton } from '@/components/common/Button';

export default function ResearchChat() {
  const { conversationId } = useParams();
  const [params] = useSearchParams();
  const nav = useNavigate();
  const { conversations, ask, retry } = useResearch();
  const [drawer, setDrawer] = useState(false);
  const conversation = conversations.find((c) => c.id === conversationId);
  const waiting = conversation?.messages.some((m) => m.status === 'pending') ?? false;

  const send = async (q: string) => {
    const id = await ask(q, conversation?.id);
    if (!conversation) nav(`/chat/${id}`, { replace: true });
  };

  return (
    <div className="flex h-full">
      <aside className="hidden w-72 shrink-0 border-r border-line bg-surface lg:block"><ConversationSidebar /></aside>
      {drawer && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-navy-950/60" onClick={() => setDrawer(false)} />
          <div className="absolute inset-y-0 left-0 w-80 max-w-[85vw] animate-rise bg-surface">
            <div className="flex justify-end p-2"><IconButton label="Close conversations" onClick={() => setDrawer(false)}><X className="h-4 w-4" /></IconButton></div>
            <div className="h-[calc(100%-3rem)]"><ConversationSidebar onNavigate={() => setDrawer(false)} /></div>
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-2 border-b border-line bg-surface px-4 py-2 lg:hidden">
          <Button size="sm" onClick={() => setDrawer(true)}><PanelLeft className="h-4 w-4" />Conversations</Button>
        </div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          {conversationId && !conversation ? (
            <EmptyState icon={<MessagesSquare className="h-6 w-6" />} title="Conversation not found" description="It may have been deleted, or it was created in another browser." action={<Button variant="primary" onClick={() => nav('/chat')}>Start a new conversation</Button>} />
          ) : conversation ? (
            <MessageList conversation={conversation} onRetry={(id) => void retry(conversation.id, id)} />
          ) : (
            <SuggestedQuestions onPick={(q) => void send(q)} />
          )}
        </div>
        {(!conversationId || conversation) && <ChatInput onSend={(q) => void send(q)} disabled={waiting} initialValue={!conversation ? params.get('q') ?? '' : ''} />}
      </div>
    </div>
  );
}
