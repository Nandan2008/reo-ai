import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderToStaticMarkup } from 'react-dom/server';
import { bulkDeleteMemory, deleteMemory, listMemory, patchMemory } from '../../api/memory';
import { initialState, reduce, type HudState } from '../../store';
import { computeVirtualWindow, MemoryView, VIRTUAL_THRESHOLD } from '../MemoryView';

describe('MemoryView virtualization and API behavior', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('virtualizes lists strictly above VIRTUAL_THRESHOLD rows', () => {
    const small = computeVirtualWindow(50, 400);
    expect(small).toEqual({ start: 0, end: 50, padTop: 0, padBottom: 0 });

    const total = VIRTUAL_THRESHOLD + 300;
    const win = computeVirtualWindow(total, 880, 560, 88, 6);
    expect(win.start).toBeGreaterThan(0);
    expect(win.end).toBeLessThan(total);
    expect(win.end - win.start).toBeLessThan(30);
    expect(win.padTop).toBe(win.start * 88);
    expect(win.padBottom).toBe((total - win.end) * 88);
  });

  it('renders MemoryView loading/header shell cleanly', () => {
    const html = renderToStaticMarkup(<MemoryView />);
    expect(html).toContain('<h1>Memory</h1>');
    expect(html).toContain('Export JSON');
    expect(html).toContain('Loading memories');
  });

  it('sends search/kind params, patch, delete, and literal DELETE N bulk confirm', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ items: [], total: 0, stats: { total: 0, by_type: {}, pending_reviews: 0 }, deleted: 2 }),
    });
    vi.stubGlobal('fetch', fetchMock);

    await listMemory({ q: 'Zerodha', kind: 'entity', limit: 50 });
    expect(String(fetchMock.mock.calls[0][0])).toContain('/api/memory?q=Zerodha&kind=entity&limit=50');

    await patchMemory('m1', { content: 'Updated fact' });
    expect(fetchMock.mock.calls[1][1]?.method).toBe('PATCH');

    await deleteMemory('m1');
    expect(fetchMock.mock.calls[2][1]?.method).toBe('DELETE');

    await bulkDeleteMemory(['m1', 'm2'], 'DELETE 2');
    expect(fetchMock.mock.calls[3][1]?.method).toBe('POST');
    expect(String(fetchMock.mock.calls[3][1]?.body)).toContain('DELETE 2');
  });

  it('rejects on failed delete so optimistic UI can roll back', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 500 }));
    await expect(deleteMemory('m1')).rejects.toThrow('Failed to delete memory (500)');
  });

  it('increments memoryTick on memory.updated WS event', () => {
    const base = { ...initialState, setView() {}, setConn() {}, setAuditLoading() {}, apply() {} } as unknown as HudState;
    const next = reduce(base, { type: 'memory.updated' } as never);
    expect(next.memoryTick).toBe(1);
  });
});
