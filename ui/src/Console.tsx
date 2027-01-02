import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  AlertTriangle, Ban, Check, CircleSlash, Copy, CornerDownLeft, Mic, Pencil, RotateCcw, ShieldAlert, Square, X,
} from 'lucide-react';
import { classifyInput } from './dictation';
import { Markdown, VoiceOverlay } from './Hud';
import { Orb, type OrbTone } from './Orb';
import { usePresenceMode } from './Presence';
import type { ApprovalRequest, Tier } from './protocol';
import { findSite, withoutSitePath } from './text';
import { send, sitePreview } from './socket';
import { useHud, type ToolRow } from './store';

const TIER_LABEL: Record<Tier, string> = { 0: 'Observe', 1: 'Reversible', 2: 'Consequential', 3: 'Destructive' };

export function TierBadge({ tier }: { tier: Tier }) {
  return <span className={`tier tier--${tier}`} title={TIER_LABEL[tier]}>T{tier}<span className="sr-only"> {TIER_LABEL[tier]}</span></span>;
}

const clock = (ms: number) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// ---- Welcome: what a first-time (or returning) user can do, as one click each --------------------

const SUGGESTIONS = [
  'Build a site about the Taj Mahal', 'Open Chrome and play lofi', 'Who won the 2024 T20?',
  'Set a timer for 25 minutes called focus', 'Remember that my exam is on Friday', 'What is on my screen right now?',
];

function greeting(now: Date) {
  const h = now.getHours();
  return h < 5 ? 'Up late' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

/** The orb's look for what Reo is doing now. */
function useOrbState(): { tone: OrbTone; busy: boolean; level: number } {
  const mode = usePresenceMode();
  const level = useHud((s) => s.voice.level);
  const tone: OrbTone = mode === 'approval' ? 'amber' : mode === 'fault' ? 'error' : mode === 'offline' ? 'off' : 'normal';
  return { tone, busy: mode === 'thinking' || mode === 'acting', level: mode === 'listening' ? level : 0 };
}

function Welcome({ onPick }: { onPick: (prompt: string) => void }) {
  const name = (useHud((s) => s.settings?.assistant_name) || 'Reo').replace(/\./g, '');
  const hotkey = useHud((s) => s.hotkeys.summon);
  const wake = useHud((s) => s.integrations?.wake);
  const orb = useOrbState();
  const listening = wake?.state === 'listening';
  return (
    <div className="welcome">
      <Orb {...orb} />
      <h1 className="welcome__title">{greeting(new Date())}. What shall we do?</h1>
      <p className="welcome__sub">
        {listening ? <>Say “{name}” or press <kbd>{hotkey}</kbd>. You can also type below.</>
          : <>Press <kbd>{hotkey}</kbd> to talk, or type below.</>}
      </p>
      <ul className="welcome__tries" aria-label="Things to try">
        {SUGGESTIONS.map((prompt) => (
          <li key={prompt}><button type="button" className="try" onClick={() => onPick(prompt)}>{prompt}</button></li>
        ))}
      </ul>
    </div>
  );
}

// ---- Conversation --------------------------------------------------------------------------------

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button type="button" className="msg__act" aria-label={done ? 'Copied' : 'Copy reply'} title={done ? 'Copied' : 'Copy'}
      onClick={() => { void navigator.clipboard?.writeText(text).then(() => { setDone(true); window.setTimeout(() => setDone(false), 1400); }); }}>
      {done ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
    </button>
  );
}

const seconds = (ms: number) => `${(ms / 1000).toFixed(ms < 10_000 ? 1 : 0)} s`;

