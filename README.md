# Table Tennis Station — V4 Local Upgrade

A local-development MVP for Table Tennis Station. This release keeps the supplied logo and uses a shared dark/soft-pink theme for player and administrator screens.

## Included

- Next.js App Router + TypeScript frontend.
- FastAPI backend with SQLAlchemy and a local SQLite database.
- Player registration and player/admin sign-in separation.
- Terms & Conditions and Privacy Policy pages (starter templates; organisation review required).
- Player directory, tournament records, 12-month rolling calendar, match records, live arena polling, ranking points table, player comparison bars, and player strength/weakness graphs.
- Player-only profile-photo uploads with image validation, resizing, and private photo access.
- Player-authored performance strengths and improvement notes, readable by that player and administrators.
- Tournament entry registration, admin-generated AI seeding, single-elimination and round-robin fixtures, and automatic knockout winner advancement.
- Admin-only endpoints for managing player skill ratings, adding players, tournaments, events, matches, and changing the demo ranking rule.
- Password hashing and signed login tokens.
- Regional date and number formatting for English (US/UK), Bengali, Spanish, French, and Japanese.
- Database-aware `/api/health` readiness check and visible frontend API connection errors.
- Motion-enhanced interface, with reduced-motion accessibility support and sponsor opportunity categories.
- Alembic-managed database schema, durable SQLite settings, and production configuration checks.

## V4 fixes

- Wrapped the main JSX return in a clear parenthesised block to make the page structure easier to edit safely.
- Fixed a backend match-creation bug that passed the `status` field twice when constructing a match record.
- Match updates now ignore omitted/null fields instead of accidentally clearing existing values.
- Added `/terms` and `/privacy` pages so the links in registration and the footer do not lead to 404 pages.
- Added this consolidated Windows setup guide.

## Requirements

- Python 3.11 or 3.12 recommended.
- Node.js 20.9+ (Node.js 22 LTS recommended).
- Internet access for the first installation of packages.

## Windows setup — follow in order

Extract this ZIP into a new folder, for example `D:\Table-Tennis-Station-v4`. Open that extracted `table-tennis-station` folder in VS Code.

### 1. Backend terminal

In VS Code choose **Terminal → New Terminal**. Run:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `py -3.12` is not available but `py --version` works, use `py -m venv .venv` instead.

### 2. Initialize the database schema

For a new database, run:

```powershell
.\.venv\Scripts\alembic.exe upgrade head
```

For an existing V4 database created before this player-features release and with no Alembic version row, back it up and mark the existing V4 schema as the initial migration, then apply the new migration:

```powershell
.\.venv\Scripts\alembic.exe stamp 078cba1ef505
.\.venv\Scripts\alembic.exe upgrade head
```

Do not use `stamp` on an empty database. If Alembic already tracks the database, run only `alembic upgrade head`. Back up the database before applying migrations.

### 3. Create your administrator account

Open a **second** VS Code terminal using **Terminal → New Terminal**. It starts in the project root; run:

```powershell
cd backend
$env:ADMIN_NAME="Station Administrator"
$env:ADMIN_EMAIL="put-your-own-email-here@example.com"
$env:ADMIN_PASSWORD="Choose-A-Private-Password-At-Least-12"
.\.venv\Scripts\python.exe -m app.create_admin
```

Replace the email and password values with your own. Do not send your password, API keys, or `.env` contents to anyone. Keep this terminal separate from the running server terminal.

This command is for initial administrator provisioning. After signing in, use **Administration → Account Security** to change the admin email or password; the current password is required to save changes.

### 4. Start the backend

Use the first terminal. If it is not already in `backend`, run `cd backend`. Then run:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Keep this terminal open. Check `http://127.0.0.1:8000/api/health` and `http://127.0.0.1:8000/docs` in your browser.

### 5. Install and start the frontend

Open a **third** VS Code terminal and run:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Keep this terminal open. Visit `http://localhost:3000`.

