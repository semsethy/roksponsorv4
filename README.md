# RokSponsor v4

Organizers find sponsors for their events; sponsors get requests they can judge quickly. In v4, FastAPI is the one
backend: business rules, AI, the Telegram bot, background jobs and three AI agents. The frontend is static on Vercel.

```
Organizer / Sponsor
      │
      ▼
Vercel: website (public/, HTML + JS)  ── /api/* ──►  Vercel: backend (backend/, FastAPI; or Render/Docker later)
      │                                                                     ├─ services/    business rules: requests, credits, plans, privacy
      │ sign-in, file upload                                                ├─ graphs/      LangGraph steps for each AI feature
      ▼                                                                     ├─ ai/gateway   every model call: routing, typed output, logging
Supabase (Singapore)                                                        ├─ agents/      matching · inbox screening · follow-ups
  Auth (sign-in) · Storage (files/<org>/…) · Postgres  ◄─────────────────── ├─ jobs + worker  queue in Postgres, schedule
                                                                            └─ Telegram bot  webhook, notifications, desk topics
                                                                                   │
                                                              Gemini (or Claude) ◄─┘
```

**What changed from v3**

| v3 | v4 |
|---|---|
| Rules in SQL functions, the browser read tables directly | Rules in Python (`backend/app/services`). The browser has **no** table access; it signs in and uploads files only |
| Node functions on Vercel (`/api/ai`, bot, notify, cron) | All in FastAPI. Vercel serves static files and forwards `/api` |
| Two places called Gemini | One model gateway: per-task model choice (Gemini or Claude), retries, every call logged in `ai_calls` |
| AI only when someone pressed a button | A job queue and worker, plus three agents that work on their own |
| Realtime subscriptions | The browser polls a cheap `/v1/changes` fingerprint every 15 s |

**The three agents** (`backend/app/agents`)

- **Proactive matching:** when an event is saved or a listing is published, it checks fit (the same rules as Find sponsors), adds embedding similarity, and tells both sides about Strong or Good fits. Organizers see "New matches for your events" on Find sponsors; sponsors see "Events that fit your listing" on their dashboard.
- **Inbox screening:** every new request is scored for the sponsor as soon as it arrives, so the inbox shows the AI score at once. Organizers never see it.
- **Follow-ups:** a request with no change for 4 days gets a polite follow-up drafted for the organizer. It waits on My requests until the organizer edits it and presses Send. Nothing goes to a sponsor without that.

AI drafts, code checks, people decide: fit bands and scores come from code, AI text is checked for invented numbers and wrong company names, and every agent has a code fallback.

## Run it locally

**Everything with Docker** (Postgres, API, worker, web), no Supabase needed:

```sh
docker compose up --build        # http://localhost:5173 · sign in as sokha@demo.roksponsor.app / demo1234
```

Add `GEMINI_API_KEY=…` to a `.env` file next to `docker-compose.yml` for real AI. Without it, AI features fall back to built-in answers.
The demo data has dates relative to when it was made; refresh it with `npm run seed:sql > supabase/demo-seed.sql` and `docker compose down -v`.

**Without Docker:** run Postgres, load `supabase/test/supabase_stub.sql`, `supabase/schema.sql` and the seed, then:

```sh
cd backend && pip install -r requirements.txt
DATABASE_URL=postgresql://… DEV_AUTH=true WORKER_IN_API=true uvicorn app.main:app --port 8000
cd .. && node dev.mjs            # http://localhost:5173, /api → localhost:8000
```

With no backend running, `node dev.mjs` still works in **demo mode** (data in the browser), as before.

## Deploy

Two projects on Vercel from the same GitHub repo, both free on the Hobby plan, plus Supabase:

| Vercel project | Root Directory | What it serves | Settings file |
|---|---|---|---|
| **roksponsor** (website) | *(repo root, leave empty)* | `public/`, the HTML and JS app. `/api/*` is forwarded to the backend | `vercel.json` |
| **roksponsor-api** (backend) | `backend` | FastAPI (`app/main.py`) as one Python function, plus a daily cron | `backend/vercel.json` |

