# KU Connect

Kampala University's AI enquiry assistant and student community platform.
Built phase by phase from the *KU Connect Consolidated Master Specification*.

**Status:** Phases 1 (foundation), 2 (design system and shell), 3 (accounts), 4 (knowledge base), 5 (importer and templates) 6 (AI service layer and chat API) 7 (chat frontend and widget) and 8 (feedback, knowledge gaps and support tickets) delivered. See the status sections below.

## Architecture

```text
Browser ──► Vercel (static frontend, /frontend)
              │  rewrite: /api/*  (same-origin for the browser, so cookies are first-party)
              ▼
            Render web service (Django + DRF, Gunicorn)  ──► Render PostgreSQL
              │                                          └─► Render Key Value (Redis)
              └─ later: Celery worker (Phase 11/16), WebSockets (Phase 19, direct to Render)
```

Why the rewrite: iOS Safari blocks third-party cookies, so a frontend on one domain
calling an API on another would break login on iPhones. Proxying `/api/*` through Vercel
keeps session and CSRF cookies first-party. Vercel rewrites do **not** carry WebSockets, so
in Phase 19 the socket connects straight to the Render domain using a short-lived ticket.

## Local setup

```bash
cp .env.example .env              # set SECRET_KEY etc.
docker compose up --build         # Django, Postgres, Redis, Celery worker
```

Without Docker: create a venv, `pip install -r requirements-dev.txt`, run a local
PostgreSQL, set `DATABASE_URL`, then `python manage.py runserver`.

### REQUIRED first step: create the initial migration

The custom `User` model ships without a generated migration (it could not be generated
in the build environment). Run once, review, and commit:

```bash
python manage.py makemigrations accounts
git add apps/accounts/migrations && git commit -m "Add accounts migrations"
```

Then:

```bash
python manage.py migrate
python manage.py createsuperuser          # gets the SUPERADMIN role
black . && ruff check --fix .             # first-time formatting so CI passes
pytest --cov
```

Django admin is at `/django-admin/` (configurable with `DJANGO_ADMIN_URL`). Health check:
`GET /api/v1/health/`.

## Deploy the backend on Render

1. Push the repo to GitHub.
2. In Render: **New > Blueprint**, select the repo (uses `render.yaml`).
3. Set the `sync: false` variables: `ALLOWED_HOSTS` (your `*.onrender.com` host),
   `CSRF_TRUSTED_ORIGINS` (`https://<your-vercel-domain>`), `CORS_ALLOWED_ORIGINS`,
   and AI keys when Phase 6 starts.
4. Deploy. `build.sh` installs, collects static files and migrates. Confirm
   `https://<api-host>/api/v1/health/` returns `success: true`.

Free-tier caveats: the free web service sleeps when idle (slow first request) and free
Postgres expires after 30 days. Use paid plans for anything real. Check `render.yaml`
fields against Render's current Blueprint docs on first deploy.

## Deploy the frontend on Vercel

1. In Vercel: **Add New > Project**, import the repo, set **Root Directory** to `frontend`,
   Framework Preset **Other**, no build command.
2. Edit `frontend/vercel.json`: replace `ku-connect-api.onrender.com` with your real Render host.
3. Deploy, open the site, and the status line should read "Backend connected".

A strict Content-Security-Policy is added in Phase 2 once the real assets are known.

## Project layout

```text
config/            settings (base, dev, test, prod), urls, wsgi, asgi, celery
apps/core/         response envelope, exception handler, health, request-id, log redaction
apps/accounts/     custom User model with roles (profiles and auth flows: Phase 3)
apps/*             scaffolded for later phases (knowledge_base, chatbot, conversations, support, analytics)
frontend/          static frontend deployed on Vercel
```

## Phase 1 status

Delivered: Django project with split settings, PostgreSQL via `DATABASE_URL`, Redis cache
and Celery configuration, DRF with envelope responses and safe error handling (no stack
traces to clients), secure-by-default permissions, throttling configuration, request IDs and
credential-redacting logs, production security settings that fail fast when unsafe, health
endpoint, Docker and Compose, Render blueprint, Vercel config, CI workflow, tests.

**Not yet verified:** the build environment had no network, so Django could not be
installed. The Python files pass a syntax check only. Tests, `manage.py check`, formatting
and the Render and Vercel deployments have **not** been run. Run the steps above and fix
anything they surface before approving Phase 1.