The checked-in `frontend\.env.local.example` shows the local API URL. For a public deployment, set `NEXT_PUBLIC_API_URL` to the backend's public HTTPS base URL before building the frontend (for example, `https://api.example.com`). This value is embedded in the frontend at build time; `127.0.0.1` is only suitable when the browser and backend are on the same computer.

To use the same preview data as the Vercel app from the local frontend, set `frontend/.env.local` to `NEXT_PUBLIC_API_URL=http://localhost:3000` and `DEV_API_PROXY_TARGET=https://table-tennis-station-api-preview.onrender.com`. The Next.js development server proxies local `/api/*` requests to the preview backend. Restart the frontend after changing these values. Local actions will then read and write shared preview data instead of the local SQLite database.

Set the backend's `FRONTEND_ORIGINS` to a comma-separated list of the exact frontend origins allowed to call the API, such as `https://station.example.com`. The API health endpoint returns HTTP 200 after `SELECT 1` succeeds against the configured database and HTTP 503 when the database is unavailable.

The regional selector changes date and number formatting only. The interface text remains English; translations and a language switch are not included yet. The interface includes animated entrances, hover feedback, and a sponsor-category panel near the footer; operating-system reduced-motion preferences are respected.

## Player photos, performance notes, and tournament fixtures

Players can upload a JPEG, PNG, or WebP profile photo (maximum 5 MB) in **Player Settings**. The backend validates and re-encodes each image as WebP, capped at 1024 × 1024 pixels. Photo files are stored under `backend/uploads/players/` and are excluded from Git. The photo endpoint is authenticated and returns only the signed-in player's own image. For deployment, mount a durable private volume at this directory and include it in encrypted backups; ephemeral hosting disks will not preserve uploads across redeployments.

Players can edit their own strengths and improvement notes in **Performance**. Only the player and administrators can retrieve these notes. They are never sent to the AI provider.

Any signed-in player account can register for an upcoming tournament from its tournament card until fixtures are generated or the start date arrives. Signed-out visitors see a sign-in action. Administrators select single-elimination or round-robin format and generate the fixtures from singles tournament cards. Doubles/team entries are recorded as individual player registrations; partner/team assignment is managed by the organiser, and AI draws currently support singles only. The AI recommends only the seed order, based on pseudonymous entrant references, ranking position/points, and a whitelisted player category. It is not given player names, contact details, photos, or performance notes. Deterministic server code creates the actual draw; completed knockout results advance winners automatically. Fixtures may be regenerated only while every generated match remains scheduled.

To enable AI seeding, add a private OpenAI key and optional model override to `backend/.env` (copy from `backend/.env.example`):

```env
OPENAI_API_KEY=your-private-server-side-key
OPENAI_MODEL=gpt-4.1-mini
```

Keep the key only on the backend; never place it in a `NEXT_PUBLIC_*` setting or commit it. The model service receives the pseudonymous seed data described above. If the key is missing or the provider fails, the API reports an error and does not create or replace fixtures.

## Database

For local use, SQLite is stored at `backend/tabletennis.db`. SQLite foreign-key checks, write-ahead logging, and a busy timeout are enabled. The schema is versioned with Alembic; run `alembic upgrade head` before starting a new database. Production mode refuses SQLite and requires PostgreSQL, using a URL such as `postgresql+psycopg://USER:PASSWORD@HOST:5432/DBNAME`. URL-encode special characters in credentials. Store database credentials only in deployment secrets, and enable automated encrypted backups with a tested restore process.

## Production configuration

Set `APP_ENV=production`, a private random `SECRET_KEY` of at least 32 characters, `DATABASE_URL` for the production database, and `FRONTEND_ORIGINS` to the exact HTTPS frontend origin(s), without paths or wildcards. The API refuses to start in production when the signing key or allowed origins are missing or unsafe. The API adds security headers and disables API response caching. The frontend `NEXT_PUBLIC_API_URL` must be the public HTTPS backend URL at build time.

