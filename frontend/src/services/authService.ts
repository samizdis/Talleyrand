import { clearApiKeys } from '../client';
import { AUTH_MODE, BACKEND_CONFIG } from '../config/constants';
import { researchGenerationService } from './researchGenerationService';
import { clearTokens, setTokens } from './tokenStorage';

const RESEARCH_URL = window.location.origin + '/research';

/**
 * Where to land after signing in: the page a 401 interrupted (?next_url=), or
 * the workspace. Only ever a page of this app — the parameter comes from the
 * address bar, so anything pointing elsewhere is ignored.
 */
function landingUrl(): string {
  const requested = new URLSearchParams(window.location.search).get('next_url');
  if (!requested) return RESEARCH_URL;
  try {
    return new URL(requested).origin === window.location.origin ? requested : RESEARCH_URL;
  } catch {
    return RESEARCH_URL;
  }
}

export class AuthService {
  /**
   * Sign in with a username and password (AUTH_MODE=password). Unlike the
   * redirect flows below, the tokens come straight back in the response.
   * Resolves once the browser is on its way into the app; rejects with a
   * message fit to show the user.
   */
  static async passwordLogin(username: string, password: string): Promise<void> {
    let response: Response;
    try {
      response = await fetch(`${BACKEND_CONFIG.BACKEND_HTTP_URL}/auth/password/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
    } catch {
      throw new Error('Could not reach the server. Check your connection and try again.');
    }
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(
        typeof body?.detail === 'string' ? body.detail : 'Sign-in failed. Please try again.'
      );
    }
    const data = await response.json();
    setTokens(data.access_token, data.refresh_token);
    // A full page load, so the app starts from the new session's tokens.
    window.location.assign(landingUrl());
  }

  /**
   * Leave for the backend's sign-in endpoint. Either way the browser comes
   * back to nextUrl with a one-time code that AuthContext exchanges for tokens.
   */
  static async initiateLogin(): Promise<void> {
    // Get next_url from URL params if available (for redirect after 401)
    const urlParams = new URLSearchParams(window.location.search);
    const nextUrl = urlParams.get('next_url') || RESEARCH_URL;
    const next = `next_url=${encodeURIComponent(nextUrl)}`;

    const redirectUrl =
      AUTH_MODE === 'local'
        ? // A self-hosted instance: the backend hands out its one account.
          `${BACKEND_CONFIG.BACKEND_HTTP_URL}/auth/local/login?${next}`
        : // The backend sets the oauth_state cookie (first-party on its own
          // domain) and redirects to Google.
          `${BACKEND_CONFIG.BACKEND_HTTP_URL}/oauth/google/redirect_url?${next}`;
    window.location.href = redirectUrl;
  }

  /**
   * End the session on this device: detach the live answer stream, forget the
   * session tokens and the model API keys, then leave for the login page by a
   * full page load, so no case content survives in memory for whoever sits
   * down next.
   *
   * This forgets the tokens; it cannot revoke them. The server has no
   * revocation, so a token already copied elsewhere stays usable until it
   * expires.
   */
  static signOut(): void {
    researchGenerationService.close();
    clearTokens();
    clearApiKeys();
    window.location.assign('/login');
  }
}
