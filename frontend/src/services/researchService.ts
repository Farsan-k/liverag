import { api } from './api';
import { FIELDS } from './apiContract';
import { normalizeAsk, normalizeSearch } from './normalize';
import type { AskResult, SearchHit } from '@/types';

/** Answers can take a while (retrieval + LLM + verification), so this call gets a long timeout. */
export async function askQuestion(question: string): Promise<AskResult> {
  const { data } = await api.post('/ask', { [FIELDS.askQuestion]: question }, { timeout: 3 * 60_000 });
  return normalizeAsk(data);
}

export async function searchContent(query: string): Promise<SearchHit[]> {
  const { data } = await api.post('/search', { [FIELDS.searchQuery]: query }, { timeout: 60_000 });
  return normalizeSearch(data);
}
