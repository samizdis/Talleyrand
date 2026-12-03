// Newsreader, served from this origin rather than Google Fonts, so opening the
// app tells no third party about it. The two files carry the optical-size and
// weight axes the design uses, upright and italic; the sans text is the
// system stack and needs no download.
import '@fontsource-variable/newsreader/opsz.css';
import '@fontsource-variable/newsreader/opsz-italic.css';
import './index.css';

import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import { initAutosaveSubscriptions } from './services/autosaveSubscriptions';
import { initAnalytics } from './services/analyticsConsent';

// Initialize autosave subscriptions before rendering
initAutosaveSubscriptions();

// Analytics loads here and nowhere else, and only for a visitor who already
// accepted it. Everyone else reaches the banner with no tag on the page.
initAnalytics();

const root = ReactDOM.createRoot(document.getElementById('root') as HTMLElement);

root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