function StepDot({ status }: { status: ToolRow['status'] }) {
  switch (status) {
    case 'running': return <i className="rstep__dot" aria-label="Working on it" />;
    case 'waiting': return <i className="rstep__dot" aria-label="Waiting for your OK"><ShieldAlert size={13} aria-hidden="true" /></i>;
    case 'ok': return <i className="rstep__dot" aria-label="Done"><Check size={13} strokeWidth={3} aria-hidden="true" /></i>;
    case 'denied': return <i className="rstep__dot" aria-label="You said no"><Ban size={13} aria-hidden="true" /></i>;
    case 'refused': return <i className="rstep__dot" aria-label="Not allowed"><CircleSlash size={13} aria-hidden="true" /></i>;
    case 'cancelled': return <i className="rstep__dot" aria-label="Stopped"><X size={13} aria-hidden="true" /></i>;
    default: return <i className="rstep__dot" aria-label="Failed"><AlertTriangle size={13} aria-hidden="true" /></i>;
  }
}

/** What Reo did for the latest request, each step lit up on the ribbon that falls from the orb. */
function Ribbon({ rows }: { rows: ToolRow[] }) {
  const [open, setOpen] = useState<string | null>(null);
  if (rows.length === 0) return null;
  return (
    <ol className="ribbon" aria-label="Steps">
      {rows.map((r) => (
        <li key={r.callId} className={`rstep rstep--${r.status}`}>
          <StepDot status={r.status} />
          <button type="button" className="rstep__open rstep__text" aria-expanded={open === r.callId} onClick={() => setOpen(open === r.callId ? null : r.callId)}>
            {r.summary || r.tool.replace(/_/g, ' ')}
          </button>
          <span className="rstep__time">{r.durationMs !== null && r.status === 'ok' ? seconds(r.durationMs) : r.status === 'running' ? '' : clock(r.startedAt)}</span>
          {r.error && <p className="rstep__error">{r.error}</p>}
          {open === r.callId && <div className="rstep__more"><span className="turn__meta">{r.tool} <TierBadge tier={r.tier} /></span><pre>{JSON.stringify(r.args, null, 2)}</pre></div>}
        </li>
      ))}
    </ol>
  );
}

/** A website Reo finished: open it, see its folder, or ask for a change. */
function usePreview(name: string | undefined): string | null {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!name) return;
    let alive = true;
    let made: string | null = null;
    void sitePreview(name).then((u) => { made = u; if (alive) setUrl(u); else if (u) URL.revokeObjectURL(u); });
    return () => { alive = false; if (made) URL.revokeObjectURL(made); };
  }, [name]);
  return url;
}

function SiteCard({ text, onChange }: { text: string; onChange: () => void }) {
  const site = findSite(text);
  const preview = usePreview(site?.name);
  if (!site) return null;
  return (
    <div className="site">
      {preview ? <img className="site__shot" src={preview} alt={`The first screen of ${site.title}`} />
        : <div className="site__art" aria-hidden="true"><span>{site.title}</span></div>}
      <div className="site__in">
        <h3>{site.title}</h3>
        <p>Documents › Reo Sites › {site.name}</p>
        <div className="site__acts">
          <button type="button" className="btn btn--primary" onClick={() => send({ type: 'site.open', path: site.path, reveal: false })}>Open site</button>
          <button type="button" className="btn" onClick={() => send({ type: 'site.open', path: site.path, reveal: true })}>Show folder</button>
          <button type="button" className="btn" onClick={onChange}>Change it</button>
        </div>
      </div>
    </div>
  );
}

