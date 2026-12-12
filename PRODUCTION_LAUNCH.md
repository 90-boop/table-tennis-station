# Production launch checklist

This repository contains a useful single-club MVP. Its current Render blueprint is explicitly a **free preview**, so a successful Vercel build alone does not make it safe to sell or use for real club records.

## Must be completed before public launch

- **Rotate credentials shown in shared screenshots.** In Render, rotate the PostgreSQL password and replace `DATABASE_URL`, generate a new random `SECRET_KEY` (at least 32 characters), and set a new private `ADMIN_PASSWORD`. Redeploy the API. The key and password values in screenshots must be treated as exposed; changing the application code does not rotate them.
- **Use durable paid infrastructure.** Replace the free Render web service and expiring free PostgreSQL instance with production plans. Enable automated encrypted backups and test restoring one. Confirm `SUPABASE_DATABASE_URL` is unset unless Supabase is intentionally the production database; it overrides `DATABASE_URL` when present.
- **Point the frontend at the production API.** Set Vercel's `API_PROXY_TARGET` to the production API origin (the current Next.js configuration otherwise falls back to the preview API). Set the API's `FRONTEND_ORIGINS` to the exact production HTTPS domain. Redeploy and confirm `/api/health` reports PostgreSQL.
- **Protect and retain player media.** Profile photos currently live on the API filesystem. Move them to private durable object storage or a persistent encrypted volume before relying on them; configure retention and backup deletion.
- **Configure account delivery and protection.** Email verification and password recovery are implemented, but production registration and recovery require `APP_PUBLIC_URL` plus working SMTP values (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`) in the Render API environment. Send and receive real links before opening registration. Add edge/shared-store rate limits for sign-in, registration, resend, and reset, plus administrator MFA, before accepting public accounts. The current environment-based administrator is one owner account, not a multi-admin organization system.
- **Set player account expectations.** Email confirmation proves access to the mailbox at the time of verification; it does not independently establish a person's legal identity. Players can edit their own profile details and photo. Confirm the privacy and retention policy covers those fields and media.
- **Approve legal and ranking policy.** The Terms and Privacy pages are marked drafts and need the operator's legal name, contact, retention/deletion process, and jurisdiction-specific review. Ranking points are configurable demo points, not an approved federation ranking formula.
- **Choose the product model.** Data is scoped to one station database; there is no multi-club tenant isolation, billing, or subscription management. For multiple customers, provision an isolated deployment/database per club or build and review tenant isolation before sharing a database.

## Release verification

1. Deploy to a staging domain with a separate staging database and fresh secrets.
2. Apply Alembic migrations, verify the PostgreSQL health response, and restore a backup into a clean staging database.
3. Configure SMTP and the public app URL in staging. Walk through player sign-up, actual inbox verification, sign-in, password reset/change, profile editing, photo upload/removal, admin sign-in, match entry, and phone/tablet layouts.
4. Verify rate limits, logs without secrets, backup retention, privacy requests, and rollback procedures.
5. Only then point the production domain to the release and publish customer-facing terms.

Never put database URLs, passwords, signing keys, or provider keys in frontend variables, source control, or screenshots.
