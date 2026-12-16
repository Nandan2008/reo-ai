import { useCallback, useEffect, useRef, useState } from 'react';
import { Check, Download, Pencil, Search, Trash2, X } from 'lucide-react';
import {
  bulkDeleteMemory, deleteMemory, downloadMemoryExport, listMemory, patchMemory,
  type MemoryItem, type MemoryKind,
} from '../api/memory';
import { useHud } from '../store';

const KINDS: { id: '' | MemoryKind; label: string }[] = [
  { id: '', label: 'All' },
  { id: 'fact', label: 'Facts' },
  { id: 'entity', label: 'Entities' },
  { id: 'correction', label: 'Corrections' },
  { id: 'habit', label: 'Habits' },
  { id: 'session', label: 'Sessions' },
];

export const VIRTUAL_THRESHOLD = 200;
const ROW_HEIGHT = 88;
const VIEWPORT_HEIGHT = 560;
const OVERSCAN = 6;

export function computeVirtualWindow(
  total: number,
  scrollTop: number,
  viewportHeight = VIEWPORT_HEIGHT,
  rowHeight = ROW_HEIGHT,
  overscan = OVERSCAN,
): { start: number; end: number; padTop: number; padBottom: number } {
  if (total <= VIRTUAL_THRESHOLD) {
    return { start: 0, end: total, padTop: 0, padBottom: 0 };
  }
  const firstVisible = Math.floor(Math.max(0, scrollTop) / rowHeight);
  const visibleCount = Math.ceil(viewportHeight / rowHeight);
  const start = Math.max(0, firstVisible - overscan);
  const end = Math.min(total, firstVisible + visibleCount + overscan);
  return {
    start,
    end,
    padTop: start * rowHeight,
    padBottom: Math.max(0, (total - end) * rowHeight),
  };
}

