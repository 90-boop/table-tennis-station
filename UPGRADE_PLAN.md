# Table Tennis Station Upgrade Plan

## Audited baseline

- Frontend: Next.js 15, React 19, and TypeScript. The main experience is a single client-rendered page with section switching and shared state; terms and privacy are separate routes. Styling is custom CSS, with reduced-motion support.
- Backend: FastAPI, SQLAlchemy, JWT-based sessions, and password hashing. The API currently supports player/admin accounts, player records and performance, events, tournaments and registration, fixture generation, matches, live-status polling, and a basic ranking rule.
- Database: SQLAlchemy models and two additive Alembic revisions. The shared deployed API currently reports PostgreSQL; local development is configured to proxy to that API. The project is not using Supabase or Supabase Row Level Security.
- Existing tournament fixtures support singles single-elimination and round-robin formats. AI suggests seeding; deterministic backend code creates fixtures and advances knockout winners.
- The ranking endpoint is a configurable points-per-win demonstration, not a season-based or officially approved national/ITTF system.
- Match records contain scalar scores and status, not per-game/set score histories, scoring events, official assignments, result approvals, or audit history.
- The UI includes a directory, tournaments, events, matches/live view, rankings, performance, insights, and administrator sections, but not the full public site, role matrix, or federation administration modules in the brief.
- Photos are stored on the backend filesystem. The current free preview uses ephemeral hosting storage and does not provide production-grade backup/restore guarantees.

## Immediate safety work

1. **Public player data:** `/api/players` previously returned every player column to anonymous callers, including contact details. Public responses now use a minimal field allowlist; administrator responses retain the existing full record. A regression test covers anonymous, player, and administrator access.
2. **Shared local data:** local frontend API calls now pass through a development-only Next.js proxy to the shared preview API. No database URL is placed in frontend configuration.
3. **No destructive migration:** this iteration adds no database tables and deletes no data.

## Recommended architecture

Keep the existing Next.js, FastAPI, SQLAlchemy, and Alembic stack. Add domain-focused backend modules and frontend routes incrementally rather than replacing the app. Keep authorization and validation in the API; represent permissions explicitly and record privileged changes in an append-only audit log. Add database changes through tested, additive Alembic migrations with backup, restore, and rollback procedures.

Retain the current PostgreSQL provider until a migration is approved and rehearsed. A move to Supabase requires a provisioned project, protected credentials, a verified export/import, row counts and relationship checks, a cutover plan, and a tested rollback. Supabase is not currently connected, and no database migration should be attempted against the live preview without those prerequisites.

Use durable private object storage for player documents and media. Use server-validated match events and persisted set scores for live scoring; introduce WebSocket or hosted realtime delivery only after the deployment platform and reconnect behavior are tested. Do not expose player documents or infer official rankings from demonstration data.

## Phased implementation and acceptance gates

### 1. Data privacy and account foundation

- Add explicit player profile visibility/consent and per-field public allowlists.
- Define a permission matrix for super-admin, federation admin, tournament director, ranking officer, verifier, referee, scorer, club manager, coach, player, and visitor.
- Add safe account recovery and email verification; add rate limiting and audit records for privileged actions.
- Acceptance: tests prove private fields/documents are unavailable to non-authorized roles; recovery tokens expire and cannot be reused; admin actions are auditable.

### 2. Navigation, design system, and public pages

- Establish design tokens, responsive navigation, real routes, English/Bangla foundations, accessible keyboard and screen-reader behavior, and reduced-motion behavior.
- Build public About, Clubs, National Team, Achievements, News, Gallery, Sponsors, Contact, and Help pages only when verified content is available.
- Acceptance: desktop/mobile route checks pass; no fabricated people, statistics, endorsements, or news; empty states are used when records are absent.

### 3. Player and club management

- Add player identifiers, profile corrections, verification workflow, club relationships, private documents, and durable media storage using additive migrations.
- Add player profile history and downloadable exports only from approved records.
- Acceptance: player ownership, administrator permissions, visibility consent, document access, and migration rollback are tested.

### 4. Tournament operations

- Expand tournament metadata, categories, eligibility, registration review, scheduling, table/referee assignments, and print/export support.
- Add additional formats only with deterministic draw and bracket tests.
- Acceptance: duplicate registration, deadlines, eligibility, concurrency, seeding, and progression are covered by integration tests.

### 5. Match center and live scoring

- Add match games/sets, scoring events, server/official assignments, score correction reasons, and result verification.
- Protect score updates with scorer permissions, transactions, idempotency, timestamps, and audit history.
- Acceptance: unauthorized edits fail; duplicate/reordered score requests are safe; reconnecting spectators receive current persisted state.

### 6. Ranking governance and analytics

- Implement separately configurable national ranking categories, points, expiry, tie-breaks, publication dates, snapshots, and correction logs.
- Keep any ITTF-compatible calculation distinct and clearly labeled; require approved policy before claiming official status.
- Derive analytics exclusively from stored verified matches and ranking snapshots.
- Acceptance: reproducible ranking calculations, historical snapshots, correction audit, and boundary cases are tested.

### 7. Administration, content, and notifications

- Add role-specific administration pages for verification, tournaments, officials, rankings, content, sponsors, certificates, reports, audit logs, and settings.
- Add in-app notifications first; add email only after a provider, verified sender, consent, and delivery/error handling are configured.
- Issue certificates only for verified achievements and authorized events.
- Acceptance: API authorization is tested per role; no placeholder or fabricated official records are presented as real.

### 8. Search, accessibility, SEO, performance, and release

- Add paginated global search, metadata, sitemap/robots, optimized media, loading/error states, and accessibility checks.
- Replace free-preview services with a supported production plan; configure monitoring, backups, restore drills, rate limits, and incident ownership.
- Acceptance: registration through verified results/rankings is exercised end-to-end in staging; mobile, API, migration, and recovery checks pass before production release.

## Release constraints

- The current Render setup is a free preview, not production hosting. Its database retention and filesystem behavior are documented in the repository README; do not treat it as the durable system of record for real federation data.
- Existing records must be backed up and validated before any provider switch or schema migration.
- National ranking rules, public profile consent, official contact information, licensed imagery, email/SMS providers, and any federation endorsements require verified owner-provided inputs.
- Do not declare the platform production-ready until all release gates above are met and the deployed build has been tested.