Known limitations: admin throttle tier arrives with roles in Phase 3; HSTS starts at one
hour and should be raised after HTTPS is confirmed; `gunicorn` serves WSGI until Phase 19
switches to an ASGI server for WebSockets.

## Phase 2 status: design system and app shell

Frontend files (all in `frontend/`, plain HTML, CSS and ES modules, no build step):

```text
css/variables.css   design tokens, light/dark/system themes (brand colours are PLACEHOLDERS)
css/base.css        reset, typography, focus, reduced motion
css/components.css  glass and neumorphic components, forms, badges, tabs, toast, dialog, states
css/layout.css      responsive app shell: top bar, sidebar/drawer, content, context panel, bottom nav
css/landing.css     public landing page
js/                 api, theme, ui (toast, dialog, drawer), nav, icons, shell, pwa, config
index.html          landing page (pre-launch, no call-to-action buttons until chat exists)
404.html offline.html manifest.json sw.js images/
dev/gallery.html dev/shell.html   development-only previews: DELETE the dev folder before launch
templates/404.html templates/500.html   Django error pages for non-API URLs
```

Navigation items are listed in `js/nav.js` with the phase in which each page ships. Only items
with `phase <= SHIPPED_PHASE` (`js/config.js`) render, so there are no dead links. Raise
`SHIPPED_PHASE` as pages are built. To use official branding, replace `images/ku-logo.svg`, the
PNG icons, and the `--brand-*` tokens.

Verified in headless Chromium: no horizontal overflow and no JavaScript errors at 375, 820,
1440 and 1920 px in light and dark; drawer, theme persistence and dialog work. **Not yet
tested:** real iOS Safari and Android Chrome devices, screen-reader walkthrough, Lighthouse
scores, and the installed-PWA flow. Run these on real devices after deploying.

Deferred on purpose: strict Content-Security-Policy (added once all assets are final), chat UI
(Phase 7), real icons for the manifest beyond the placeholder monogram.

## Phase 3 status: accounts, authentication and roles

API (all under `/api/v1/auth/`, JSON envelope, session cookies, CSRF enforced on every unsafe request):

```text
GET  csrf/ session/ me/
POST register/ login/ logout/ verify-email/ resend-verification/
POST password-reset/ password-reset/confirm/ password-change/ guest/
```

- **Registration** always creates a `STUDENT`; role, staff and superuser flags in the payload are ignored.
- **Email verification** is required to sign in when `EMAIL_VERIFICATION_REQUIRED=True` (default). Links
  are signed, expire after 3 days, and are tied to the email address. Resend and reset requests give the
  same answer whether or not the address exists and have a 60 second per-address cooldown.
- **Brute-force protection:** 5 failed sign-ins per account and IP lock that pair for 15 minutes
  (`LOGIN_MAX_ATTEMPTS`, `LOGIN_LOCKOUT_SECONDS`); auth endpoints are also limited per IP (`THROTTLE_AUTH`).
  Campus networks share IPs, so keep `THROTTLE_AUTH` generous.
- **Client IP:** `X-Forwarded-For` is ignored unless `NUM_PROXIES` is set (it is forgeable). With Vercel in
  front of Render the chain is probably 2 proxies, but check the real headers before setting it.
- **Roles and permissions:** `apps/accounts/roles.py`, `permissions.py` (`IsAdminRole`, `IsStaffRole`,
  `IsKnowledgeManager`, `IsAcademicReviewer`, `IsModeratorRole`, `IsStudentRole`, `GuestOrAuthenticated`,
  `role_required(...)`). Administrator roles get the higher `THROTTLE_ADMIN` tier.
- **Guests:** `POST guest/` gives a session-bound guest id with no account or stored history.
- **Audit log:** append-only `AuditLog` (registration, verification, password reset and change, role and
  active-status changes in Django admin). Sensitive keys are masked. Only superusers can change roles in admin.
- **Email:** sent synchronously for now (console backend in dev, SMTP in production). It moves to Celery in Phase 11.

Frontend pages: `/login`, `/register`, `/forgot-password`, `/reset-password`, `/verify-email`, `/account`.

