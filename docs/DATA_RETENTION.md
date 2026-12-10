# Data Retention Policy

This document describes how long Pizza Quality Tracker keeps different
categories of data, and the mechanisms that enforce those windows. It is
written with GDPR/CCPA-style data-subject-rights principles in mind (right
to erasure, right to access/portability), without pursuing formal
compliance certification for either regulation.

## Summary table

| Data category | Retention | Enforcement |
| --- | --- | --- |
| Active account (profile, ratings, photos) | Indefinite, while the account exists | N/A |
| Deleted account — anonymized record | 30 days after deletion request | `purge_expired_deleted_users` Celery beat job |
| Ratings/photos authored by a deleted account | Reassigned to a shared "Deleted User" placeholder at deletion time; kept indefinitely thereafter as anonymized aggregate data | `anonymize_and_delete_user` (immediate, at deletion time) |
| Concierge chat history, personal recommendation weights | Deleted immediately on account deletion (not retained at all) | `anonymize_and_delete_user` |
| Application error events (Sentry) | Governed by Sentry project retention (default 90 days) | Sentry SaaS retention settings |
| Structured application logs (CloudWatch) | Governed by the CloudWatch Logs group's retention-in-days setting | CloudWatch Logs retention policy |
| Raw geolocation coordinates ("near me" search) | Not persisted at all — used transiently for a single request | N/A — never written to DB/logs (see "Geolocation privacy" below) |

## Account deletion ("right to be forgotten")

When a user requests account deletion (`DELETE /me`):

1. **Immediately** (synchronously, in the same request):
   - Personal-only data that can't be meaningfully shared is deleted
     outright: AI concierge conversations/messages and the user's
     recommendation attribute weights.
   - Aggregate/shared data the user authored — ratings, photos, pizzeria
     and slice records they created, moderation flags they raised, and
     moderation actions they took — is **reassigned** to a single shared
     "Deleted User" placeholder account, preserving aggregate scores and
     moderation audit trails without exposing the original user's identity.
   - The user's own row is soft-deleted: `email`, `name`, and `username`
     are anonymized, `deleted_at` is set to now, and `purge_after` is set
     to `deleted_at + 30 days` (`account_deletion_retention_days` in
     `app/config.py`). The Auth0 subject identifier (`auth0_sub`) is
     deliberately **not** cleared yet, so a repeat login attempt with the
     same external identity is recognized and rejected (401) rather than
     silently creating a duplicate account.
   - Any active session/login for that account is rejected going forward:
     `get_or_create_current_user` raises 401 whenever the matched user row
     has `deleted_at` set.

2. **After the 30-day retention window**, the `purge_expired_deleted_users`
   Celery beat task (runs every `account_deletion_purge_interval_seconds`,
   default every 6 hours — see `app/celery_app.py`) hard-deletes any user
   row whose `purge_after` has passed. At this point the row — including
   the now-unlinkable `auth0_sub` — is permanently removed from the
   database.

Rationale for the 30-day window: it gives a brief grace period to recover
from accidental/malicious deletion requests while still providing a
bounded, predictable erasure timeline consistent with data-subject-rights
expectations.

## Data export ("right to access/portability")

`GET /me/export` returns a synchronous JSON document containing the
requesting user's own profile, ratings, photos, and submission history.
Because this is generated on-demand directly from the live database (not
batch exported/cached), there is no separate export-data retention window —
only the standard account-data retention above applies.

## Geolocation privacy

The "near me" search feature (`NearMeButton` on the frontend, `GET
/pizzerias?lat=&lng=` on the backend) uses the browser's current position
as a **transient query parameter only** for a single search request. It is:

- never written to the database (no `lat`/`lng` columns tied to a user or
  request log),
- never written to application logs,
- never cached or stored client-side beyond local component state.

There is therefore no location history to retain or purge for this
feature.

## Observability data (Sentry / CloudWatch)

- **Sentry** (error tracking) retains events per the configured Sentry
  project's own retention window (SaaS default: 90 days). This project
  does not self-host Sentry or override that default.
- **CloudWatch Logs** (structured application logs) are retained per the
  log group's `retention-in-days` setting, which should be configured at
  infrastructure-provisioning time. No code in this repository stores logs
  outside of CloudWatch's own retention mechanism.

Both integrations follow the codebase's existing stub/no-op pattern: they
are inert unless real credentials (`SENTRY_DSN`, AWS credentials) are
configured, so local development and CI never require live third-party
accounts.
