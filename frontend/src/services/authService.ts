import { clearApiKeys } from '../client';
import { AUTH_MODE, BACKEND_CONFIG } from '../config/constants';
import { researchGenerationService } from './researchGenerationService';
import { clearTokens } from './tokenStorage';

const RESEARCH_URL = window.location.origin + '/research';

export class AuthService {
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