The browser only ever talks to the website's address. `/api/...` is forwarded to the backend, so there's no CORS to set up, and the backend address can change without touching the frontend code.

On Vercel there's no always-on worker. Background jobs (matching, screening, follow-ups, Telegram messages) run every 30 seconds while someone has the app open, and once a day from the cron. For quicker jobs at any time, see step 3, point 4. Later you can move the backend to Render or any Docker host (`render.yaml`, `backend/Dockerfile`) with no code change: only the address in `vercel.json`.

### 1. Supabase
1. Create a project in **Southeast Asia (Singapore)**. The Free plan is fine for testing, but it pauses after 7 days with no use. Use Pro for real users.
2. In the SQL editor, run `supabase/schema.sql`. You can run it again safely later.
3. **Authentication → URL configuration:** set the site URL to your website's address, and add `https://YOUR-SITE/#/signin` as a redirect.
4. **Authentication → SMTP:** before real users, connect your own email sender (Resend or similar).
5. Collect four values:
   - **Project URL:** Project Settings → Data API.
   - **Publishable key** (`sb_publishable_…`) and **secret key** (`sb_secret_…`): Project Settings → API Keys.
   - **Connection string:** the **Connect** button → **Direct** tab → **Transaction pooler** (port 6543). Put your database password in it.
6. Optional demo accounts: `SUPABASE_URL=… SUPABASE_SERVICE_ROLE_KEY=<secret key> node supabase/seed.mjs`. Before launch, hide them:
   `update settings set value = 'false' where key = 'demo_accounts';`

### 2. The backend project (do this first)
1. In Vercel: **Add New → Project**, pick the repo, and set **Root Directory** to `backend`. Vercel detects FastAPI by itself.
2. **Environment Variables** (all explained in `backend/.env.example`):

   | Name | Value |
   |---|---|
   | `DATABASE_URL` | the Transaction pooler string |
   | `SUPABASE_URL` | Project URL |
   | `SUPABASE_ANON_KEY` | publishable key |
   | `SUPABASE_SERVICE_ROLE_KEY` | secret key |
   | `GEMINI_API_KEY` | from Google AI Studio |
   | `APP_URL` | the website's address (step 3), e.g. `https://roksponsor.vercel.app` |
   | `CRON_SECRET` | any long random string |
   | `DB_POOL_MAX` | `3` |
   | `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET` | when you set up the bot |

3. Deploy, then open `https://<backend>.vercel.app/health`. It should show `"ok": true` and `"database": true`. Copy this backend address.

### 3. The website project
1. In `vercel.json` (at the repo root), replace `https://YOUR-BACKEND.vercel.app` with the backend address from step 2, then push.
2. In Vercel: **Add New → Project**, pick the same repo, and leave **Root Directory** empty. The Framework Preset should be **Other**, with no build command; `vercel.json` sets the output to `public`. No environment variables are needed.
3. Deploy, then check two addresses on the website:
   - `https://<website>/` should show the app;
   - `https://<website>/api/health` should show the backend's answer.
4. Optional: for background jobs even when nobody has the app open, make a free job at cron-job.org that calls `https://<backend>/cron/tick` every 5 minutes, with the header `Authorization: Bearer <CRON_SECRET>`.

If you see **404 NOT_FOUND** on the website, the Root Directory is wrong. Check that `vercel.json` and `public/` are at the top of your repo, not inside another folder.

### 4. Telegram bot
Create the bot with @BotFather and add its token to the backend project's environment variables. Then point the bot at the backend:

```sh
curl "https://api.telegram.org/bot<TOKEN>/setWebhook" \
  -d url=https://<backend>.vercel.app/telegram/webhook \
  -d secret_token=<TELEGRAM_WEBHOOK_SECRET> \
  -d 'allowed_updates=["message","my_chat_member"]'
```

## Backend API (all under `/api` from the browser)

