import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  AlertTriangle, AppWindow, Ban, Brain, Check, CircleSlash, Copy, CornerDownLeft, Globe, Hourglass, Loader2, Mic, MonitorSmartphone,
  Pencil, Plus, RotateCcw, ShieldAlert, Sparkles, Square, X,
} from 'lucide-react';
import { classifyInput } from './dictation';
import { Markdown, VoiceOverlay } from './Hud';
import { Presence } from './Presence';
import type { ApprovalRequest, Tier } from './protocol';
import { send } from './socket';
import { useHud, type ToolRow } from './store';

const TIER_LABEL: Record<Tier, string> = { 0: 'Observe', 1: 'Reversible', 2: 'Consequential', 3: 'Destructive' };

export function TierBadge({ tier }: { tier: Tier }) {
  return <span className={`tier tier--${tier}`} title={TIER_LABEL[tier]}>T{tier}<span className="sr-only"> {TIER_LABEL[tier]}</span></span>;
}

const clock = (ms: number) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });

// ---- Welcome: what a first-time (or returning) user can do, as one click each --------------------

const SUGGESTIONS = [
  { icon: AppWindow, title: 'Open an app', prompt: 'Open Spotify' },
  { icon: MonitorSmartphone, title: 'Look at my screen', prompt: 'What is on my screen right now?' },
  { icon: Hourglass, title: 'Set a timer', prompt: 'Set a timer for 25 minutes called focus' },
  { icon: Globe, title: 'Find something out', prompt: 'What is the latest news about AI today?' },
  { icon: Brain, title: 'Remember a fact', prompt: 'Remember that my exam is on Friday' },
  { icon: Sparkles, title: 'Build a website', prompt: 'Build me a one-page site for a coffee shop' },
];