**Setup you must do:** run `python manage.py makemigrations accounts` again (new models and the
`email_verified` field), commit, then `migrate`. Set `FRONTEND_URL`, `CSRF_TRUSTED_ORIGINS` and the
`EMAIL_*` variables on Render. Choose an email provider (any SMTP service) and a sender domain.

**Verified here:** the auth pages were tested in headless Chromium against a mocked API (error display,
field errors, focus, CSRF header, redirect safety, offline message, no overflow 320 to 1440 px). **Not
verified:** the Django code itself (no network to install Django), so none of the 50-odd backend tests
have run. Run `pytest` and send me the failures.

Not in this phase: Terms and Privacy pages and a consent checkbox (needed before launch under the Data
Protection and Privacy Act, 2019), student profile editing (Phase 17), live chat (Phase 7).

## Phase 4 status: knowledge base

Models: `Category`, `KnowledgeSource`, `FAQ`, `KnowledgeArticle`, `KnowledgeVersion` (app `knowledge_base`).
Manage content in **Django admin** (`/django-admin/`) or through the API; the custom admin dashboard is Phase 9.

**Workflow** (`services.py`): `DRAFT -> PENDING_REVIEW -> VERIFIED -> PUBLISHED`, plus `EXPIRED` and `ARCHIVED`.

| Action | From | To |
|---|---|---|
| submit / reject | draft / pending | pending / draft (reject needs a reason) |
| verify | pending | verified (records who and when) |
| publish / unpublish | verified / published | published / verified |
| reopen | expired | pending |
| archive / restore | any / archived | archived / draft |

Rules that protect accuracy:
- **Public means:** published, verified date set, review date today or later, effective date reached,
  and not demo content (`KNOWLEDGE_ALLOW_DEMO`, always off in production). One queryset, `.public()`.
- The **database refuses** a published record without a verification date and a review date.
- **Editing the text** (question, answer, title, content, category, language, effective date) of a
  verified, published or expired record sends it back to `PENDING_REVIEW` and clears its verification.
  Keywords and priority can change without losing the live status.
- **Placeholders** such as `[VERIFIED EMAIL]` or `[Date]` block verification and publication, and are
  rejected in CSV imports.
- Clients cannot set status, verifier, version or demo flag; they are discarded on every save.
- Only knowledge managers (`SUPERADMIN`, `ADMIN`, `KNOWLEDGE_ADMIN`) change content; other staff roles
  can read management data. Every change is written to the audit log and every content change keeps a
  version snapshot. Only draft or archived records can be deleted.
- A duplicate (same question in the same language, not archived) is refused by both the service and a
  database constraint.

**API** (`/api/v1/knowledge/`):

```text
public (no login):  search/?q=&language=&category=&limit=
                    public/faqs/  public/faqs/{public_id}/  public/articles/  public/articles/{slug}/
                    public/categories/
manage (staff read, knowledge managers write):
                    faqs/ articles/ categories/ sources/            (CRUD, filters: status, category,
                    language, q, due_for_review=1, ordering)
                    faqs/{public_id}/transition/   body: {action, reason?, review_date?}
                    faqs/{public_id}/versions/
                    faqs/import/ (CSV upload, dry_run, partial)     faqs/export/ (CSV)
```
Public responses expose `public_id`, never database ids, and include the source, department and
verified date for the "Why this answer?" card.

**Search** (`retrieval.search_public`): PostgreSQL full-text search over published content. First every
term must match; if nothing does, any significant term may match and hits are marked `strict=False`
so Phase 6 can apply a stricter confidence threshold. English uses the `english` configuration (indexed);
Kiswahili uses `simple` (no stemming, not indexed, fine at this size).

**CSV import** creates DRAFT records only. All-or-nothing unless `partial`; duplicates are skipped and
never overwritten; maximum 1 MB and 1000 rows. Exports neutralise cells that could run as spreadsheet formulas.

**Commands:** `python manage.py seed_categories` (structure only, safe in production) and
`python manage.py expire_knowledge`. Schedule the second daily (a Render Cron Job, or Celery beat in Phase 11).
Public queries already ignore overdue records, so nothing stale is served even if the job has not run.

**Setup you must do:** `python manage.py makemigrations knowledge_base`, commit, `migrate`, then
`python manage.py seed_categories`.

