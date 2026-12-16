import { useEffect, useState } from 'react';
import { Brain, ClipboardList, ListChecks, Minus, Settings as Cog, Square, TerminalSquare, WifiOff, Wrench, X } from 'lucide-react';
import { AuditView } from './Audit';
import { Console } from './Console';
import { Backdrop, Scramble } from './Hud';
import { Onboarding } from './Onboarding';
import type { AgentState } from './protocol';
import { RepairView } from './Repair';
import { RunsView } from './Runs';
import { SettingsView } from './Settings';
import { send } from './socket';
import { useHud, type View } from './store';
import { MemoryView } from './views/MemoryView';

const STATE_TEXT: Record<AgentState, string> = {
  idle: 'Idle', thinking: 'Thinking', acting: 'Executing', awaiting_approval: 'Needs approval', error: 'Fault',
};
const PRIVACY_TEXT = { local: 'Local only', hybrid: 'Hybrid', cloud: 'Cloud' } as const;

const NAV: { id: View; label: string; icon: typeof Cog; key: string }[] = [
  { id: 'console', label: 'Core', icon: TerminalSquare, key: '1' },
  { id: 'memory', label: 'Memory', icon: Brain, key: '2' },
  { id: 'audit', label: 'Audit', icon: ClipboardList, key: '3' },
  { id: 'repair', label: 'Repair', icon: Wrench, key: '4' },
  { id: 'settings', label: 'Settings', icon: Cog, key: '5' },
  { id: 'runs', label: 'Runs', icon: ListChecks, key: '6' },
];

const THEMES = [
  { id: 'ion', label: 'Ion Azure', color: '#38b6ff' },
  { id: 'holographic', label: 'Holographic Cyan', color: '#00f0ff' },
  { id: 'sovereign', label: 'Sovereign Gold', color: '#f2ca50' },
] as const;

function ThemeDots() {
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem('reo-theme') || 'sovereign'; } catch { return 'sovereign'; }
  });
  useEffect(() => {
    if (theme === 'ion') document.documentElement.removeAttribute('data-theme');
    else document.documentElement.setAttribute('data-theme', theme);
    try { localStorage.setItem('reo-theme', theme); } catch { /* ignore */ }
  }, [theme]);
  return (
    <div className="theme-dots" role="group" aria-label="Theme">
      {THEMES.map((t) => (
        <button key={t.id} type="button" className={`theme-dot${theme === t.id ? ' is-active' : ''}`}
          style={{ background: t.color }} title={t.label} aria-label={t.label} aria-pressed={theme === t.id}
          onClick={() => setTheme(t.id)} />
      ))}
    </div>
  );
}

function TopClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(id);
  }, []);
  const dateStr = now.toLocaleDateString([], { weekday: 'short', month: 'short', day: '2-digit', year: 'numeric' }).toUpperCase();
  return (
    <div className="titlebar__timewrap" aria-label="Current time">
      <span className="titlebar__clock">{now.toLocaleTimeString([], { hour12: false })}</span>
      <span className="titlebar__date">{dateStr}</span>
    </div>
  );
}

function TitleBar() {
  const agent = useHud((s) => s.agent);
  const conn = useHud((s) => s.conn);
  const privacy = useHud((s) => s.settings?.privacy_mode);
  const name = useHud((s) => s.settings?.assistant_name) || 'Reo';
  const hasWindow = useHud((s) => s.hasWindow);
  const hides = useHud((s) => s.canBackground && (s.settings?.background?.keep_running ?? true));
  const closeLabel = hides ? 'Close the window (Reo keeps running in the background)' : 'Close and quit Reo';
  const killKey = useHud((s) => s.hotkeys.kill);
  const view = useHud((s) => s.view);
  const setView = useHud((s) => s.setView);
  const pending = useHud((s) => s.approvals.length);
  const open = useHud((s) => s.selfheal.faults.filter((f) => f.status === 'open' || f.status === 'proposed').length);
  const wake = useHud((s) => s.integrations?.wake);
  const online = conn === 'online';
  useEffect(() => { document.title = name.replace(/\./g, ''); }, [name]);
  return (
    <header className="titlebar">
      <div className="titlebar__brand pywebview-drag-region">
        <span className="wordmark" aria-label={name}><i aria-hidden="true" /><Scramble text={name} /></span>
        <span className="titlebar__tag">ARC INTELLIGENCE</span>
        <span className="chip-s chip-s--quiet" title="Kill switch: cancels every run and denies pending approvals">Stop · {killKey}</span>
      </div>

      <nav className="topnav" aria-label="Primary">
        {NAV.map(({ id, label, key }) => (
          <button key={id} className={`topnav__item${view === id ? ' is-active' : ''}`} aria-current={view === id ? 'page' : undefined} onClick={() => setView(id)} title={`${label} (Ctrl+${key})`}>
            {view === id && <i aria-hidden="true" />}
            <span>{label}</span>
            {id === 'repair' && open > 0 && view !== 'repair' && <b className="topnav__badge" aria-label={`${open} faults`}>{open}</b>}
            {id === 'console' && pending > 0 && view !== 'console' && <b className="topnav__badge" aria-label={`${pending} approvals waiting`}>{pending}</b>}
          </button>
        ))}
      </nav>

      <div className="titlebar__right">
        <div className="chips" role="status">
          <span className={`chip-s chip-s--${online ? 'ok' : 'bad'}`}><i aria-hidden="true" />{online ? 'Online' : 'Offline'}</span>
          <span className={`chip-s chip-s--${online ? agent : 'bad'}`}><i aria-hidden="true" />{online ? STATE_TEXT[agent] : 'No link'}</span>
          {privacy && <button className="chip-s chip-s--btn" onClick={() => setView('settings')} title="Privacy mode — change in Settings">{PRIVACY_TEXT[privacy]}</button>}
          {wake && wake.state !== 'off' && (
            <button className={`chip-s chip-s--btn chip-s--${wake.state === 'error' || wake.silent ? 'bad' : wake.state === 'listening' ? 'wake' : 'quiet'}`} onClick={() => setView('settings')}
              title={wake.silent ? 'The microphone is sending silence — it may be muted' : wake.state === 'error' ? wake.error : `Listening for "${name.replace(/\./g, '')}" on ${wake.device || 'the microphone'} — audio stays on this machine`}>
              <i aria-hidden="true" />{wake.silent ? 'Mic silent' : wake.state === 'listening' ? `Say "${name.replace(/\./g, '')}"` : wake.state === 'error' ? 'Mic error' : 'Wake starting'}
            </button>
          )}
        </div>
        <ThemeDots />
        <TopClock />
        {hasWindow && (
          <div className="winctl">
            <button onClick={() => send({ type: 'window.control', action: 'minimize' })} aria-label="Minimize"><Minus size={14} aria-hidden="true" /></button>
            <button onClick={() => send({ type: 'window.control', action: 'toggle_maximize' })} aria-label="Maximize or restore"><Square size={12} aria-hidden="true" /></button>
            <button className="winctl__close" onClick={() => send({ type: 'window.control', action: 'close' })} aria-label={closeLabel} title={closeLabel}><X size={14} aria-hidden="true" /></button>
          </div>
        )}
      </div>
    </header>
  );
}