Password registration requires at least 12 characters. Password hashes are versioned PBKDF2-SHA256 with unique salts; existing legacy hashes remain verifiable. Use a TLS-terminating reverse proxy or managed platform, and configure request-rate limits there for login and registration. Never expose the development secret or SQLite database file to the internet.

## Free global preview (Vercel + Render)

The root `render.yaml` defines a **free preview**, not production hosting. Render currently spins down free web services after 15 minutes without traffic, and a wake-up can take about a minute. Its free Postgres database expires after 30 days and is deleted after the grace period if not upgraded. Free service files are ephemeral, so player photos may disappear on restarts, deploys, and idle spin-downs. Do not use this setup for real player data or tournaments.

1. Push this folder to a GitHub repository. The root `.gitignore` excludes local environment files, the SQLite database and its sidecar files, uploads, virtual environments, and build output.
2. In Vercel, import the repository, set **Root Directory** to `frontend`, and deploy. Add `NEXT_PUBLIC_API_URL` as a Production environment variable once the Render API URL is known. Redeploy after changing it; Next.js embeds this value during the build.
3. In Render, create a Blueprint from the same repository and select the root `render.yaml`. When prompted for `FRONTEND_ORIGINS`, enter the exact Vercel HTTPS origin, with no path or trailing slash (for example, `https://your-project.vercel.app`). The API and database use Render's default region.
   The backend's `backend/.python-version` pins Render to Python 3.13 for the currently pinned Pydantic dependencies.
4. Copy the Render API service's HTTPS URL into Vercel's `NEXT_PUBLIC_API_URL`, save it for Production, and redeploy. Verify `https://<render-api-host>/api/health` returns HTTP 200 and test registration/sign-in from the Vercel site.
5. To provision the production administrator, temporarily allowlist your current IP in the Render Postgres network settings, then run `.\.venv\Scripts\python.exe -m app.provision_render_admin` from PowerShell in `backend`. The tool securely prompts for the Render external PostgreSQL URL and new administrator password, verifies the URL targets Render PostgreSQL, and requires explicit confirmation. Never paste either secret into chat or commit it. Remove the external IP allowlist entry when done. The Render URL is automatically adapted to the installed psycopg 3 driver.

### Recover a lost administrator password

This reset changes only the password of an existing administrator. It will not create an account, promote a player, or change the administrator email.

1. Temporarily allowlist your current IP in the Render Postgres network settings.
2. From PowerShell in `backend`, run `.\.venv\Scripts\python.exe -m app.reset_admin_password`.
3. Enter the Render **external** PostgreSQL URL at the hidden prompt, then enter the existing administrator email and a new password twice. The script requires the `RESET` confirmation and refuses non-Render URLs, SQLite, and non-admin accounts.
4. Remove the external IP allowlist entry and sign in using the new password.

The database URL and password are entered interactively and are not written to a file or printed. Never send either value in chat.

Set `OPENAI_API_KEY` only in Render's backend environment if AI fixture seeding is required. The free Render service may be suspended for unusually high outbound traffic, including external API usage. Never put this key in a Vercel `NEXT_PUBLIC_*` variable.

## Important limitations — not yet a production federation system

- The live arena currently refreshes stored records by polling the API; it is not a true WebSocket push-scoring system.
- AI fixture seeding is available only for singles entrants. Doubles/team roster support, court/time-slot scheduling, email verification, password reset, detailed audit logs, and fine-grained staff roles are not implemented.
- Ranking points are a configurable demonstration rule, not an official table-tennis ranking formula. Do not publish official rankings until the responsible federation approves the methodology and data.
- The calendar displays events entered by an administrator; it does not invent an official annual calendar.
- The legal pages are starter text and must be reviewed and approved by the organisation before public registration.
- This repository provides production configuration checks, security headers, and database migrations, but a deployable service still requires hosting, TLS, a managed production database, backups/restore verification, proxy rate limits, monitoring/alerting, and reviewed legal/privacy policies. No deployment can be declared production-ready until those external services and secrets are correctly configured and verified.