**Verified here:** syntax only. No network to install Django, so none of the 140 backend tests have run
(the search tests need PostgreSQL, which CI provides). Run `pytest` and send me the failures.

## Phase 5 status: Markdown importer, demo data and knowledge templates

**Two-person rule (added now):** whoever last changed the wording of a record cannot verify it. The
system records this as `content_edited_by`; the same person may still submit, archive or publish.
Keywords and priority changes do not count as editing the wording. Keep
`KNOWLEDGE_REQUIRE_SEPARATE_VERIFIER=True` in production. A one-person test environment can set it to
`False`; the rule needs at least two active users with a knowledge manager role.

**The 16 templates** live in `knowledge/` (AI_RULES, UNIVERSITY_PROFILE, ADMISSIONS, FACULTIES,
PROGRAMMES, TUITION_FEES, PAYMENT_METHODS, CAMPUSES, CONTACTS, ACADEMIC_CALENDAR, ACCOMMODATION,
SCHOLARSHIPS, ICT_SERVICES, LIBRARY, STUDENT_AFFAIRS, FAQ) plus `knowledge/README.md` describing the
format. They contain 71 records (56 articles, 15 FAQs); all but one still carry `[VERIFIED ...]`
placeholders and so cannot be verified or published until a department fills them in.
`AI_RULES.md` is not imported as knowledge; it is the source for the system prompt in Phase 6.

```bash
python manage.py seed_categories
python manage.py import_knowledge --actor <username> --dry-run     # validate first
python manage.py import_knowledge --actor <username>               # creates DRAFT records
```

Importer behaviour (`markdown_import.py`):
- Every `##` heading is one record; `type: faq` or `article` in the front matter decides which.
- Only DRAFT records are created. It never verifies or publishes, and ignores any status written in the file.
- Placeholders import as drafts (`--skip-placeholders` leaves them out). They block verification.
- Re-importing is safe. Unchanged records are untouched; drafts are updated in place; facts the file
  does not state (keywords, dates, priority) are left as they are.
- **Live content is never overwritten silently.** If a verified, published or expired record differs from
  the file it is skipped and reported. `--allow-review-changes` submits the new text as a new version,
  which takes the record off the public site until a different manager verifies it.
- A file with any error imports nothing; other files still import. Duplicate titles within a file are errors,
  duplicates across files are skipped with a warning, identical text under different titles is flagged.
- Source and department come from the front matter and are attached to each record. Every record
  gets a version snapshot and an audit entry noting the file name.

**Demo data:** `python manage.py seed_demo_knowledge` creates 9 FAQs and 2 articles, every title starting
with `DEMO:` and every answer saying it is not official. They are flagged `is_demo`, so they appear only
where `KNOWLEDGE_ALLOW_DEMO` is on (development and tests). The command refuses to run in production, and
`--remove` deletes them anywhere. The Kiswahili demo sentence should be checked by a fluent speaker.

**Setup you must do:** `python manage.py makemigrations knowledge_base` again (new `content_edited_by`
field), commit, `migrate`.

**Verified here:** the Markdown parser was run against all 16 templates and a set of edge cases, with
the Django imports stubbed (no errors, 71 records, no duplicate titles). Everything that touches the
database, the importer commands and the 180-odd backend tests has **not** been run; send me the
`pytest` failures.

## Phase 6 status: AI service layer and chat API

**Pipeline** (`apps/chatbot/orchestrator.py`):
`validate -> language -> intent -> context -> retrieve -> score -> decide -> generate -> safety and fact checks -> save`

- **Verified only.** Retrieval uses `search_public`, so drafts, unreviewed, expired and demo content (unless
  allowed) can never reach an answer.
- **Support score** (`grounding.py`): how much of the question the best record covers, with synonyms
  (cost/price = fee, payment = pay) and stemming. It is a relative signal, not a probability of being correct.
  Thresholds (default 0.75 / 0.5 / 0.3) are editable in admin.

