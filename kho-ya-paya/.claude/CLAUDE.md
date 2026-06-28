# Instructions for Claude — Kho-Ya-Paya

A unified missing-persons platform for Kumbh Mela 2027. Read `README.md` and
`PLAN.md` for scope, `docs/PRODUCTION.md` for the demo→production path.

## Always update the changelog

Any change to behaviour, schema, or data handling **must** add or update an entry
in `changelog/`:

- One file per change: `changelog/NNNN-short-slug.md` (zero-padded, incrementing —
  the latest existing number + 1).
- Keep a Changelog headings: **Added / Changed / Fixed / Removed / Security**.
- Put security-relevant changes (PII, injection, auth) under **Security**.
- Do this in the same change as the code — never defer it.

## Database rules (non-negotiable)

- **Parameterized queries only.** Never build SQL with f-strings / `%` / `.format()`
  on user input. Use `?` placeholders (see `db.py`).
- **Respect roles.** Reads for users go through `connect("user")` (read-only) and
  the `cases_public` VIEW. Only admin/operator paths use `connect("admin")`.
- **Never expose PII** (`reporter_mobile`, `physical_description`, `remarks`) on the
  user surface. If you need a user-facing field, add it to the `cases_public` VIEW
  deliberately — don't query `cases` directly from user paths.
- **No hard deletes.** Use `soft_delete()` (sets `status='Withdrawn'`). The audit
  trail must stay intact.
- **Validate enums at the boundary** before insert; keep DB `CHECK` constraints in
  sync with the whitelists in `db.py` (`GENDERS`, `AGE_BANDS`, `STATUSES`).
- **The frontend never speaks SQL.** It calls `db.py`. Don't add a raw-SQL endpoint.
- `kho.db` is generated — never commit it. Regenerate with `python seed.py`.

## Verify before declaring done

- `python seed.py --force` then `python db.py` must both pass (the self-check
  covers read-only enforcement, injection inertness, enum validation, and the
  insert→search→soft-delete round-trip).

## Style

- Stdlib first; no new dependency for what a few lines do. Keep diffs small.
- Mark deliberate demo shortcuts with a `# ponytail:` comment naming the ceiling
  and the upgrade path.
