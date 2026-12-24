import { useEffect, useState } from 'react';
import { Brain, ClipboardList, ListChecks, MessageSquare, Minus, Moon, Settings as Cog, Square, Sun, WifiOff, Wrench, X } from 'lucide-react';
import { AuditView } from './Audit';
import { Console } from './Console';
import { Onboarding } from './Onboarding';
import type { ThemeId } from './protocol';
import { usePresenceMode } from './Presence';
import { RepairView } from './Repair';
import { RunsView } from './Runs';
import { SettingsView } from './Settings';
import { send } from './socket';
import { useHud, type View } from './store';
import { resolveLook, useLook } from './theme';
import { MemoryView } from './views/MemoryView';

const PRIVACY_TEXT = { local: 'Local only', hybrid: 'Hybrid', cloud: 'Cloud' } as const;

const NAV: { id: View; label: string; icon: typeof Cog; key: string }[] = [
  { id: 'console', label: 'Talk', icon: MessageSquare, key: '1' },
  { id: 'memory', label: 'Memory', icon: Brain, key: '2' },
  { id: 'runs', label: 'Runs', icon: ListChecks, key: '6' },
  { id: 'audit', label: 'Audit', icon: ClipboardList, key: '3' },
  { id: 'repair', label: 'Repair', icon: Wrench, key: '4' },
  { id: 'settings', label: 'Settings', icon: Cog, key: '5' },
];

/** Light/dark switch: one click always flips what is on screen. "Match Windows" lives in Settings. */
function ThemeButton() {
  const theme = useHud((s) => s.settings?.theme) ?? 'auto';
  const look = resolveLook(theme);
  const next: ThemeId = look === 'ember' ? 'paper' : 'ember';
  const Icon = look === 'ember' ? Moon : Sun;
  const label = look === 'ember' ? 'Dark (Ember)' : 'Light (Paper)';
  return (
    <button type="button" className="iconbtn" onClick={() => send({ type: 'settings.set', patch: { theme: next } })}
      aria-label={`Theme: ${label}. Switch to ${next === 'paper' ? 'light' : 'dark'}`} title={`Theme: ${label} · click to switch`}>
      <Icon size={15} aria-hidden="true" />
    </button>
  );
}

function TopClock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const id = setInterval(() => setNow(new Date()), 15_000);
    return () => clearInterval(id);
  }, []);
  return (
    <time className="titlebar__clock" dateTime={now.toISOString()} title={now.toLocaleDateString([], { weekday: 'long', month: 'long', day: 'numeric' })}>
      {now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
    </time>
  );
}

function TitleBar() {
  const mode = usePresenceMode();
  const privacy = useHud((s) => s.settings?.privacy_mode);
  const name = useHud((s) => s.settings?.assistant_name) || 'Reo';
  const hasWindow = useHud((s) => s.hasWindow);
  const hides = useHud((s) => s.canBackground && (s.settings?.background?.keep_running ?? true));
  const closeLabel = hides ? 'Close the window (Reo keeps running in the background)' : 'Close and quit Reo';
  const view = useHud((s) => s.view);
  const setView = useHud((s) => s.setView);
  const pending = useHud((s) => s.approvals.length);
  const open = useHud((s) => s.selfheal.faults.filter((f) => f.status === 'open' || f.status === 'proposed').length);
  const wake = useHud((s) => s.integrations?.wake);
  const spoken = name.replace(/\./g, '');
  useEffect(() => { document.title = spoken; }, [spoken]);
  return (
    <header className="titlebar">
      <div className="titlebar__brand pywebview-drag-region">
        <span className={`wordmark wordmark--${mode}`} aria-label={`${spoken}, ${mode}`}><i aria-hidden="true" />{spoken.toLowerCase()}</span>
      </div>

      <nav className="topnav" aria-label="Primary">
        {NAV.map(({ id, label, key, icon: Icon }) => (
          <button key={id} type="button" className={`topnav__item${view === id ? ' is-active' : ''}`} aria-current={view === id ? 'page' : undefined}
            onClick={() => setView(id)} title={`${label} (Ctrl+${key})`}>
            <Icon size={15} aria-hidden="true" />
            <span className="topnav__label">{label}</span>
            {id === 'repair' && open > 0 && view !== 'repair' && <b className="topnav__badge" aria-label={`${open} faults`}>{open}</b>}
            {id === 'console' && pending > 0 && view !== 'console' && <b className="topnav__badge" aria-label={`${pending} approvals waiting`}>{pending}</b>}
          </button>
        ))}
      </nav>

      <div className="titlebar__right">
        {wake && wake.state !== 'off' && (
          <button type="button" className={`pill pill--${wake.state === 'error' || wake.silent ? 'bad' : wake.state === 'listening' ? 'ok' : 'quiet'}`} onClick={() => setView('settings')}
            title={wake.silent ? 'The microphone is sending silence — it may be muted' : wake.state === 'error' ? wake.error : `Listening for "${spoken}" on ${wake.device || 'the microphone'} — audio stays on this machine`}>
            <i aria-hidden="true" />{wake.silent ? 'Mic silent' : wake.state === 'listening' ? `“${spoken}”` : wake.state === 'error' ? 'Mic error' : 'Mic starting'}
          </button>
        )}
        {privacy && <button type="button" className="pill pill--quiet" onClick={() => setView('settings')} title="Privacy mode — change in Settings">{PRIVACY_TEXT[privacy]}</button>}
        <ThemeButton />
        <TopClock />
        {hasWindow && (
          <div className="winctl">
            <button type="button" onClick={() => send({ type: 'window.control', action: 'minimize' })} aria-label="Minimize"><Minus size={14} aria-hidden="true" /></button>
            <button type="button" onClick={() => send({ type: 'window.control', action: 'toggle_maximize' })} aria-label="Maximize or restore"><Square size={12} aria-hidden="true" /></button>
            <button type="button" className="winctl__close" onClick={() => send({ type: 'window.control', action: 'close' })} aria-label={closeLabel} title={closeLabel}><X size={14} aria-hidden="true" /></button>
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
  useLook(theme ?? 'auto');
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
      <a className="skip" href="#view-root">Skip to content</a>
      <TitleBar />
      <ConnectionBanner />
      <div className="body">
        <div id="view-root" className="view-root" tabIndex={-1}>
          {view === 'console' ? <Console /> : view === 'memory' ? <MemoryView /> : view === 'audit' ? <AuditView /> : view === 'repair' ? <RepairView /> : view === 'runs' ? <RunsView /> : <SettingsView />}
        </div>
      </div>
    </div>
  );
}