| Band | What happens |
|---|---|
| high | Answer from the verified record (model-phrased if a provider is set, otherwise the record's own text) |
| medium | Same, plus a short "Does this answer your question?" line |
| low | No guess: lists related verified topics, asks for more detail, offers a person |
| very low / nothing found | Honest "no verified information" message and a hand-over offer |

- **Follow-ups.** "How much does it cost?" uses the topic of the previous grounded answer, weighted lower than the
  new words. With no earlier topic it asks which programme or topic is meant.
- **Hallucination guard.** Any email, link or number of three or more digits in a model answer must appear in the
  sources or the question; otherwise the answer is replaced by the verified text. One- and two-digit numbers and
  names are not checked (the prompt forbids inventing them).
- **Prompt-injection defence, in layers:** obvious attempts are refused before any model call; knowledge text
  is sanitised and passed as delimited data; the system prompt says sources are data; model output is blocked if it
  contains credentials or a stretch of the system prompt. Intent detection is rule-based on purpose.
- **Providers** (`providers.py`, no Django imports): OpenAI Chat Completions (also any compatible server via
  `OPENAI_BASE_URL`, covering local models), Google Gemini, and a Fallback that returns verified text. One retry on
  timeouts, rate limits and 5xx. Errors never contain keys. No model name is defaulted: set `OPENAI_MODEL` or
  `GEMINI_MODEL`, or leave `AI_PROVIDER=none` for verified answers only.
- **Provider down:** a strong verified match is still returned from the record; weaker matches get the standard
  "temporarily unable to reach the AI service" message with a hand-over offer. A bug anywhere in the pipeline also
  ends in that message, never a server error.
- **Kiswahili:** questions are answered from Kiswahili records. If only English exists, the English verified text is
  shown with a Kiswahili note; official wording is never machine-translated. The Kiswahili canned replies need review
  by a fluent speaker.
- **Cache:** answers are cached for `cache_seconds` per question, keyed on the exact record versions and prompt, so
  editing a record or the prompt invalidates it. Follow-ups and regeneration skip the cache.
- **Not in this phase:** support tickets and the knowledge-gap list (Phase 8), analytics events (Phase 9), personalised
  answers from a student profile (Phase 12). Messages keep the band and `grounded` flag that Phase 8 will aggregate.

**AI settings** (admin, one row): enabled, provider, model, temperature, max length, thresholds, fallback message,
supported languages, system prompt, history length, cache. Only a super administrator can change them; every change is
audited (the prompt as a hash and length only). Keys stay in the environment. `AIProviderLog` records each provider call
(provider, model, success, error kind, latency, token counts) with no message text.

**Chat API** (`/api/v1/chat/`, guests need `POST /api/v1/auth/guest/` first):

```text
POST message/                         {message, session_id?} -> {session, user_message, assistant_message}
GET  sessions/?q=&category=           own conversations only (search title and message text)
GET  sessions/{id}/  PATCH (rename)  DELETE
GET  sessions/{id}/messages/          oldest first, paginated
POST sessions/{id}/regenerate/        same rules, cache bypassed
```
Responses never include scores, provider names, database ids or internal metadata. Conversations belong to one
user or one guest session; staff and administrators cannot read them through the API. Chat is rate limited per
person (default 20/min) with a looser per-IP cap (120/min) for shared campus networks. Deleting a conversation or
a user deletes the messages. The admin shows session metadata only.

**Setup you must do:** `python manage.py makemigrations chatbot conversations`, commit, `migrate`. Then choose a
provider: set `AI_PROVIDER` and the matching key and model in the environment (never in the repo).

**Verified here:** the language, intent, injection, grounding, prompt and provider modules: 119 tests run and pass,
including real HTTP calls against a local fake server and the confidence band for each scenario question in the
orchestrator tests. **Not verified:** everything that needs Django or PostgreSQL (orchestrator, API, models, admin;
about 90 tests). The OpenAI and Gemini request formats were written from documentation I know, not tested against the
live services. Run `pytest`, send me the failures, and try one real question with your key.

## Phase 7 status: chat frontend and embeddable widget

Pages (static, on Vercel): `/chat` (full chat with history) and `/embed` (compact chat for the widget). Code:
`js/chat.js` (controller), `js/chat-view.js` (safe DOM builders), `css/chat.css`, `widget.js`.

- **Chat:** guest session starts automatically (`/auth/guest/`), or the signed-in session is used. Welcome message
  with 7 quick questions that send real questions to the API. Messages appear instantly, with a typing indicator,
  then the answer. Enter sends, Shift+Enter adds a line, and the box grows. 1000 character limit.
- **Answers:** safe formatting only (paragraphs, bullet and numbered lists, bold); assistant text is never inserted
  as HTML. Grounded answers show the source card (source, department, verified date) and **Why this answer?**
  listing every record used. Copy, and Regenerate on the latest answer only.
- **History:** recent chats, search, delete (with confirmation), reopen by clicking or by link (`/chat?s=...`).
  On phones it is the slide-out menu.
- **Errors:** no connection, rate limit, validation and expired guest session each give a clear message; failed sends
  offer Try again without duplicating the message.
- **Landing page:** a working "Ask KU AI" button; the navigation entry now points to `/chat`.
- **Widget:** add `<script src="https://YOUR-CHAT-DOMAIN/widget.js" defer></script>` to the university website. A round
  button opens the chat in an iframe (full screen on phones); Escape or the close button closes it.

**Widget set-up you must do:** `vercel.json` currently allows `/embed` to be framed only by itself
(`frame-ancestors 'self'`) and forbids framing everywhere else, so the widget will not show on another site
until you replace it with the university website origins, for example
`frame-ancestors 'self' https://www.example.ac.ug`. Safari and some other browsers block third-party cookies, so
the widget only keeps its guest session if the chat is hosted on a subdomain of the university website
(for example `chat.example.ac.ug`). Without that it works in browsers that allow third-party cookies.

**Not in this phase, on purpose:** thumbs up/down feedback and "report incorrect answer" (the feedback API arrives in
Phase 8, so no dead buttons), a "Contact KU support" button (tickets, Phase 8), renaming a chat (the API supports it;
the control is not built), voice (Phase 15), file attachments. Guest conversations are not carried over when a
person signs in.

**Verified here:** 34 checks in headless Chromium against a mocked API: guest start, sending, the source card,
copy, regenerate, history search and delete, retry after errors, expired guest session, opening a chat by link,
assistant HTML shown as text, no overflow from 320 to 1440 px in light and dark, and the widget (open, close,
Escape from inside the chat, full screen on a phone). **Not verified:** real iOS Safari and Android devices, a screen
reader, and the live backend (this phase has not run against the real API).

## Phase 8 status: feedback, knowledge gaps and support tickets

**Widget set-up done:** `/embed` may now be framed by `www.ku.ac.ug`, `ku.ac.ug` and `eportal.ku.ac.ug` (edit
`frontend/vercel.json` to change). For Safari, host the chat on a subdomain such as `chat.ku.ac.ug`. The two
addresses are also in settings (`UNIVERSITY_WEBSITE_URL`, `STUDENT_PORTAL_URL`) for the Action Center (Phase 14).

### Feedback
Thumbs up or down under every answer. Thumbs down asks for a reason: Incorrect, Outdated, Incomplete, Not relevant,
Didn't understand, Other; the person can then contact support. One rating per person per answer; changing it updates it.
`POST /api/v1/feedback/` (own answers only). Comments have personal details removed. Feedback never trains a model.
`GET /api/v1/feedback/review/` (knowledge managers) shows each reported answer with the question, the sources used and the
reason, and **no identity**. The reviewer sees the exchange because the person chose to report it; the Django admin shows
counts and reasons only.

### Knowledge gaps
Every enquiry the assistant cannot answer (very low or low support) is counted as a **knowledge gap**: the question
(emails, phone numbers, student numbers and passwords removed), how many times it was asked, how many times it was later
answered, average support score, first and last asked, a suggested category, and a status (NEW, UNDER_REVIEW, RESOLVED,
IGNORED). Greetings, refusals, hand-over requests and clarifying questions are not gaps; regenerating an answer does not count
twice. No person is linked to a gap.
- **Create FAQ from a gap** (admin action or `POST /api/v1/knowledge/gaps/{id}/create-faq/`) drafts a FAQ with the question and
  a `[VERIFIED ANSWER]` placeholder, so it cannot be published until someone writes and verifies a real answer. An existing
  FAQ with the same question is linked instead of duplicated.
- Publishing the FAQ resolves the gap. A resolved gap that is asked again reopens as NEW. An ignored gap stays ignored.
- `GET /api/v1/knowledge/gaps/` (staff read; filters status, language, category, q, ordering), `PATCH .../review/` (managers).

### Support tickets (`/api/v1/support/`)
- **Handing over:** when the assistant cannot help, the chat shows **Contact KU support**, always available under the
  box too. The form asks who should handle it (or lets KU choose), subject, details, and, for guests, name and email.
  Optional student number (not verified). An "include this chat" box is on by default; if it is off, the conversation is not
  even linked to the ticket. Guests get a confirmation by email; signed-in users track tickets at `/support`.
- **Numbers** look like `KU-2026-000123`, issued under a lock so they never repeat.
- **Routing:** keyword rules choose the department (Admissions, Finance, ICT Support, Academic Registrar, Library,
  Accommodation, Student Affairs, General). Only when the rules tie or find nothing may a configured AI model suggest one (it
  must answer with a valid department or it is ignored). Staff can always change the department. The person can also choose.
- **Staff summary:** built from rules, not a model, so it cannot invent anything: category, the issue, the recent
  questions, what verified information was or was not provided, and the current state. Passwords, PINs, tokens and keys are removed.
- **Statuses:** OPEN, IN_PROGRESS, WAITING_FOR_STUDENT, RESOLVED, CLOSED (closed is final). A student reply reopens a
  waiting or resolved ticket. Resolved tickets close automatically after `TICKET_AUTO_CLOSE_DAYS` (7).
- **Priority:** requesters may only say LOW or NORMAL; staff set HIGH or URGENT. The queue is ordered by priority, then age,
  and shows ticket age.
- **Who sees what:** students see only their own tickets and public replies; they never see internal notes, the system
  summary or the conversation excerpt. Staff see tickets of the departments they belong to and tickets assigned to them;
  administrators see all. Assignees must be staff of the department (or administrators).
- **Email:** confirmation to the requester (number and subject only, never the description), a notice to the assigned person,
  else the department address, else its members, else `SUPPORT_NOTIFY_EMAIL`; updates and public replies to the requester;
  student replies to staff. Internal notes are never emailed. Sent directly for now (moves to the worker in Phase 11).
- **Limits:** 10 tickets an hour per person or guest session and 60 per IP.
- Staff work tickets through the API and Django admin actions (assign to me, in progress, resolved) until the dashboard in
  Phase 9. Every change is recorded in the ticket history and the audit log.

**Setup you must do:** `python manage.py makemigrations knowledge_base conversations support`, commit, `migrate`; then
`python manage.py seed_departments` and, in the admin, add each department's staff members (and an email if the office
has a shared mailbox). Set `SUPPORT_NOTIFY_EMAIL` and the `EMAIL_*` variables. Schedule `python manage.py close_resolved_tickets`
daily.

