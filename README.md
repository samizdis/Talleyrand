# Talleyrand

**Ask better questions.**

Research means dozens of open questions, and it's easy to lose the thread. A linear chat only grows — you end up scrolling back and forth to find what you already worked out. Talleyrand keeps every question in one tree, answers each with the whole case in context, and always shows you the next question worth asking. The longer a case runs, the better it understands what you're after.

Free and open source. You bring your own model API key.

**[Try it at talleyrand.app](https://talleyrand.app)** — or read a real case first: [compute governance](https://talleyrand.app/shared/demo-compute-governance) · [moral progress](https://talleyrand.app/shared/demo-moral-progress) · [the Big Five](https://talleyrand.app/shared/demo-big-five) · [free will](https://talleyrand.app/shared/demo-free-will)

## How it works

**Start from a mess, not a blank page.** Type or dictate a stream of thoughts — what you know, what you want to know, notes, doubts, half-formed hunches. Talleyrand turns it into a short brief and your first questions.

**Branch a follow-up from any sentence.** See something worth digging into? Select it and ask. The new question is filed under the one it came from.

**One tree, whole-case context.** Every answer is written with the brief, every other thread, your highlights and your reactions in view. The tree tracks what's waiting, what you've read, and what's settled.

**It proposes what's next, and learns from you.** After each answer it suggests follow-ups, plus big-picture questions that challenge your framing. Accept them, or decline and say why. Every heart, highlight, and decline sharpens what it proposes next.

Also in the box: insight highlights that feed later answers, cross-links between questions, a choice of GPT and Claude models at any thinking level, attached documents for a case or a single question, one-click Markdown reports, read-only share links others can copy and continue, dictation, and server-side generation so closing the tab never loses work in flight.

## What you need to use it

- A Google account (sign-in on talleyrand.app is Google OAuth only). A [self-hosted instance](#self-host-on-your-own-machine) can run without any sign-in instead.
- **An OpenAI API key — required.** It powers the kickstart, suggestions, reports, and summaries.
- An Anthropic API key — optional, for answering with Claude models.

Keys are entered in the app's Settings, kept in your browser, and sent with each request. They are never stored on the server, so a self-hosted instance needs no model API keys of its own.

## Self-host on your own machine

The quickest way to run your own private copy: one command, no Google account, no configuration.

**You need:** Docker Desktop (or Docker Engine + Compose v2).

```bash
git clone https://github.com/Sage-Future/Talleyrand.git && cd Talleyrand
docker compose -f docker-compose.selfhost.yml up -d --build
```

Then open [http://localhost:3000](http://localhost:3000), click **Open workspace**, and add your OpenAI API key in Settings. The first build takes a few minutes; after that it starts in seconds.

What this gives you, and what it deliberately does not:

- **Local only.** The single port is bound to `127.0.0.1`, so nothing is reachable from other machines on your network. MongoDB and the backend are not published at all; the frontend container proxies the API on the same origin.
- **No sign-in.** The backend runs with `AUTH_MODE=local`: there is one account, and whoever can open the page gets it. That is fine on your own machine and exactly why this setup must not be exposed to the internet. To share an instance, give it accounts (next section) or use Google sign-in (the deployment guide below).
- **Your data stays on your disk**, in two Docker volumes: the database, and a session signing key the backend generates on first start. Model API keys are still entered in the app's Settings and kept in your browser, never on the server.

Options go in a `.env` file next to the compose file, or in the environment:

| Variable | Default | Notes |
| --- | --- | --- |
| `TALLEYRAND_PORT` | `3000` | The port on localhost. No rebuild needed. |
| `JWT_SECRET_KEY` | generated | Session signing key, at least 32 characters. Set it only if you want to control it yourself. |
| `LOCAL_USER_EMAIL` | `local@talleyrand.internal` | Every case is stored under this key. Changing it later opens an empty workspace; the old one stays in the database under the old value. |
| `AUTH_MODE` | `local` | `local` or `password` — see the next section. Changing it needs `--build`, because the login page is built for one mode. |
| `AUTH_USERS` | none | The accounts of password mode. |

To stop: `docker compose -f docker-compose.selfhost.yml down`. To wipe all cases and the session key as well: add `-v`. To update: `git pull`, then run the `up -d --build` command again.

To expose it beyond your machine, do not just change the port binding: give it accounts first, as described next, or switch to `AUTH_MODE=google` and follow the deployment guide below. Either puts a real sign-in in front of the database.

### Share it with a few people: username and password accounts

`AUTH_MODE=password` replaces the single open account with a fixed list of accounts, each a username and a password. There is no sign-up, no email and no Google project: the accounts are whatever you list in `AUTH_USERS`.

**1. Make a password hash for each person.** From the `backend` directory, with any Python 3.12 or later (nothing needs installing):

```bash
python3 -m talleyrand.features.auth_password.passwords
```

It asks for a password twice (12 characters or more) and prints one line beginning `scrypt:`. The server stores only these hashes, never a password. Each person can run this themselves and send you the line.

**2. List the accounts.** In the `.env` file next to the compose file:

```
AUTH_MODE=password
AUTH_USERS='{"sam":"scrypt:32768:8:1:…","alex":"scrypt:32768:8:1:…"}'
```

Keep the single quotes. Usernames are lowercase letters, digits, `.`, `_` and `-`.

**3. Rebuild and start.**

```bash
docker compose -f docker-compose.selfhost.yml up -d --build
```

What to know:

- **Each account has its own workspace.** Cases are stored under the username, so renaming an account starts it an empty workspace. A case is private to its owner until they add someone to it (below) or share it by link.
- **The username `local` signs in to the workspace `AUTH_MODE=local` was using**, if you left `LOCAL_USER_EMAIL` at its default, so cases made before switching are not stranded.
- **To change a password or remove someone,** edit `AUTH_USERS` and run `docker compose -f docker-compose.selfhost.yml up -d`. Removing an account ends its sessions straight away. Changing a password does not: a browser already signed in stays signed in, so change `JWT_SECRET_KEY` as well if the old password may have leaked, which signs everyone out.
- **Guessing is rate-limited:** ten attempts per username every five minutes, after which that username is refused until the window passes.
- **Serve it over HTTPS.** Passwords and session tokens cross the network in the clear otherwise. The compose file still binds to `127.0.0.1`; put a TLS-terminating reverse proxy on the same machine in front of that port rather than opening the port itself.

The same mode works on a hosted deployment — see "Deploy as one service" below for the shortest route.

### Work on a case together

With more than one account on an instance, a case can have several people on it. Its owner opens the people button in the case header (or on the case in the list), ticks who to work on it with, and the case appears in those people's lists marked "from *owner*".

- **Everyone on a case reads and edits it alike:** asks questions, accepts and declines suggestions, marks highlights, edits the brief, attaches documents.
- **Changes show up as they happen.** A question someone else asks appears in the tree and its answer streams in for everyone who has the case open. Nothing needs reloading.
- **Working at the same moment is safe.** A case is still saved whole, but a save that finds someone else got there first is merged with theirs and retried, rather than one of the two being dropped. Where two people change the very same field of the same question, the later one stands; highlights are merged one by one. A question deleted by one person stays deleted, along with anything asked beneath it meanwhile.
- **The owner keeps what decides who sees the case:** deleting it, sharing it by public link, and choosing who is on it. Anyone else can leave a case from the same people list.
- **Each person uses their own model API keys,** kept in their own browser. A question is answered with the keys of whoever asked it.
- **Who did what is recorded.** Each question shows who asked it (their initial in the tree, their name above the question), and highlights, hearts and declines remember their author. Questions from before this was recorded show nobody.
- **Read state is each person's own.** An answer someone else has read still shows as unread for you, so the tree tells you what is new since you last looked. Hearts, highlights and declines, on the other hand, steer the answers and suggestions for the whole case.
- **Flag a question for someone.** Under any question, "Flag for *name*" leaves it for that person with an optional note. They see a count on the case-list toggle, a marker on the question in the tree, and a "Flagged for you" list at the top of the case list covering every case they are on. A flag stays open until someone marks it done.
- **See who is here.** A green dot on the people button means someone else has the case open right now; hover for who.
- **Names stay on the case.** A public link, and a copy made from one, carry no account names or flags.
- **Export as Markdown.** Each case in the list has an "Export as Markdown" action next to the JSON export. It writes the case out as a plain document: the brief, every question under its outline number with who asked it, its answer, highlights, flags and cited sources, then the suggestions not taken up and the questions turned down. Nothing in it is model-written, and exporting an unchanged case twice gives an identical file, so it can be committed to a notes repository and diffed.

The people who can be added are the accounts in `AUTH_USERS` (or, with Google sign-in, the addresses on the email whitelist). With `AUTH_MODE=local` there is only one account, and the people button is hidden.

## Run it locally for development

**You need:** Docker Desktop (or Docker Engine + Compose v2), and a Google Cloud account to create OAuth credentials. This is the hosted service's configuration, with the source bind-mounted and hot reload on both halves. The app will not start without Google OAuth configured unless you set `AUTH_MODE=local` or `AUTH_MODE=password` in `backend/.env` (see the self-hosting section above for what those mean) and the matching `VITE_AUTH_MODE` for the frontend.

**1. Clone the repository.**

```bash
git clone https://github.com/Sage-Future/Talleyrand.git && cd Talleyrand
```

**2. Create the `.env` file.** The next steps fill it in.

```bash
cp backend/.env.example backend/.env
```

**3. Generate a `JWT_SECRET_KEY`** and put it in `backend/.env`. It must be at least 32 characters; the server refuses to start otherwise.

```bash
openssl rand -hex 32
```

**4. Set up Google OAuth.**

- Open the [Google Cloud Console](https://console.cloud.google.com/) and select or create a project.
- Go to **APIs & Services → Credentials**.
- Pick an existing OAuth 2.0 Client ID, or create one: **+ Create credentials → OAuth client ID**, application type **Web application**.
- Under **Authorized redirect URIs**, add exactly:
  ```
  http://localhost:8000/backend/oauth/google/callback
  ```
- Save, then copy the client ID and secret into `backend/.env`:
  ```
  GOOGLE_CLIENT_ID=<your client id>
  GOOGLE_CLIENT_SECRET=<your client secret>
  GOOGLE_REDIRECT_URI=http://localhost:8000/backend/oauth/google/callback
  ```

You do **not** need to fill in "Authorized JavaScript origins" — sign-in is a server-side redirect, so Google never checks one.

**5. Start everything.**

```bash
docker compose up
```

Or, to skip the MongoDB logs:

```bash
docker compose up -d
docker compose logs -f backend frontend
```

**6. Open [http://localhost:3000](http://localhost:3000)** and sign in. The frontend runs on :3000, the backend on :8000, and MongoDB on :27017. The four demo cases above are seeded automatically on first start.

**7. Add your OpenAI API key** in the app's Settings, and you're ready to open a case.

To stop: `docker compose down`. To wipe the local database as well: `docker compose down -v`.

**If something goes wrong:** the backend restarts on a loop if its configuration is invalid, and the symptom is a sign-in button that does nothing. Run `docker compose logs backend` — a missing or malformed value is reported by name at the very end. After editing `backend/.env`, recreate the container rather than restarting it; `docker compose restart` does not re-read the file:

```bash
docker compose up -d --force-recreate backend
```

## Deploy as one service

The shortest route to a hosted instance for a few people: one container that serves both the frontend and the API, plus a MongoDB database. One address, no cross-origin settings, no Google project. The root `Dockerfile` builds it; the steps below are for a [Render](https://render.com) web service with a free [MongoDB Atlas](https://www.mongodb.com/atlas) cluster, but any host that runs one always-on container will do.

**The container must be a single instance that never sleeps.** Running answers, their queue and the live stream all live in the server's memory, so a second instance would not see the first one's jobs, and a host that suspends idle services (Render's free plan does, after 15 minutes) kills answers mid-generation.

**1. Database.** Create a free Atlas cluster, in the same region as the service. Add a database user, allow network access from the service (Render lists a service's outbound IP addresses under **Connect**), and copy the connection string.

**2. Service.** Create a Render **Web Service** from the repository with:

| Setting | Value |
| --- | --- |
| Language | Docker |
| Dockerfile Path | `./Dockerfile` (root directory left empty) |
| Instance type | Any paid one; 512 MB is enough |
| Health Check Path | `/backend/health` |

**3. Environment variables.**

| Variable | Notes |
| --- | --- |
| `MONGODB_URL` | The Atlas connection string. |
| `JWT_SECRET_KEY` | `openssl rand -hex 32`. Without it every deploy generates a new one and signs everyone out. |
| `AUTH_USERS` | The accounts, as in [the section above](#share-it-with-a-few-people-username-and-password-accounts): `{"sam":"scrypt:…","alex":"scrypt:…"}`. In a dashboard, enter it without the surrounding single quotes. |
| `AUTH_MODE` | Optional; `password` is the default for this image. It is a build argument as well as a runtime setting, because the login page is built for one mode. Render passes a service's environment variables to the Docker build, so setting it there changes both; elsewhere use `--build-arg AUTH_MODE=…`. |

The server refuses to start until `AUTH_USERS` and a reachable `MONGODB_URL` are set, and says which is wrong at the end of its log.

## Deploy as separate services

This is how talleyrand.app itself runs, with Google sign-in. A deployment is three pieces: a MongoDB database, the backend as a web service, and the frontend as a static site. The instructions below are for [Render](https://render.com), which is what talleyrand.app runs on, but nothing here is Render-specific.

Pick the two public URLs up front — one for the site, one for the API (for example `https://example.com` and `https://api.example.com`). Several settings reference each other, and the frontend must be rebuilt if the API URL changes.

### 1. Database

Render does not offer MongoDB. Create a free cluster on [MongoDB Atlas](https://www.mongodb.com/atlas) (or host your own), allow network access from your backend, and keep the connection string for `MONGODB_URL`.

### 2. Backend — Render Web Service

| Setting | Value |
| --- | --- |
| Root Directory | `backend` |
| Build Command | `pip install "pdm[locked]==2.29.0" && pdm install --prod --frozen-lockfile --no-editable` |
| Start Command | `pdm run start` |

Setting the root directory is required — without it the build commands run at the repository root and fail.

Environment variables:

| Variable | Required | Notes |
| --- | --- | --- |
| `PYTHON_VERSION` | yes | Must match `backend/.python-version` exactly (`3.13.11`). Render's default depends on when the service was created, and this variable takes precedence over the file. |
| `JWT_SECRET_KEY` | yes | A fresh `openssl rand -hex 32`, not the one from your laptop. Min 32 characters. |
| `GOOGLE_CLIENT_ID` | yes | From Google Cloud. |
| `GOOGLE_CLIENT_SECRET` | yes | From Google Cloud. |
| `GOOGLE_REDIRECT_URI` | yes | `https://api.example.com/backend/oauth/google/callback` — the **API** host, not the site host. |
| `AUTH_FAILURE_REDIRECT` | yes | `https://example.com/auth/failure`. Defaults to `localhost:3000`, so a failed login on a live site sends users nowhere useful if you skip this. |
| `CORS_ORIGINS` | yes | `["https://example.com"]`. This is also the allowlist of hosts users may be returned to after signing in, so the site origin must be here or login will fail. |
| `MONGODB_URL` | yes | Your Atlas connection string. |
| `MONGODB_DATABASE` | no | Defaults to `talleyrand`. |
| `EMAIL_WHITELIST_ENABLED` | no | See "Who can sign in" below. |
| `EMAIL_WHITELIST` | no | JSON list, e.g. `["you@example.com"]`. |
| `LOGGING_LEVEL` | no | Defaults to `INFO`. |

In a dashboard, enter list values without shell quotes: `["https://example.com"]`, not `'["https://example.com"]'`.

### 3. Frontend — Render Static Site

| Setting | Value |
| --- | --- |
| Root Directory | `frontend` |
| Build Command | `pnpm install --frozen-lockfile; pnpm run build` |
| Publish Directory | `dist` |

Environment variables — these are read **at build time**, so changing them requires a rebuild:

| Variable | Value |
| --- | --- |
| `NODE_VERSION` | Must match `frontend/.node-version` exactly (`22.21.1`). Render's default depends on when the service was created, and this variable takes precedence over the file. |
| `VITE_BACKEND_URL` | `api.example.com` — the API host, with no protocol and no trailing slash. |
| `VITE_IS_SECURE` | `true` |

Without these the built site calls `localhost:8000` and nothing works.

Then add a **rewrite rule**, or every link other than the home page will 404 — including the share links you send people:

| Source | Destination | Action |
| --- | --- | --- |
| `/*` | `/index.html` | Rewrite |

### 4. Google OAuth for production

In the same Google Cloud project, add your production callback to **Authorized redirect URIs**:

```
https://api.example.com/backend/oauth/google/callback
```

Then publish the OAuth consent screen (**APIs & Services → OAuth consent screen**). While it is in *Testing*, only accounts you have explicitly added as test users can sign in — everyone else sees an access-denied error.

### 5. Who can sign in

By default, **anyone with a Google account can sign in to your instance** and start using your database. For a private deployment, restrict it:

```
EMAIL_WHITELIST_ENABLED=true
EMAIL_WHITELIST=["you@example.com","colleague@example.com"]
```

Each user still pays for their own model usage with their own API key, but they do use your database and your bandwidth.

## Development

### Backend

1. Install [PDM](https://pdm-project.org/en/latest/#installation), then the exact Python named in
   `backend/.python-version` — `pdm python install cpython@3.13.11`. The Docker image and the deployed
   service run that same version, down to the patch. Other versions are untested.

   Avoid `pdm use`: it rewrites `.python-version` to the major.minor only, which silently drops the
   patch pin and lets a later environment be built on a different 3.13.x.
2. Install the environment:

   ```bash
   cd backend
   pdm install
   ```

Re-run `pdm install` whenever the dependencies in `pyproject.toml` or `pdm.lock` change — an environment
built from an older lock will pass tests that fail in Docker and in production.

Lint, format, and test:

```bash
cd backend
pdm lint    # ruff check .
pdm format  # ruff format .
pdm test    # pytest
```

Pre-commit hooks for linting and formatting are installed automatically by `pdm install`.

**VS Code:** after the virtual environment exists, point the editor at it — `⌘⇧P` → *Python: Select interpreter* → *Enter interpreter path* → `⌘⇧.` to show hidden files → `./backend/.venv`.

### Frontend

1. Install [pnpm](https://pnpm.io/installation) and Node 22.21.1. With nvm, `cd frontend && nvm use`
   reads the version from `.nvmrc` and switches for you. pnpm's own version is pinned by the
   `packageManager` field in `package.json` and switches automatically, so it does not matter which
   pnpm you install.
2. Install dependencies:

   ```bash
   cd frontend
   pnpm install
   ```

Build and check formatting:

```bash
cd frontend
pnpm build         # type-check and build; use this instead of pnpm start to verify a change
pnpm format:check
```

When the backend API changes, regenerate the typed client with `pnpm generate-openapi` (the backend must be running).

## Known rough edges

- Every toolchain version is pinned to one exact release: Python and Node in `.python-version` / `.node-version` and in the two `dev.Dockerfile`s, pdm and pnpm in those same images, and `PYTHON_VERSION` / `NODE_VERSION` on each deployed service. A version bump means changing all of them together, or the environments quietly diverge again.
- The Node version is written twice — `frontend/.node-version` for Render and `frontend/.nvmrc` for nvm, which does not read the former. They must hold the same value.
- `docker-compose.yml` deliberately tracks `mongo:8.0` rather than an exact patch. Production is MongoDB Atlas, which applies 8.0 patches on its own schedule, so a floating local tag stays closer to production than a frozen one would.
- Nothing runs the test suite automatically. There is no CI, and the deploy build command does not run `pdm test`, so a broken test only shows up when someone runs it by hand.
- The frontend bundle is shipped as a single chunk and is larger than it needs to be.

## License

MIT — see [LICENSE](LICENSE).

Built by [Sage](https://sage-future.org/).