| | |
|---|---|
| Session and org | `GET/PATCH /v1/me` · `PATCH /v1/org` · `GET /v1/orgs/{id}` · `POST /v1/telegram/link` · `DELETE /v1/desk` |
| Events and listings | `GET /v1/events/mine`, `/open`, `/{id}` · `POST /v1/events` · `GET /v1/listings`, `/mine`, `/{id}` · `PUT /v1/listings/mine` |
| Requests | `GET /v1/requests`, `/{id}`, `/find` · `POST /v1/requests` (send) · `POST /v1/requests/{id}/open · talk · agree · undo-agree · report · decline · withdraw` |
| Drafts and invites | `GET/PUT/DELETE /v1/drafts/{event}/{listing}` · `GET /v1/drafts` · `GET/POST /v1/invites` |
| Money | `GET /v1/wallet` · `POST /v1/wallet/buy` · `GET /v1/billing` · `POST /v1/billing/plan` · `GET/PUT /v1/budget` |
| Agents | `GET /v1/suggestions` · `POST /v1/suggestions/{id}` · `GET /v1/approvals` · `POST /v1/approvals/{id}/approve · dismiss` |
| AI | `POST /v1/proposals/process` · `/events/describe` · `/match/listings` · `/match/events` · `/requests/suggest-tiers` · `/requests/score` · `/requests/draft-note` · `/reports/draft` · `/requests/draft-decline` · `/listings/draft-from-policy` · `/listings/interpret-requirement` · `/listings/suggest-criteria` · `/ai/chat` |
| Other | `GET /v1/notifications` · `POST /v1/notifications/read` · `GET /v1/changes` · `POST /v1/jobs/tick` · `GET /cron/tick` · `GET /config` · `GET /health` · `POST /telegram/webhook` |

Errors are always `{"error": "plain message"}` and the app shows them as they are.

## Watching cost and quality

Every AI call is a row in `ai_calls` (task, provider, model, prompt version, time, tokens, error, org, job). For example:

```sql
select task, model, count(*), round(avg(ms)) ms, sum(tokens_in) tin, sum(tokens_out) tout, count(*) filter (where not ok) failed
from ai_calls where at > now() - interval '7 days' group by 1, 2 order by 3 desc;
```

`activity` records what happened (requests sent, status changes, suggestions shown, dismissed or acted on, follow-ups sent or edited). That history is what will later teach the product which pitches, tiers and prices get agreed. Failed background work stays visible in `jobs` (`status = 'failed'`, `last_error`).

## Tests

```sh
cd backend && pip install -r requirements.txt -r requirements-dev.txt
PG_TEST_ADMIN="postgresql://postgres@localhost:5432/postgres" pytest
```

The run has 37 tests:
- **AI graphs** with a deliberately imperfect fake model: wrong page numbers, invented needs and numbers, gives that don't exist, limits exceeded. Code must catch every one. Also real PDF, Word and scanned files, and parity between `rules.py` and `fit.js`.
- **The whole backend on a real Postgres:**
  - the browser has no table access, and contacts stay private until two orgs are talking;
  - sending spends credits, and refunds happen once;
  - every status move is checked, and protected fields can't be changed;
  - the Telegram bot links a person and a desk;
  - the worker delivers notifications;
  - matching suggests both sides and never suggests a pair that already has a request;
  - the follow-up agent pauses for approval and never names the wrong company;
  - AI calls are logged with their job;
  - jobs run without a worker (the app's tick and the daily cron), and Vercel's config points at the backend's entrypoint.

## Before launch

- Payments are still **simulated** (`buy_pack`, plan switches). Connect ABA PayWay, Bakong KHQR or Stripe; its webhook should call `money.add_credits`.
- Turn off the demo accounts and set `DEMO_BANNER=false`.
- Rotate any key that was ever shared in a chat or a file (Supabase service role, Gemini, bot token).
- Set up a staging copy (a second Supabase project and Render services, plus Vercel preview deployments) and error tracking (Sentry).
