/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Backend host without protocol, e.g. "api.example.com". Defaults to localhost:8000. */
  readonly VITE_BACKEND_URL?: string;
  /** "true" to call the backend over https/wss. */
  readonly VITE_IS_SECURE?: string;
  /** "true" to call the backend on the page's own origin, ignoring the two above. */
  readonly VITE_BACKEND_SAME_ORIGIN?: string;
  /** "google" (default), "local" or "password"; must match the backend's AUTH_MODE. */
  readonly VITE_AUTH_MODE?: string;
  /** Analytics measurement ID. Absent on a deployment that collects nothing. */
  readonly VITE_GA_MEASUREMENT_ID?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
