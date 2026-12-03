// A self-hosted build serves the API from the page's own origin (nginx proxies
// /backend/), so the address comes from the browser rather than being baked in
// at build time — the port can then change without a rebuild.
const sameOrigin = import.meta.env.VITE_BACKEND_SAME_ORIGIN === 'true';

// Helper to determine if we should use secure protocols (https/wss)
const isSecure = sameOrigin
  ? window.location.protocol === 'https:'
  : import.meta.env.VITE_IS_SECURE === 'true';

// Backend URL without protocol (e.g., "localhost:8000" or "api.example.com")
const backendHost = sameOrigin
  ? window.location.host
  : import.meta.env.VITE_BACKEND_URL || 'localhost:8000';

// How people sign in. Must match the backend's AUTH_MODE: 'google' is the
// hosted service's OAuth flow; 'local' is a self-hosted instance's single
// account, handed out without any identity check; 'password' is a small
// shared instance's fixed accounts, each a username and password.
const configuredAuthMode = import.meta.env.VITE_AUTH_MODE;
export const AUTH_MODE: 'google' | 'local' | 'password' =
  configuredAuthMode === 'local' || configuredAuthMode === 'password'
    ? configuredAuthMode
    : 'google';

// Where the hosted service lives. Canonical addresses and link-preview images
// must be absolute, and are built from this rather than from the origin the
// page happens to be served on — so a preview deployment advertises the real
// site instead of naming itself.
export const SITE_URL = 'https://talleyrand.app';

// The public repository, so a visitor can check the open-source claim, star it,
// or self-host without going looking for it.
export const REPO_URL = 'https://github.com/Sage-Future/Talleyrand';

export const BACKEND_CONFIG = {
  // Full HTTP URL for REST API calls
  BACKEND_HTTP_URL: `${isSecure ? 'https' : 'http'}://${backendHost}/backend`,
  // Full WebSocket URL
  BACKEND_WS_URL: `${isSecure ? 'wss' : 'ws'}://${backendHost}/backend`,
};
