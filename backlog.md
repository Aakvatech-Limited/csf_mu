# CSF MU — Development Backlog

Last reviewed: 2026-11-30. Scope: Frappe/ERPNext v16, MRA EBS refactor, [PR #64](https://github.com/Aakvatech-Limited/csf_mu/pull/64), targeting `version-16-hotfix`. PR is open, not merged. Evidence baseline: head `fb8b78ff63ea570713706667d7ec34e275aa5211`. Mosic REF IDs are as quoted in the PR; the full Mosic register has not been reconciled.

## Status conventions

Implemented = reported in PR and corresponding changed files identified; not necessarily merged or independently tested. Partial = outstanding scope. Pending = not verified or not implemented. Blocked = dependency prevents completion. Done = accepted with linked evidence. Update this file in every relevant PR; record owner, PR, test evidence, merge and release state. Do not mark deployed merely because a PR is merged.

## Feature traceability

| ID | Deliverable | Status | Acceptance / remaining work |
|---|---|---|---|
| REF-1 | EBS Setting per company, change tracking, read-only counter | Implemented | Confirm uniqueness and permissions on migrated and fresh sites |
| REF-2 | Company lookup and ORM row lock | Implemented | Verify every caller and concurrent transmission |
| REF-3 | Remove CSF MU Settings Detail | Implemented | Confirm migration can read legacy table and no stale references |
| REF-4 | Migrate values, encrypted password/key and URLs | Implemented | Verify idempotency, counts, fail-fast decryption and restore procedure |
| REF-5 / BUG03-3 | Prevent counter rollback on save | Implemented | Test stale form and parallel sends; verify server-side bypass paths |
| REF-6 / BUG03-5 | Private certificate/key storage | Partial | Private migration reported complete; System Manager download restriction excluded; obtain explicit security decision |
| REF-7 | Per-company auth/transmit URLs | Implemented | Verify correct environment and company isolation |
| REF-8 | Disabled/Sandbox/Live states | Implemented | Verify disabled validation, submit, resend, batch; Sandbox is label only, does not switch URLs |
| REF-9 | Remove mra_settings.py and relocate lookup | Implemented | Verify all internal and external callers |
| EBS-10 | Encryption key cache using set_encrypted_password | Implemented | Verify cache persistence and refresh without cross-company leakage |

## Open work and release gates

- [ ] EBS-11 (High, blocked): Fix or isolate ERPNext fiscal-year overlap in test bootstrap; run full `bench --site <test-site> run-tests --app csf_mu`. Same issue reported on base. Attach output.
- [ ] EBS-12 (High): Review Guard's 25 affected callers in 10 files, including 11 potential breakages (2 transmit and 9 settings lookup callers); confirm contracts and regressions. [Guard summary](https://github.com/Aakvatech-Limited/csf_mu/pull/64#issuecomment-7240360866).
- [ ] EBS-13 (Medium): Verify translation fixes in mra_api.py (`f8ac627`) and mra_tax.py (`fb8b78f`); [first finding](https://github.com/Aakvatech-Limited/csf_mu/pull/64#discussion_r4727325418), [second finding](https://github.com/Aakvatech-Limited/csf_mu/pull/64#discussion_r4731312649). Fixes reported by developer; Guard still lists both open. Re-review and close with evidence.
- [ ] EBS-14 (High): Decide whether System Manager download access is acceptable. Verify private files inaccessible anonymously and to unauthorized roles. Record approved exception or implement stronger key access/storage controls; do not disclose secrets in logs or evidence.
- [ ] EBS-15 (High): Obtain green required CI or explicitly approved exception. At baseline CI, Pre-commit, Semantic Commits and Linters report action_required; label-failed-prs workflow reports failure. Diagnose rather than assume code failure. Review central frappe-maintenance contracts and repository enrollment.
- [ ] EBS-16 (Medium): Update Sidebar Settings section to include EBS Setting for authorized roles; retain CSF MU Settings only for its intended residual purpose.
- [ ] EBS-17 (Medium): Update MRA Integration Workspace setup link and shortcut from legacy settings to EBS Setting; preserve existing analytics and user customizations.
- [ ] EBS-18 (Medium): Verify Desktop/app entry, Dock, Sidebar, Workspace, Number Cards, Dashboard Charts, Chart Sources and Dashboards after migration; see matrix below.
- [ ] EBS-19 (Medium): Update README and relevant docs (setup, PRF/TRN, cache, migration, private files, disabled and Sandbox semantics); distinguish test and live URLs.
- [ ] EBS-20 (High): Verify fresh install and upgrade from production-like backup; reconcile company counts, settings, counters, private file links and credential usability without exposing plaintext. Test migration rerun, concurrent sends, rollback/restore and disabled company behavior.
- [ ] EBS-21 (High): Complete business UAT, review and merge PR #64 into hotfix; confirm version/release policy and promote to version-16 through normal release process. No direct production branch changes.
- [ ] EBS-22 (High): Production rollout: backup DB and files, migrate, reconcile settings/counters, verify authorized access and approved live URLs, monitor transmission and error logs; record site, version, owner and sign-off. Do not send test invoices to live MRA.
- [ ] EBS-23 (Medium): Reconcile complete Mosic CSF MU feature request and bug register against this backlog, including items outside REF-1–9.

Owners and dates: unassigned until confirmed by project team. Priorities above are proposed.

## Navigation and analytics coverage

| Artifact | Source baseline | Remaining validation |
|---|---|---|
| Desktop/app entry | Not inspected | Confirm launch and role access |
| Dock | csf_mu/dock/csf_mu/csf_mu.json links CSF MU Sidebar | Verify existing route and permissions |
| Sidebar | csf_mu/csf_mu/sidebar/csf_mu/csf_mu.json | Add EBS Setting; verify role visibility |
| Workspace | csf_mu/csf_mu/workspace/mra_integration/mra_integration.json | Replace obsolete setup link/shortcut; verify render |
| Number Cards | Total MRA Invoices, MRA Success, MRA Errors, MRA Pending plus four VAT cards | Verify counts, status, company permissions, units and drilldowns; assess need for configuration exception metrics |
| Dashboard Charts | MRA Invoice Volume Trend, MRA Invoice Status, MRA Invoices by Company plus VAT input/output | Verify grain, date basis, filters, deduplication and company isolation |
| Chart Sources | VAT input/output sources present | Verify registration and data; determine whether EBS-specific source is warranted |
| Dashboards | MRA Integration and VAT Return exports present | Verify dashboard links and live import/render; no fabricated KPI |

Existing artifacts are source-discovered, not installed-site verified. New EBS KPIs require confirmed fields, grain, status filters, units and access rules before implementation.

## Test evidence

Reported in PR #64 (not independently rerun):
- [x] Upgrade on copy of mp16-local, matching legacy values, both passwords, URLs and idempotent migration.
- [x] 12 focused EBS Setting tests via site console, including counter, file privacy, migration, URL, disabled and key cache checks.
- [x] Changed-module imports and ruff check; counter/cache negative tests.
- [x] Browser indicators: Disabled, Sandbox, Live.
- [x] Seven MRA test certification scenarios: STD (3 invoices with 6 items), DRN, CRN, 10-invoice batch, wrong TAN (ERR0500 expected), PRF and TRN. [Reported results](https://claude.ai/artifact/5Rmy2Dpy4vRhsy2s9eYfDH).
- [ ] Full application tests, green required CI, installed navigation/analytics verification, production UAT and deployment sign-off.

## Change log

| Date | Change | Evidence |
|---|---|---|
| 2026-11-27 | EBS refactor PR opened | PR #64 |
| 2026-11-29 | Both translation fixes reported | f8ac627, fb8b78f |
| 2026-11-30 | Initial backlog snapshot | PR #64, Guard discussion, hotfix source inventory and workflow statuses |

## Maintenance rule

Each subsequent feature/fix PR should update relevant IDs, acceptance checks, evidence and remaining risks. Keep implementation, merge, release and production acceptance as separate milestones. Close only when required evidence exists or an authorized scope exception is recorded.
