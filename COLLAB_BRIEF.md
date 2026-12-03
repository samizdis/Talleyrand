# Brief — making this fork work for two people

Written 2026-12-02 by Sam's launchpad session, for a build session in this repo.
It lives on the `selfhost-local` branch because the work builds on that branch.

**Basis:** a read of the backend on `selfhost-local` (data model, auth, save
path, sharing, the generation runtime's header) and the README. The app was not
run, and the frontend was only skimmed. Anything marked *unverified* needs
checking before you build on it.

## What Sam wants

Sam and a friend collaborate on projects. Today that runs through Claude Code
sessions and GitHub repos. He wants a shared place for **thinking**: questions
and answers they can both see, flag for each other, and build a shared
vocabulary ("ontology") in. He has this fork of Talleyrand with his own
self-hosting changes and wondered about building it out into that tool.

Agreed direction so far: use Talleyrand for exploring questions together; keep a
plain-markdown notes repo as the place decisions land, because Claude Code
sessions can read a repo and cannot read this app's database.

**Not yet known:** whether the friend is comfortable with GitHub and Claude Code,
or mostly contributes ideas. Ask; it decides how much has to happen inside this
app.

## What the code does today

- **Stack.** FastAPI backend (Python 3.13, PDM), MongoDB, React + Vite frontend.
  MIT licence, © Sage Future. Upstream is `Sage-Future/Talleyrand` and is
  actively developed.
- **A case is one MongoDB document** (`features/graph/models.py`): the question
  tree (`nodes`, `edges`), each question's content (`nodeContents`: query,
  answer, model, highlights, `loved_at`, `resolved_at`, selections, sources),
  the brief, attached documents, pending suggestions, declined questions, read
  history. Capped at 15 MB.
- **One owner per case.** Every repository query is scoped by `userId`. There is
  no membership.
- **No authorship anywhere.** Questions, highlights, hearts and declines do not
  record who made them. Those signals steer the suggester, per case.
- **Saves are whole-case snapshots** with an optimistic `revision`. A stale save
  gets HTTP 409 and the client reloads (`test_revision_conflict.py`). Built for
  one person with two tabs or devices.
- **Server-side generation.** One process-global, in-memory manager owns running
  jobs, a per-user queue and per-case event channels
  (`features/research/generation/manager.py`). Results persist as job records and
  are folded into reads and saves (`overlay.py`). Jobs survive the browser
  closing; they do not survive a server restart.
- **Sharing** is a `shared` flag giving a read-only link. A reader can copy the
  case and continue: a fork, with no merge back.
- **Model API keys** live in each user's browser and travel with each request.
  The server stores none.
- **Auth.** Upstream: Google OAuth, with an optional email allowlist
  (`EMAIL_WHITELIST_ENABLED`, `EMAIL_WHITELIST`). This branch adds
  `AUTH_MODE=local`: no sign-in, one fixed account handed to anyone who can reach
  the server, and a compose file that binds to `127.0.0.1` for exactly that
  reason.

## Three levels of "collaborative"

### Level 0 — no code: share an instance
Two ways, with different trade-offs:

| | Shared local account | Google sign-in, two allowlisted emails |
| --- | --- | --- |
| Setup | `AUTH_MODE=local` behind a login you add in front (reverse-proxy password, or a private network) | Upstream's Google mode with `EMAIL_WHITELIST` |
| Workspace | One, fully shared: both see and edit every case | Separate; cross-reading only by share link and copy |
| Identity | None | Real, per person |
| Risk | Local mode has no access control of its own. Exposed without a front door, anyone owns the workspace | Needs a Google Cloud OAuth client |

The shared account is the quickest way to find out whether they want this at
all. Its limit: two people editing the same case at once will hit 409s.
**Unverified: what the client does with unsaved local changes when it gets a
409.** Find out before recommending this for real use; if the loser's edit is
dropped, say so.

### Level 1 — named people, shared cases, flags (the build)
Build on **Google mode**, which already has real identities, not on local mode.

1. **Membership.** Add `member_ids` to the case. Access becomes "owner or
   member". The repository class is the single place queries are scoped, which
   helps, but other things are keyed by user too: `exists()`, job records, the
   per-user job queue, stream tickets, rate limits. List every `user_id` use
   before designing; each needs a decision.
2. **Inviting.** Owner adds a collaborator by email, limited to the allowlist.
   Nothing fancier.