function greeting(now: Date) {
  const h = now.getHours();
  return h < 5 ? 'Up late' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

function Welcome({ onPick }: { onPick: (prompt: string) => void }) {
  const name = (useHud((s) => s.settings?.assistant_name) || 'Reo').replace(/\./g, '');
  const hotkey = useHud((s) => s.hotkeys.summon);
  const wake = useHud((s) => s.integrations?.wake);
  const listening = wake?.state === 'listening';
  return (
    <div className="welcome">
      <h1 className="welcome__title">{greeting(new Date())}.</h1>
      <p className="welcome__sub">
        {listening ? <>Say <q>{name}</q> and ask, press <kbd>{hotkey}</kbd>, or type below.</>
          : <>Press <kbd>{hotkey}</kbd> to talk, or type below.</>}
      </p>
      <ul className="welcome__grid" aria-label="Things to try">
        {SUGGESTIONS.map(({ icon: Icon, title, prompt }) => (
          <li key={title}>
            <button type="button" className="suggest" onClick={() => onPick(prompt)}>
              <Icon size={16} aria-hidden="true" />
              <span className="suggest__title">{title}</span>
              <span className="suggest__prompt">“{prompt}”</span>
            </button>
          </li>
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

function Conversation({ onEdit, onAgain }: { onEdit: (text: string) => void; onAgain: (text: string) => void }) {
  const items = useHud((s) => s.transcript);
  const busy = useHud((s) => s.busy);
  const name = (useHud((s) => s.settings?.assistant_name) || 'Reo').replace(/\./g, '');
  const ref = useRef<HTMLDivElement>(null);
  const stick = useRef(true);
  useLayoutEffect(() => {
    const el = ref.current;
    if (el && stick.current) el.scrollTop = el.scrollHeight;
  }, [items]);
  return (
    <div className="conversation" ref={ref} role="log" aria-label="Conversation" tabIndex={0}
      onScroll={(e) => { const el = e.currentTarget; stick.current = el.scrollHeight - el.scrollTop - el.clientHeight < 48; }}>
      <div className="conversation__inner">
        {items.map((it) => {
          if (it.kind === 'user') return (
            <div key={it.id} className="msg msg--user">
              <p>{it.text}</p>
              <div className="msg__acts">
                <button type="button" className="msg__act" disabled={busy} onClick={() => onAgain(it.text)} aria-label="Ask this again" title="Ask again"><RotateCcw size={14} aria-hidden="true" /></button>
                <button type="button" className="msg__act" onClick={() => onEdit(it.text)} aria-label="Edit and resend" title="Edit"><Pencil size={14} aria-hidden="true" /></button>
              </div>
            </div>
          );
          if (it.kind === 'assistant') return (
            <div key={it.id} className="msg msg--assistant">
              <span className="msg__who">{name}{it.model && <span className="msg__model">{it.model.split('/').pop()}</span>}</span>
              <Markdown text={it.text} />
              {it.streaming ? <span className="caret" aria-hidden="true" /> : it.text && <div className="msg__acts"><CopyButton text={it.text} /></div>}
            </div>
          );
          return (
            <div key={it.id} className={`note note--${it.level}`} role={it.level === 'error' ? 'alert' : undefined}>
              {it.level === 'info' ? <Check size={14} aria-hidden="true" /> : <AlertTriangle size={14} aria-hidden="true" />}
              <span>{it.text}</span>
            </div>
          );
        })}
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

function Composer({ draft, setDraft }: { draft: string; setDraft: (v: string) => void }) {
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
        placeholder={reason ?? 'Ask Reo anything, or tell it what to do…'} autoComplete="off" spellCheck={false}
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

// ---- Now: what Reo did, newest first ---------------------------------------------------------------

function StatusIcon({ status }: { status: ToolRow['status'] }) {
  switch (status) {
    case 'running': return <Loader2 size={14} className="spin" aria-label="Running" />;
    case 'waiting': return <ShieldAlert size={14} className="amber" aria-label="Waiting for approval" />;
    case 'ok': return <Check size={14} className="ok" aria-label="Done" />;
    case 'denied': return <Ban size={14} className="amber" aria-label="Denied" />;
    case 'refused': return <CircleSlash size={14} className="danger" aria-label="Refused by policy" />;
    case 'cancelled': return <X size={14} className="muted" aria-label="Cancelled" />;
    default: return <AlertTriangle size={14} className="danger" aria-label="Failed" />;
  }
}

function Timeline() {
  const rows = useHud((s) => s.activity);
  const [open, setOpen] = useState<string | null>(null);
  return (
    <section className="panel timeline" aria-labelledby="now-steps">
      <h2 className="panel__title" id="now-steps">Steps<span className="panel__count">{rows.length || ''}</span></h2>
      {rows.length === 0 ? (
        <p className="panel__empty">When Reo opens, types, clicks or searches, each step shows here — so you always know what it did.</p>
      ) : (
        <ol className="steps">
          {rows.slice().reverse().map((r) => (
            <li key={r.callId} className={`step step--${r.status}`}>
              <button type="button" className="step__main" aria-expanded={open === r.callId} onClick={() => setOpen(open === r.callId ? null : r.callId)}>
                <StatusIcon status={r.status} />
                <span className="step__summary">{r.summary}</span>
                <span className="step__time">{r.durationMs !== null && r.status === 'ok' ? `${(r.durationMs / 1000).toFixed(1)}s` : clock(r.startedAt)}</span>
              </button>
              {r.error && <p className="step__error">{r.error}</p>}
              {open === r.callId && (
                <div className="step__detail">
                  <span>{r.tool} <TierBadge tier={r.tier} /></span>
                  <pre>{JSON.stringify(r.args, null, 2)}</pre>
                </div>
              )}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

// ---- System: the few numbers worth a glance --------------------------------------------------------

function SystemCard() {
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
  const pending = useHud((s) => s.approvals.length > 0);
  const online = useHud((s) => s.conn === 'online');
  const quiet = useHud((s) => s.activity.length === 0 && s.approvals.length === 0);
  const focusComposer = () => window.requestAnimationFrame(() => document.getElementById('command-input')?.focus());
  const edit = (text: string) => { setDraft(text); focusComposer(); };
  const again = (text: string) => { if (online && !busy) send({ type: 'user.message', text }); };
  return (
    <div className={`console${pending ? ' console--pending' : ''}${quiet ? ' console--quiet' : ''}`}>
      <main className="talk" aria-label="Conversation with Reo">
        <div className="talk__head">
          <Presence />
          <button type="button" className="btn btn--ghost talk__new" disabled={!hasHistory || busy} onClick={() => send({ type: 'conversation.new' })} title="Start a new conversation">
            <Plus size={14} aria-hidden="true" /> New chat
          </button>
        </div>
        {hasHistory ? <Conversation onEdit={edit} onAgain={again} /> : <Welcome onPick={edit} />}
        <div className="talk__foot">
          {hearing && <VoiceOverlay />}
          <Composer draft={draft} setDraft={setDraft} />
        </div>
      </main>

      <aside className="now" aria-label="What Reo is doing">
        <Approvals />
        <Timeline />
        <SystemCard />
      </aside>
    </div>
  );
}
