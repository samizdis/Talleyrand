import { FC, FormEvent, useState } from 'react';
import { Link } from 'react-router';
import { AuthService } from '../services/authService';
import { AUTH_MODE } from '../config/constants';
import { BrandMark } from './BrandMark';
import { useDocumentTitle } from '../hooks/useDocumentTitle';

const LEGAL_LINK =
  'underline decoration-stone-300 underline-offset-2 transition-colors hover:text-stone-600';

const PRIMARY_BUTTON =
  'flex w-full items-center justify-center gap-2.5 rounded-full bg-stone-900 px-6 py-3.5 text-[15px] font-medium text-stone-50 shadow-[0_4px_20px_rgba(28,25,23,0.2)] transition-all hover:-translate-y-0.5 hover:bg-stone-700 hover:shadow-[0_10px_30px_rgba(28,25,23,0.28)] disabled:cursor-not-allowed disabled:bg-stone-300 disabled:shadow-none disabled:hover:translate-y-0';

const FIELD =
  'w-full rounded-xl border border-stone-300 bg-white px-4 py-3 text-[15px] text-stone-900 placeholder:text-stone-400 focus:border-stone-500 focus:outline-none';

const INTRO: Record<typeof AUTH_MODE, string> = {
  google: 'Sign in to open your research workspace.',
  local: 'A self-hosted instance with a single workspace and no accounts.',
  password: 'Sign in to open your research workspace.',
};

/** Username and password form for an instance with fixed accounts. */
const PasswordForm: FC = () => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setIsLoading(true);
    setError(null);
    try {
      // On success the page navigates away, so the button stays busy.
      await AuthService.passwordLogin(username, password);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed. Please try again.');
      setIsLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="mt-8 space-y-3 text-left">
      <input
        type="text"
        name="username"
        aria-label="Username"
        placeholder="Username"
        autoComplete="username"
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        autoFocus
        required
        value={username}
        onChange={event => setUsername(event.target.value)}
        className={FIELD}
      />
      <input
        type="password"
        name="password"
        aria-label="Password"
        placeholder="Password"
        autoComplete="current-password"
        required
        value={password}
        onChange={event => setPassword(event.target.value)}
        className={FIELD}
      />
      {error && (
        <p role="alert" className="px-1 text-[13.5px] leading-relaxed text-red-700">
          {error}
        </p>
      )}
      <button type="submit" disabled={isLoading} className={`${PRIMARY_BUTTON} !mt-5`}>
        {isLoading ? 'Signing in…' : 'Sign in'}
      </button>
    </form>
  );
};

/** One button that leaves for the backend's sign-in endpoint (Google or local). */
const RedirectButton: FC = () => {
  const [isLoading, setIsLoading] = useState(false);
  const isLocal = AUTH_MODE === 'local';

  const handleLogin = async () => {
    setIsLoading(true);
    try {
      await AuthService.initiateLogin();
    } catch (error) {
      console.error('Login error:', error);
      alert('Failed to initiate login. Please try again.');
      setIsLoading(false);
    }
  };

  return (
    <button onClick={handleLogin} disabled={isLoading} className={`${PRIMARY_BUTTON} mt-8`}>
      {!isLocal && (
        <svg className="icon-optical h-5 w-5" viewBox="0 0 24 24" fill="currentColor" aria-hidden>
          <path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" />
          <path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" />
          <path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" />
          <path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" />
        </svg>
      )}
      {isLoading ? 'Opening…' : isLocal ? 'Open workspace' : 'Continue with Google'}
    </button>
  );
};

export const LoginPage: FC = () => {
  useDocumentTitle('Sign in');

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-parchment px-4 font-serif text-stone-800">
      <div className="w-full max-w-sm rounded-2xl border border-stone-200 bg-paper px-8 py-10 text-center shadow-[0_20px_60px_rgba(28,25,23,0.12)]">
        <h1 className="flex items-center justify-center gap-2 text-2xl font-semibold tracking-tight text-stone-900">
          <BrandMark className="text-[26px] text-orange-500" />
          Talleyrand
        </h1>
        <p className="mt-3 text-[15px] leading-relaxed text-stone-500">{INTRO[AUTH_MODE]}</p>
        {AUTH_MODE === 'password' ? <PasswordForm /> : <RedirectButton />}
        {AUTH_MODE === 'google' && (
          <p className="mt-5 text-[12.5px] leading-relaxed text-stone-400">
            By continuing you agree to the{' '}
            <Link to="/terms" className={LEGAL_LINK}>
              terms of service
            </Link>{' '}
            and the{' '}
            <Link to="/privacy" className={LEGAL_LINK}>
              privacy policy
            </Link>
            .
          </p>
        )}
      </div>
      <p className="mt-6 text-[13px] text-stone-400">
        built by{' '}
        <a
          href="https://sage-future.org/"
          target="_blank"
          rel="noopener noreferrer"
          className="underline decoration-stone-300 underline-offset-2 transition-colors hover:text-stone-600"
        >
          Sage
        </a>
      </p>
    </div>
  );
};
