import '@fontsource/plus-jakarta-sans/400.css';
import '@fontsource/plus-jakarta-sans/500.css';
import '@fontsource/plus-jakarta-sans/600.css';
import '@fontsource/plus-jakarta-sans/700.css';
import '@fontsource/playfair-display/400-italic.css';
import '@fontsource/playfair-display/500-italic.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/500.css';
import '@fontsource-variable/bricolage-grotesque';
import '@fontsource/figtree/400.css';
import '@fontsource/figtree/500.css';
import '@fontsource/figtree/600.css';
import './styles.css';
import './night.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { MiniBar, MiniToast } from './Mini';
import { ErrorBoundary } from './ErrorBoundary';
import { connect } from './socket';
import { useHud } from './store';

// The mini bar windows load this page with ?mini=bar or ?mini=toast (see reo/core/minibar.py).
const mini = new URLSearchParams(window.location.search).get('mini');
if (mini) document.documentElement.classList.add('is-mini');

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      {mini === 'bar' ? <MiniBar /> : mini === 'toast' ? <MiniToast /> : <App />}
    </ErrorBoundary>
  </StrictMode>,
);
// A handle for inspecting or exercising the display from the developer console. It only reaches this
// window's own view state; it cannot send anything to the core.
Object.assign(window, { __reoHud: useHud });
connect();
