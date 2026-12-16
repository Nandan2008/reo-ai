import { getToken } from '../socket';

export type MemoryKind = 'fact' | 'entity' | 'correction' | 'session' | 'habit';

export interface MemoryItem {
  id: string;
  type: MemoryKind;
  content: string;
  source: string;
  tags: string[];
  importance: number;
  access_count: number;
  created_at: string;
  updated_at: string;
}

export interface MemoryListResponse {
  items: MemoryItem[];
  total: number;
  stats: { total: number; by_type: Record<string, number>; pending_reviews: number };
}

function authHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const token = getToken();
  return token ? { Authorization: `Bearer ${token}`, ...extra } : extra;
}

const apiBase = () => {
  if (import.meta.env.DEV) {
    const port = import.meta.env.VITE_CORE_PORT ?? '47821';
    return `http://127.0.0.1:${port}`;
  }
  return '';
};

export async function listMemory(params: { q?: string; kind?: string; limit?: number; offset?: number } = {}): Promise<MemoryListResponse> {
  const sp = new URLSearchParams();
  if (params.q) sp.set('q', params.q);
  if (params.kind) sp.set('kind', params.kind);
  if (params.limit) sp.set('limit', String(params.limit));
  if (params.offset) sp.set('offset', String(params.offset));
  const res = await fetch(`${apiBase()}/api/memory?${sp.toString()}`, { headers: authHeaders() });
  if (!res.ok) throw new Error(`Failed to load memory (${res.status})`);
  return res.json() as Promise<MemoryListResponse>;
}

export async function patchMemory(id: string, patch: { content?: string; tags?: string[]; importance?: number }): Promise<MemoryItem> {
  const res = await fetch(`${apiBase()}/api/memory/${encodeURIComponent(id)}`, {
    method: 'PATCH',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(patch),
  });
  if (!res.ok) throw new Error(`Failed to update memory (${res.status})`);
  return res.json() as Promise<MemoryItem>;
}

export async function deleteMemory(id: string): Promise<void> {
  const res = await fetch(`${apiBase()}/api/memory/${encodeURIComponent(id)}`, {
    method: 'DELETE',
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error(`Failed to delete memory (${res.status})`);
}

export async function bulkDeleteMemory(ids: string[], confirm: string): Promise<{ deleted: number }> {
  const res = await fetch(`${apiBase()}/api/memory/bulk_delete`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify({ ids, confirm }),
  });
  if (!res.ok) throw new Error(`Bulk delete failed (${res.status})`);
  return res.json() as Promise<{ deleted: number }>;
}

export async function downloadMemoryExport(): Promise<void> {
  const res = await fetch(`${apiBase()}/api/memory/export`, { headers: authHeaders() });
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `reo-memory-${new Date().toISOString().replace(/[:.]/g, '-')}.json`;
  a.click();
  URL.revokeObjectURL(url);
}