/** A reply reads large when it is short and the latest; long or older replies read as normal text. */
const isBig = (text: string) => text.length > 0 && text.length <= 240 && !/\n|```|^\s*[-*\d]/.test(text);

function Conversation({ onEdit, onAgain, onChange }: { onEdit: (text: string) => void; onAgain: (text: string) => void; onChange: () => void }) {
  const items = useHud((s) => s.transcript);
  const busy = useHud((s) => s.busy);
  const rows = useHud((s) => s.activity);
  const detail = useHud((s) => s.agentDetail);
  const orb = useOrbState();
  const ref = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  useLayoutEffect(() => {
    const el = ref.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [items, rows]);
  const lastReply = items.map((it, i) => (it.kind === 'assistant' ? i : -1)).reduce((a, b) => Math.max(a, b), -1);
  const lastUser = items.map((it, i) => (it.kind === 'user' ? i : -1)).reduce((a, b) => Math.max(a, b), -1);
  const waiting = busy && lastUser > lastReply; // asked, no words back yet
  return (
    <div className="conversation" ref={ref} role="log" aria-label="Conversation" tabIndex={0}
      onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48; }}>
      <div className="conversation__inner">
        {items.map((it, i) => {
          if (it.kind === 'user') return (
            <p key={it.id} className="turn__asked">
              You said <q>{it.text}</q>
              <span className="msg__acts">
                <button type="button" className="msg__act" disabled={busy} onClick={() => onAgain(it.text)} aria-label="Ask this again" title="Ask again"><RotateCcw size={14} aria-hidden="true" /></button>
                <button type="button" className="msg__act" onClick={() => onEdit(it.text)} aria-label="Edit and resend" title="Edit"><Pencil size={14} aria-hidden="true" /></button>
              </span>
            </p>
          );
          if (it.kind === 'assistant') {
            const latest = i === lastReply && !waiting;
            const say = it.streaming ? it.text : withoutSitePath(it.text);
            return (
              <div key={it.id} className={`turn${latest ? ' turn--live' : ''}${latest && rows.length ? ' has-steps' : ''}`}>
                <div className="turn__orb">{latest ? <Orb {...orb} /> : <Orb />}</div>
                <div className="turn__body">
                  <div className={`turn__say${latest && isBig(say) ? ' turn__say--big' : ''}`}><Markdown text={say} />{it.streaming && <span className="caret" aria-hidden="true" />}</div>
                  {latest && <Ribbon rows={rows} />}
                  {!it.streaming && <SiteCard text={it.text} onChange={onChange} />}
                  {!it.streaming && it.text && (
                    <div className="turn__meta">{it.model && <span>{it.model.split('/').pop()}</span>}<span className="msg__acts"><CopyButton text={it.text} /></span></div>
                  )}
                </div>
              </div>
            );
          }
          return (
            <div key={it.id} className={`note note--${it.level}`} role={it.level === 'error' ? 'alert' : undefined}>
              {it.level === 'info' ? <Check size={14} aria-hidden="true" /> : <AlertTriangle size={14} aria-hidden="true" />}
              <span>{it.text}</span>
            </div>
          );
        })}
        {waiting && (
          <div className={`turn turn--live${rows.length ? ' has-steps' : ''}`}>
            <div className="turn__orb"><Orb {...orb} /></div>
            <div className="turn__body">
              <div className="turn__say turn__say--big">{rows.length ? 'On it.' : 'Thinking…'}</div>
              <Ribbon rows={rows} />
              {rows.length > 0 && (
                <p className="turn__hint">{detail || 'Keep working on your PC. I\'ll show a card when it\'s ready.'}<button type="button" onClick={() => send({ type: 'run.cancel' })}>Stop</button></p>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

// ---- Composer ------------------------------------------------------------------------------------

function MicButton() {
  const online = useHud((s) => s.conn === 'online');
  const hearing = useHud((s) => s.voice.active);
  const hotkey = useHud((s) => s.hotkeys.summon);
  return (
    <button type="button" className={`btn btn--icon composer__mic${hearing ? ' is-live' : ''}`} disabled={!online || hearing}
      onClick={() => send({ type: 'voice.listen' })} aria-label={hearing ? 'Listening' : 'Talk to Reo'} title={hearing ? 'Listening…' : `Talk (${hotkey})`}>
      <Mic size={17} aria-hidden="true" />
    </button>
  );
}

function Composer({ draft, setDraft, hint }: { draft: string; setDraft: (v: string) => void; hint?: string }) {
  const conn = useHud((s) => s.conn);
  const busy = useHud((s) => s.busy);
  const focusTick = useHud((s) => s.focusTick);
  const voice = useHud((s) => s.settings?.voice);
  const ready = useHud((s) => s.providers.some((p) => p.state === 'ok'));
  const ref = useRef<HTMLTextAreaElement>(null);
  const lastSent = useRef('');
  const armTimer = useRef<number | undefined>(undefined);
  const [armed, setArmed] = useState(false);
  const online = conn === 'online';

  const disarm = useCallback(() => { window.clearTimeout(armTimer.current); setArmed(false); }, []);

  const submit = useCallback((text: string) => {
    const clean = text.trim();
    disarm();
    if (!clean || !online || busy) return;
    window.speechSynthesis?.cancel(); // barge-in (FR-V4)
    if (send({ type: 'user.message', text: clean })) { lastSent.current = clean; setDraft(''); }
  }, [busy, disarm, online, setDraft]);

  useEffect(() => { if (online) ref.current?.focus(); }, [focusTick, online]); // disabled inputs cannot take focus
  // A command spoken after the wake word ("Reo, open Chrome") is sent straight away; if Reo is busy
  // or offline it is left in the box instead of being lost.
  const voiceCommand = useHud((s) => s.voiceCommand);
  const handledVoice = useRef(0);
  useEffect(() => {
    if (!voiceCommand || voiceCommand.id === handledVoice.current) return;
    handledVoice.current = voiceCommand.id;
    if (online && !busy) submit(voiceCommand.text); else setDraft(voiceCommand.text);
  }, [voiceCommand, online, busy, submit, setDraft]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.ctrlKey && e.key.toLowerCase() === 'l') { e.preventDefault(); ref.current?.focus(); } };
    window.addEventListener('keydown', onKey);
    return () => { window.removeEventListener('keydown', onKey); window.clearTimeout(armTimer.current); };
  }, []);
  useLayoutEffect(() => {
    const el = ref.current;
    if (el) { el.style.height = 'auto'; el.style.height = `${Math.min(el.scrollHeight, 160)}px`; }
  }, [draft]);

  const reason = !online ? 'Reconnecting to the core…' : busy ? 'Working on it — Ctrl+. to stop' : !ready ? 'No model is ready — open Settings' : null;

  return (
    <div className={`composer${armed ? ' composer--armed' : ''}${busy ? ' composer--busy' : ''}`}>
      <MicButton />
      <label className="sr-only" htmlFor="command-input">Message</label>
      <textarea id="command-input" ref={ref} rows={1} value={draft} disabled={!online}
        placeholder={reason ?? hint ?? 'Ask Reo anything, or tell it what to do'} autoComplete="off" spellCheck={false}
        onBlur={disarm}
        onChange={(e) => {
          const next = e.target.value;
          const verdict = classifyInput(draft.length, next.length, (e.nativeEvent as InputEvent).inputType);
          setDraft(next);
          if (!voice?.auto_send || busy) return;
          if (verdict === 'arm') {
            window.clearTimeout(armTimer.current);
            setArmed(true);
            armTimer.current = window.setTimeout(() => submit(next), voice.quiet_ms);
          } else if (verdict === 'disarm') disarm();
        }}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); submit(draft); }
          else if (e.key === 'Escape') { if (armed) disarm(); else setDraft(''); }
          else if (e.key === 'ArrowUp' && !draft && lastSent.current) { e.preventDefault(); setDraft(lastSent.current); }
        }} />
      {armed && <span className="composer__armed" role="status">Sending… <kbd>Esc</kbd> to hold</span>}
      {busy ? (
        <button type="button" className="btn btn--icon btn--danger" onClick={() => send({ type: 'run.cancel' })} aria-label="Stop" title="Stop (Ctrl+.)">
          <Square size={15} aria-hidden="true" />
        </button>
      ) : (
        <button type="button" className="btn btn--icon btn--primary" disabled={!online || !draft.trim()} onClick={() => submit(draft)} aria-label="Send" title="Send (Enter)">
          <CornerDownLeft size={16} aria-hidden="true" />
        </button>
      )}
    </div>
  );
}

// ---- Approvals -----------------------------------------------------------------------------------

function ApprovalCard({ a }: { a: ApprovalRequest }) {
  const denyRef = useRef<HTMLButtonElement>(null);
  const [left, setLeft] = useState(a.timeout_s);
  const [sent, setSent] = useState(false);
  const [showArgs, setShowArgs] = useState(false);
  useEffect(() => { denyRef.current?.focus(); }, []); // focus the safe default
  useEffect(() => {
    const started = Date.now();
    const id = window.setInterval(() => setLeft(Math.max(0, a.timeout_s - Math.floor((Date.now() - started) / 1000))), 1000);
    return () => window.clearInterval(id);
  }, [a.timeout_s]);
  const respond = (decision: 'allow' | 'deny', remember = false) => {
    if (send({ type: 'approval.respond', approval_id: a.approval_id, decision, remember })) setSent(true);
  };
  const destructive = a.tier === 3;
  return (
    <section className={`approval approval--t${a.tier}`} role="alertdialog" aria-labelledby={`ap-${a.approval_id}`} aria-describedby={`apd-${a.approval_id}`}
      onKeyDown={(e) => {
        if (sent) return;
        const k = e.key.toLowerCase();
        if (k === 'escape' || k === 'd') { e.preventDefault(); respond('deny'); }
        else if (k === 'a' && !destructive) { e.preventDefault(); respond('allow'); } // T3 needs an explicit click
        else if (k === 's' && a.can_remember) { e.preventDefault(); respond('allow', true); }
      }}>
      <header className="approval__head">
        <ShieldAlert size={16} aria-hidden="true" />
        <h3 id={`ap-${a.approval_id}`}>{destructive ? 'This can’t be undone' : 'May I do this?'}</h3>
        <TierBadge tier={a.tier} />
        <span className="approval__timer" aria-label={`${left} seconds left`}>{left}s</span>
      </header>
      <div className="approval__clock" aria-hidden="true"><i style={{ transform: `scaleX(${left / a.timeout_s})` }} /></div>
      <p className="approval__summary">{a.summary}</p>
      <p className="approval__reason" id={`apd-${a.approval_id}`}>{a.reason}</p>
      <button type="button" className="approval__toggle" aria-expanded={showArgs} onClick={() => setShowArgs(!showArgs)}>
        {showArgs ? 'Hide exact details' : 'Show exact details'}
      </button>
      {showArgs && <pre className="approval__args" tabIndex={0} aria-label="Exact arguments">{JSON.stringify(a.args, null, 2)}</pre>}
      <div className="approval__actions">
        <button ref={denyRef} type="button" className="btn" disabled={sent} onClick={() => respond('deny')}>Deny <kbd>D</kbd></button>
        {a.can_remember && <button type="button" className="btn" disabled={sent} onClick={() => respond('allow', true)}>Allow for session <kbd>S</kbd></button>}
        <button type="button" className={`btn ${destructive ? 'btn--danger' : 'btn--attention'}`} disabled={sent} onClick={() => respond('allow')}>
          {destructive ? 'Allow once' : <>Allow <kbd>A</kbd></>}
        </button>
      </div>
    </section>
  );
}

/** Pending approvals sit at the top of the rail so the decision buttons can never be clipped. */
function Approvals() {
  const approvals = useHud((s) => s.approvals);
  if (approvals.length === 0) return null;
  return <div className="approvals">{approvals.map((a) => <ApprovalCard key={a.approval_id} a={a} />)}</div>;
}

// ---- System: the few numbers worth a glance --------------------------------------------------------

export function SystemCard() {
  const t = useHud((s) => s.telemetry);
  const providers = useHud((s) => s.providers);
  const routing = useHud((s) => s.settings?.routing);
  const route = useHud((s) => s.route);
  const setView = useHud((s) => s.setView);
  const active = providers.find((p) => p.state === 'ok' && (routing?.mode !== 'manual' || p.id === routing.manual_provider));
  const testing = providers.some((p) => p.state === 'testing');
  const model = (route?.model ?? active?.model ?? '').split('/').pop();
  // Name the provider that actually answered last; its latency is only known when it is the active one.
  const served = route ? providers.find((p) => p.label === route.provider) : active;
  const providerLabel = route?.provider ?? active?.label ?? '';
  const latency = served?.latency_ms ?? null;
  const rows: { label: string; value: string; pct: number | null; hot?: boolean }[] = t ? [
    { label: 'CPU', value: `${Math.round(t.cpu_percent)}%`, pct: t.cpu_percent },
    { label: 'Memory', value: `${t.ram_used_gb.toFixed(1)} / ${t.ram_total_gb.toFixed(0)} GB`, pct: t.ram_percent },
    ...(t.gpu ? [{ label: 'GPU', value: `${Math.round(t.gpu.percent)}%`, pct: t.gpu.percent }] : []),
    ...(t.battery ? [{ label: 'Battery', value: `${Math.round(t.battery.percent)}%${t.battery.plugged ? ' · charging' : ''}`, pct: t.battery.percent,
      hot: t.battery.percent <= 20 && !t.battery.plugged }] : []),
  ] : [];
  return (
    <section className="panel system" aria-labelledby="now-system">
      <h2 className="panel__title" id="now-system">System</h2>
      <div className="system__model">
        {active ? (
          <>
            <span className="system__name" title={route?.model ?? active.model ?? ''}>{model || providerLabel}</span>
            <span className="system__meta">{providerLabel}{latency !== null ? ` · ${latency} ms` : ''}</span>
          </>
        ) : (
          <span className="system__meta">
            {providers.length === 0 ? 'Checking model providers…' : testing ? 'Testing models…'
              : <>No model is ready. <button type="button" className="linkbtn" onClick={() => setView('settings')}>Open Settings</button></>}
          </span>
        )}
      </div>
      {rows.length > 0 && (
        <dl className="system__rows">
          {rows.map((r) => {
            const hot = r.hot ?? (r.pct !== null && r.pct >= 85 && r.label !== 'Battery');
            return (
              <div key={r.label} className={hot ? 'is-hot' : ''}>
                <dt>{r.label}</dt>
                <dd>{r.value}</dd>
                <i aria-hidden="true"><b style={{ transform: `scaleX(${Math.min(r.pct ?? 0, 100) / 100})` }} /></i>
              </div>
            );
          })}
        </dl>
      )}
    </section>
  );
}

// ---- Console -------------------------------------------------------------------------------------

export function Console() {
  const [draft, setDraft] = useState('');
  const hasHistory = useHud((s) => s.transcript.length > 0);
  const busy = useHud((s) => s.busy);
  const hearing = useHud((s) => s.voice.active);
  const online = useHud((s) => s.conn === 'online');
  const siteShown = useHud((s) => { const last = [...s.transcript].reverse().find((t) => t.kind === 'assistant'); return !!(last && last.kind === 'assistant' && findSite(last.text)); });
  const focusComposer = () => window.requestAnimationFrame(() => document.getElementById('command-input')?.focus());
  const edit = (text: string) => { setDraft(text); focusComposer(); };
  const again = (text: string) => { if (online && !busy) send({ type: 'user.message', text }); };
  return (
    <div className="console">
      <main className="talk" aria-label="Conversation with Reo">
        {hasHistory ? <Conversation onEdit={edit} onAgain={again} onChange={focusComposer} /> : <Welcome onPick={edit} />}
        <div className="talk__foot">
          <Approvals />
          {hearing && <VoiceOverlay />}
          <Composer draft={draft} setDraft={setDraft} hint={siteShown ? 'Tell Reo what to change' : undefined} />
        </div>
      </main>
    </div>
  );
}