export function MemoryView() {
  const memoryTick = useHud((s) => s.memoryTick);
  const [query, setQuery] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');
  const [kind, setKind] = useState<'' | MemoryKind>('');
  const [items, setItems] = useState<MemoryItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedIdx, setSelectedIdx] = useState(0);
  const [checkedIds, setCheckedIds] = useState<Set<string>>(() => new Set());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [bulkOpen, setBulkOpen] = useState(false);
  const [bulkConfirm, setBulkConfirm] = useState('');
  const [scrollTop, setScrollTop] = useState(0);
  const searchRef = useRef<HTMLInputElement>(null);
  const viewportRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const id = window.setTimeout(() => setDebouncedQuery(query), 200);
    return () => window.clearTimeout(id);
  }, [query]);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await listMemory({ q: debouncedQuery, kind, limit: 100 });
      setItems(res.items);
      setTotal(res.total);
      setSelectedIdx((i) => Math.min(i, Math.max(0, res.items.length - 1)));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load memories');
    } finally {
      setLoading(false);
    }
  }, [debouncedQuery, kind]);

  useEffect(() => { void load(); }, [load, memoryTick]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA') {
        if (e.key === 'Escape') (e.target as HTMLElement).blur();
        return;
      }
      if (e.key === '/') { e.preventDefault(); searchRef.current?.focus(); }
      else if (e.key === 'j') setSelectedIdx((i) => Math.min(items.length - 1, i + 1));
      else if (e.key === 'k') setSelectedIdx((i) => Math.max(0, i - 1));
      else if (e.key === 'Delete' && items[selectedIdx]) setConfirmDeleteId(items[selectedIdx].id);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [items, selectedIdx]);

  useEffect(() => {
    if (items.length <= VIRTUAL_THRESHOLD || !viewportRef.current) return;
    const top = selectedIdx * ROW_HEIGHT;
    const vp = viewportRef.current;
    if (top < vp.scrollTop) vp.scrollTop = top;
    else if (top + ROW_HEIGHT > vp.scrollTop + vp.clientHeight) vp.scrollTop = top + ROW_HEIGHT - vp.clientHeight;
  }, [selectedIdx, items.length]);

  const handleDelete = async (id: string) => {
    const prev = items;
    setItems((cur) => cur.filter((it) => it.id !== id));
    setTotal((t) => Math.max(0, t - 1));
    setConfirmDeleteId(null);
    try {
      await deleteMemory(id);
      setCheckedIds((cur) => { const next = new Set(cur); next.delete(id); return next; });
    } catch (err) {
      setItems(prev);
      setTotal(prev.length);
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const handleSaveEdit = async (id: string) => {
    const trimmed = editDraft.trim();
    if (!trimmed) return;
    try {
      const updated = await patchMemory(id, { content: trimmed });
      setItems((cur) => cur.map((it) => (it.id === id ? updated : it)));
      setEditingId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed');
    }
  };

  const handleBulkDelete = async () => {
    const ids = Array.from(checkedIds);
    try {
      await bulkDeleteMemory(ids, bulkConfirm);
      setCheckedIds(new Set());
      setBulkOpen(false);
      setBulkConfirm('');
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Bulk delete failed');
    }
  };

  const toggleCheck = (id: string) => {
    setCheckedIds((cur) => {
      const next = new Set(cur);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  return (
    <div className="page memview">
      <header className="page__head">
        <div>
          <span className="label">LOCAL MEMORY BANK</span>
          <h1>Memory Viewer</h1>
        </div>
        <div className="memview__actions">
          {checkedIds.size > 0 && (
            <button type="button" className="btn btn--danger" onClick={() => { setBulkOpen(true); setBulkConfirm(''); }}>
              <Trash2 size={14} aria-hidden="true" /> Delete {checkedIds.size}
            </button>
          )}
          <button type="button" className="btn btn--ghost" onClick={() => void downloadMemoryExport()}>
            <Download size={14} aria-hidden="true" /> Export JSON
          </button>
        </div>
      </header>

      <div className="memview__bar">
        <label className="memview__search">
          <Search size={14} aria-hidden="true" />
          <input ref={searchRef} type="search" value={query} onChange={(e) => setQuery(e.target.value)}
            placeholder="Search remembered facts, entities, corrections… (/)" aria-label="Search memories" />
        </label>
        <div className="memview__filters" role="group" aria-label="Filter by memory type">
          {KINDS.map((k) => (
            <button key={k.id || 'all'} type="button" className={`chip${kind === k.id ? ' is-active' : ''}`} onClick={() => setKind(k.id)}>
              {k.label}
            </button>
          ))}
        </div>
        <span className="label">{total} stored</span>
      </div>

      {error && <div className="note note--error" role="alert">{error}</div>}

      {bulkOpen && (
        <div className="memview__bulk" role="alertdialog" aria-label="Confirm bulk delete">
          <p>Type <code>DELETE {checkedIds.size}</code> to permanently delete {checkedIds.size} selected memories:</p>
          <div className="memview__bulk-row">
            <input type="text" value={bulkConfirm} onChange={(e) => setBulkConfirm(e.target.value)} placeholder={`DELETE ${checkedIds.size}`} />
            <button type="button" className="btn btn--danger" disabled={bulkConfirm.trim() !== `DELETE ${checkedIds.size}`} onClick={() => void handleBulkDelete()}>
              Confirm Delete
            </button>
            <button type="button" className="btn btn--ghost" onClick={() => setBulkOpen(false)}>Cancel</button>
          </div>
        </div>
      )}

      {loading && items.length === 0 ? (
        <p className="muted">Loading memories…</p>
      ) : items.length === 0 ? (
        <div className="empty">
          <p>No memories match your filter. Tell Reo something to remember, or clear your search.</p>
        </div>
      ) : (() => {
        const win = computeVirtualWindow(items.length, scrollTop);
        const visible = items.slice(win.start, win.end);
        return (
          <div ref={viewportRef} className={items.length > VIRTUAL_THRESHOLD ? 'memview__viewport' : undefined}
            onScroll={(e) => setScrollTop(e.currentTarget.scrollTop)}>
            <ol className="memview__list" style={{ paddingTop: win.padTop, paddingBottom: win.padBottom }}>
              {visible.map((it, localIdx) => {
                const idx = win.start + localIdx;
                return (
                  <li key={it.id} className={`memcard${idx === selectedIdx ? ' is-selected' : ''}`}>
              <input type="checkbox" checked={checkedIds.has(it.id)} onChange={() => toggleCheck(it.id)} aria-label={`Select memory ${it.id}`} />
              <div className="memcard__body">
                <div className="memcard__meta">
                  <span className="tag">{it.type}</span>
                  <span className="muted">{it.source}</span>
                  <span className="muted">{it.updated_at.slice(0, 16).replace('T', ' ')}</span>
                  {it.tags.map((t) => <span key={t} className="tag">#{t}</span>)}
                </div>
                {editingId === it.id ? (
                  <div className="memcard__edit">
                    <input type="text" value={editDraft} onChange={(e) => setEditDraft(e.target.value)}
                      onKeyDown={(e) => { if (e.key === 'Enter') void handleSaveEdit(it.id); if (e.key === 'Escape') setEditingId(null); }} />
                    <button type="button" className="btn btn--icon btn--primary" onClick={() => void handleSaveEdit(it.id)} aria-label="Save"><Check size={14} /></button>
                    <button type="button" className="btn btn--icon" onClick={() => setEditingId(null)} aria-label="Cancel"><X size={14} /></button>
                  </div>
                ) : (
                  <p className="memcard__content">{it.content}</p>
                )}
              </div>
              <div className="memcard__ops">
                {confirmDeleteId === it.id ? (
                  <>
                    <button type="button" className="btn btn--danger" onClick={() => void handleDelete(it.id)}>Confirm</button>
                    <button type="button" className="btn btn--ghost" onClick={() => setConfirmDeleteId(null)}>Cancel</button>
                  </>
                ) : (
                  <>
                    <button type="button" className="btn btn--icon" aria-label="Edit memory" onClick={() => { setEditingId(it.id); setEditDraft(it.content); }}>
                      <Pencil size={14} />
                    </button>
                    <button type="button" className="btn btn--icon" aria-label="Delete memory" onClick={() => setConfirmDeleteId(it.id)}>
                      <Trash2 size={14} />
                    </button>
                  </>
                )}
              </div>
            </li>
                );
              })}
            </ol>
          </div>
        );
      })()}
    </div>
  );
}