3. **Authorship.** Record who asked each question and who made each highlight,
   heart and decline. Show initials. Old cases have none; treat missing as
   unknown, never as the current user.
4. **Read state per person.** `read_history` is a case-level list today. Shared,
   it would mark a question read for both when one has read it. Key it by user.
5. **Flags.** "Flag this question for <person>", with open and done states, and
   a view of "flagged for me" across cases. This is the feature Sam named.
6. **Signals.** Decide whether hearts, highlights and declines steer the
   suggester jointly or per person. Start jointly: it is simplest and matches
   "shared ontology". Record the author either way so it can change later.
7. **Saving.** Keep whole-case saves and the revision check. Soften collisions
   instead of redesigning: show who else has the case open, and use the existing
   per-case event channel to tell other viewers the case changed so they reload
   promptly. Fix whatever the 409 investigation finds.
8. **Keys.** A generation job runs on the key of whoever started it. No change.

Keep every change additive: new optional fields with defaults, as the codebase
already does ("defaults keep old documents parseable"). Follow upstream's
conventions (pinned Python and Node versions, PDM, tests beside the code).
Launchpad's house style does not apply here: no Netlify site, no codenames.

### Level 2 — live co-editing
Both typing in one case at once would mean replacing whole-case saves with
per-question operations. That is a rewrite of the save path and the overlay.
**Out of scope.** Two people do not need it.

## The cost of forking deeper

Upstream is moving. Membership touches the data shapes and most endpoints, so
every upstream change in those files becomes a merge to resolve. Mitigations:
keep changes additive, rebase on upstream often, and consider asking Sage whether
they would take multi-user cases upstream (their announcement invites GitHub
issues). Raise this with Sam before starting Level 1; it is his call.

## The shared ontology

The app has no glossary concept. Options, cheapest first:
- Attach the glossary as a **case document**. Attached documents are fed to the
  model, so every answer in that case is written with the shared vocabulary in
  view. *Unverified: whether a document can be edited in place or must be
  re-uploaded.*
- Keep the glossary in the notes repo and attach the current copy when starting
  a case.
- Later, if it earns it: a workspace-level document shared by all cases.

## The bridge to the notes repo

Conclusions need to reach the repo, where the agents can read them. The app has
JSON export and "one-click Markdown reports". *Unverified: whether the report is
generated by a model or assembled deterministically.* If it is model-written,
add a plain deterministic export (questions, answers, status, highlights, who
flagged what) for committing. Start with a download the owner commits by hand;
automate only if they use it.

## Hosting

Sam's questions: his VPS is underpowered, maybe a second one is needed, and why
not Netlify?

- **Netlify can host the frontend.** It is a static site.
- **Netlify cannot host the backend as it stands.** The backend is one
  long-running process that keeps generation jobs, queues and event channels in
  memory and streams results to browsers. Netlify Functions are short-lived and
  share no memory between calls. Moving there means rewriting the generation
  runtime.
- **MongoDB is not something Netlify offers.** Upstream uses MongoDB Atlas, which
  has a free tier.

So the realistic shapes are:

| Shape | Notes |
| --- | --- |
| Everything on one machine with `docker-compose.selfhost.yml` | Simplest. MongoDB is the heavy part. **Check the CPU first:** MongoDB 5 and later need AVX on x86, and containers on older or budget hosts die with "illegal instruction". `grep -c avx /proc/cpuinfo` should not print 0. |
| Split, as upstream does | Frontend on Netlify (or Render static), backend on a small always-on service, database on Atlas free. No VPS at all. A host that sleeps when idle will interrupt in-flight jobs, so the backend wants an always-on plan. The frontend must be rebuilt if the API address changes, and cross-origin settings (`CORS_ORIGINS`, cookies) need care. |
| A second small VPS just for this | Same as the first row, on a machine with enough memory. |

Measure before choosing: bring the stack up, note memory in use with one case
open and one generation running. No figures here are measured.

## Suggested order

1. Answer the hosting question with a measurement on Sam's VPS (AVX, memory).
2. Level 0 with the shared account behind a login, so both can try it this week.
3. Investigate the 409 behaviour and the report export.
4. Talk to Sam about upstream divergence, then design Level 1 from a full list
   of `user_id` uses.
5. Deterministic export to the notes repo.

## Open questions for Sam
1. Is the friend technical? (See "What Sam wants".)
2. Shared account or two Google accounts for the trial?
3. Where should it run?
4. Is he willing to carry a deeper fork, or should Level 1 wait on a conversation
   with Sage?