**Verified here:** privacy redaction (14 tests) and department routing (13) run and pass, 146 pure-Python tests in all.
Browser tests against a mocked API: the earlier 34 chat and widget checks plus 24 new ones (feedback, the ticket dialog for
guests and signed-in users, validation errors, rate-limit message, a 320 px phone, the requests page, replies, closed
tickets), all passing. They found and fixed a see-through dialog. **Not verified:** everything that needs Django and PostgreSQL
(about 140 new tests: tickets, feedback, gaps, admin). Run `pytest` and send me the failures.

Not in this phase: guest ticket tracking page (guests follow up by email), a staff dashboard (Phase 9), Kiswahili wording for the
new screens, attachments on tickets.

## Phase 9 status: PARTIAL (work stopped here)

Built: analytics backend (`apps/analytics`: overview, questions, chats, ai-performance, knowledge-health, tickets; real queries,
no message text or identities, 60 second cache, administrators and knowledge managers only) with about 25 tests that have **not been
run**; the dashboard page `/admin/dashboard` (11 key figures, SVG charts, lists, per-section error recovery); the Django admin is
reachable on the same site through Vercel rewrites (`/django-admin/`, `/static/`).

**Known open bug:** in the browser test (`tools/qa/qa_dash.py`) the dashboard page scrolls sideways at every width (126 to 210 px of
overflow, including at 1440 px). Something in the panels is wider than its container; it has not been found. The access gate
(students see an access message, no data requested) and the global `[hidden]` rule were fixed and pass.

Not built in this phase: knowledge management screens (FAQ and article editor with the review workflow, CSV import, categories),
knowledge gaps screen, ticket queue and ticket detail for staff, feedback review screen, AI settings screen (and its API), user
management, audit log viewer, live conversations beyond the counts table. Until then staff use the Django admin and the API.