function ConnectionBanner() {
  const conn = useHud((s) => s.conn);
  const attempt = useHud((s) => s.attempt);
  if (conn === 'online') return null;
  const text = conn === 'connecting' ? 'Connecting to core…'
    : conn === 'rejected' ? 'This window is not authorised for the running core. Close it and start the app again.'
    : `Core offline — reconnecting (attempt ${attempt})`;
  return <div className={`banner banner--${conn}`} role="alert"><WifiOff size={14} aria-hidden="true" />{text}</div>;
}

/** Speak finished replies with the system voices when enabled (FR-V3). */
function useSpeech() {
  const spoken = useHud((s) => s.lastSpoken);
  const enabled = useHud((s) => s.settings?.voice.speak ?? false);
  const chosen = useHud((s) => s.settings?.voice.tts_voice || s.integrations?.default_voice || '');
  useEffect(() => {
    if (!enabled || !spoken || typeof window.speechSynthesis === 'undefined') return;
    window.speechSynthesis.cancel();
    const plain = spoken.text.replace(/[*`#]/g, '').slice(0, 1200);
    const utterance = new SpeechSynthesisUtterance(plain);
    // Use the same voice as the wake reply. Browser voice names carry the person's name ("Microsoft George …").
    const person = /Microsoft (\w+)/.exec(chosen)?.[1];
    const match = person ? window.speechSynthesis.getVoices().find((v) => v.name.includes(person)) : undefined;
    if (match) utterance.voice = match;
    window.speechSynthesis.speak(utterance);
  }, [enabled, spoken, chosen]);
}

export function App() {
  const view = useHud((s) => s.view);
  const setView = useHud((s) => s.setView);
  const agent = useHud((s) => s.agent);
  const theme = useHud((s) => s.settings?.theme);
  const onboarded = useHud((s) => s.settings?.onboarding_complete);
  const settingsLoaded = useHud((s) => s.settings !== null);
  useSpeech();
  useEffect(() => {
    const el = document.documentElement;
    const saved = (() => { try { return localStorage.getItem('reo-theme'); } catch { return null; } })();
    const active = saved || theme || 'sovereign';
    if (active !== 'ion') el.setAttribute('data-theme', active);
    else el.removeAttribute('data-theme');
  }, [theme]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!e.ctrlKey || e.altKey) return;
      const nav = NAV.find((n) => n.key === e.key);
      if (nav) { e.preventDefault(); setView(nav.id); }
      else if (e.key === '.') { e.preventDefault(); send({ type: 'run.cancel' }); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [setView]);
  useEffect(() => { if (view !== 'console') document.getElementById('view-root')?.focus({ preventScroll: true }); }, [view]);
  if (settingsLoaded && !onboarded) return <Onboarding />;

  return (
    <div className={`app app--${agent}`}>
      <Backdrop />
      <div className="frame" aria-hidden="true"><i /><i /><i /><i /></div>
      <a className="skip" href="#view-root">Skip to content</a>
      <TitleBar />
      <ConnectionBanner />
      <div className="body">
        <div id="view-root" className="view-root" tabIndex={-1}>
          {view === 'console' ? <Console /> : view === 'memory' ? <MemoryView /> : view === 'audit' ? <AuditView /> : view === 'repair' ? <RepairView /> : view === 'runs' ? <RunsView /> : <SettingsView />}
        </div>
      </div>
      <footer className="statusbar" aria-label="Shortcuts">
        <div className="statusbar__keys">
          {NAV.map(({ id, label, key }) => (
            <button key={id} className={`statusbar__key${view === id ? ' is-active' : ''}`} onClick={() => setView(id)}>
              <kbd>{key}</kbd> {label}
            </button>
          ))}
          <span><kbd>Ctrl+.</kbd> Stop</span>
        </div>
        <span className="statusbar__tag">AUTONOMOUS OPERATING ASSISTANT</span>
      </footer>
    </div>
  );
}
