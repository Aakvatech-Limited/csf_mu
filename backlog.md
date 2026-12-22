# CSF MU — Development Backlog

Last reviewed: 2026-12-22. Scope: Frappe/ERPNext v16, MRA EBS and VAT functionality, plus GitHub PR history #1–#72. Branch baseline: `version-16-hotfix` at `f8514f0919fcce302ebba5d425ed8de0311187a5`. PR #64 is merged (2026-11-30). This file retains the historical November 30 snapshot below, with later corrections and a complete PR ledger appended. The original Mosic register remains independently unverified.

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


## GitHub PR reconciliation (2026-12-22)

This register was reconciled against the GitHub pull-request API for PRs #1–#72. It covers **all 72 PR records**, including original v15 changes, backports, v16 hotfix PRs, and closed-unmerged proposals. A merged PR only proves integration into its target branch, **not** release or installed-site deployment. Branch applicability must be checked before advertising a feature.

**Counts at audit:** 72 PRs; 67 merged; 5 closed without merge (#6, #7, #8, #37, #61). The exact audited v16 hotfix branch head was `f8514f0919fcce302ebba5d425ed8de0311187a5`. Where a v15 PR has no separately traced v16 backport here, do not infer v16 implementation merely from its PR being merged in v15.

### Feature status correction and residual actions

| Area | Merged evidence | Status and caveat |
|---|---|---|
| EBS settings migration | #64, #69 | Merged to v16 hotfix. Per-company **EBS Setting** replaces the obsolete CSF MU Settings Detail and CSF MU Company Settings configuration flow; VAT filing defaults now live in EBS Setting. Validate on each deployment. |
| EBS configuration navigation | #71 | App icon and EBS Setting sidebar link merged. Inspect actual rendered navigation and permissions after migrate. |
| Fiscalised Sales Invoice protection | #65 | Cancellation blocked when MRA success/IRN exists; use a compliant adjustment document instead. |
| MRA hash and integrity controls | #67 | Saved, sequential hash-chain behaviour; accepted logs locked; daily integrity verification. Concurrency and full integration tests remain environment-dependent. |
| Offline/automatic transmission | #67 | Submit queues pending invoices; hourly scheduler retries eligible pending invoices; check operational workers and sandbox recovery behaviour. |
| MRA issue timestamp | #70 | Server submit timestamp stored as `mra_issued_on`; historical fallback uses posting timestamp. |
| Batch sends | #72 supersedes batch behaviour of #67 | **One MRA request for selected invoices**, with sequential same-type hash chaining in the request; submit/resend/hourly retry still send individually. Avoid describing #67's intermediate per-invoice list batch as current. |
| VAT Box 13 | #62 | Merged implementation for purchase-line classification, but the site-specific non-standard **VAT Pre-Filing Validation** report on BDCEL is not shipped or updated here; end-to-end acceptance pending. |
| VAT Return Filing UI | #63, #59, #60 | Workspace link and v16 item tax allocation reader merged; rounding validation handling merged. |
| Migrated VAT tax allocation repair | #61 | **Closed unmerged**; not an implemented or available production feature. |
| CI/style | #68 | Changed-file pre-commit and linter setup merged. Does not prove green branch protection or production UAT. |
| Historical v15 work | #1–#58 as applicable | PR ledger below records their actual target branches. A v15-only merge is not evidence of v16 availability until code equivalence/backport is verified. |

### Open validation and documentation gates

- [ ] Reconfirm migrated EBS Setting credentials, counter, URLs, certificate privacy and Company isolation on supported upgraded/fresh sites. Reevaluate obsolete gates EBS-11 through EBS-23 against PRs #64–#72 before closing them; many code tasks have merged, but integration and deployment checks are distinct.
- [ ] Update and verify the non-standard VAT Pre-Filing Validation Script Report on BDCEL for type 13; keep it marked as an external site dependency until tested.
- [ ] Verify VAT, MRA and navigation test suites against an exact deployed v16 revision; capture tests, migration and role acceptance separately from merged GitHub state.
- [ ] Reconcile any original v15 feature not clearly included in v16 hotfix by inspecting effective code and merged backport/branch history rather than assuming automatic propagation.
- [ ] Reconcile the original Mosic feature register when access and identifiers are available; this GitHub PR ledger is not a substitute for the external request register.

### Complete PR ledger

| PR | Subject | Target branch | GitHub outcome | Scope classification |
|---|---|---|---|---|
| [#1](https://github.com/Aakvatech-Limited/csf_mu/pull/1) | ci: Add GitHub Actions workflows for CI, linter, release, backport, and tag-promote | version-15-hotfix | Merged 2026-05-18 | v15 / backport source |
| [#2](https://github.com/Aakvatech-Limited/csf_mu/pull/2) | refactor: remove mra_invoice_log field from Sales Invoice and restric… | version-15-hotfix | Merged 2026-07-01 | v15 / backport source |
| [#3](https://github.com/Aakvatech-Limited/csf_mu/pull/3) | V15 | version-15 | Merged 2026-07-01 | v15 / backport source |
| [#4](https://github.com/Aakvatech-Limited/csf_mu/pull/4) | Merge pull request #3 from Aakvatech-Limited/version-15-hotfix | version-15-hotfix | Merged 2026-07-01 | v15 / backport source |
| [#5](https://github.com/Aakvatech-Limited/csf_mu/pull/5) | chore: add Frappe maintenance workflow | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#6](https://github.com/Aakvatech-Limited/csf_mu/pull/6) | chore: add Frappe maintenance workflow | version-15 | Closed unmerged | v15 / backport source |
| [#7](https://github.com/Aakvatech-Limited/csf_mu/pull/7) | chore: add Frappe maintenance workflow | version-15-hotfix | Closed unmerged | v15 / backport source |
| [#8](https://github.com/Aakvatech-Limited/csf_mu/pull/8) | chore: add Frappe maintenance workflow | version-15 | Closed unmerged | v15 / backport source |
| [#9](https://github.com/Aakvatech-Limited/csf_mu/pull/9) | chore: add failed PR action labeling | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#10](https://github.com/Aakvatech-Limited/csf_mu/pull/10) | chore: sync standard GitHub workflows | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#11](https://github.com/Aakvatech-Limited/csf_mu/pull/11) | chore: add manual custom app compliance workflow | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#12](https://github.com/Aakvatech-Limited/csf_mu/pull/12) | feat: add MRA integration monitoring workspace and dashboard | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#13](https://github.com/Aakvatech-Limited/csf_mu/pull/13) | [Backport version-15] chore: add Frappe maintenance workflow | version-15 | Merged 2026-10-01 | v15 / backport source |
| [#14](https://github.com/Aakvatech-Limited/csf_mu/pull/14) | [Backport version-15] chore: add failed PR action labeling | version-15 | Merged 2026-10-01 | v15 / backport source |
| [#15](https://github.com/Aakvatech-Limited/csf_mu/pull/15) | [Backport version-15] chore: add manual custom app compliance workflow | version-15 | Merged 2026-10-01 | v15 / backport source |
| [#16](https://github.com/Aakvatech-Limited/csf_mu/pull/16) | fix(ci): handle backport conflicts without manual cherry-picking | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#17](https://github.com/Aakvatech-Limited/csf_mu/pull/17) | [Backport version-15] feat: add MRA integration monitoring workspace and dashboard | version-15 | Merged 2026-10-01 | v15 / backport source |
| [#18](https://github.com/Aakvatech-Limited/csf_mu/pull/18) | feat: add item-level VAT return classification | version-15-hotfix | Merged 2026-10-01 | v15 / backport source |
| [#19](https://github.com/Aakvatech-Limited/csf_mu/pull/19) | [Backport version-15] feat: add item-level VAT return classification | version-15 | Merged 2026-10-01 | v15 / backport source |
| [#20](https://github.com/Aakvatech-Limited/csf_mu/pull/20) | fix: create VAT custom fields immediately after app install | version-15-hotfix | Merged 2026-10-02 | v15 / backport source |
| [#21](https://github.com/Aakvatech-Limited/csf_mu/pull/21) | [Backport version-15] fix: create VAT custom fields immediately after app install | version-15 | Merged 2026-10-02 | v15 / backport source |
| [#22](https://github.com/Aakvatech-Limited/csf_mu/pull/22) | feat: add VAT claim date and VAT backfill controls | version-15-hotfix | Merged 2026-10-02 | v15 / backport source |
| [#23](https://github.com/Aakvatech-Limited/csf_mu/pull/23) | [Backport version-15] feat: add VAT Return Type backfill action | version-15 | Merged 2026-10-02 | v15 / backport source |
| [#24](https://github.com/Aakvatech-Limited/csf_mu/pull/24) | feat: add VAT claim date for purchase invoice items | version-15-hotfix | Merged 2026-10-02 | v15 / backport source |
| [#25](https://github.com/Aakvatech-Limited/csf_mu/pull/25) | feat: add VAT Return Filing and carry-forward controls | version-15-hotfix | Merged 2026-10-02 | v15 / backport source |
| [#26](https://github.com/Aakvatech-Limited/csf_mu/pull/26) | [Backport version-15] feat: add VAT Return Filing and carry-forward controls | version-15 | Merged 2026-10-02 | v15 / backport source |
| [#27](https://github.com/Aakvatech-Limited/csf_mu/pull/27) | chore: sync standard GitHub workflows | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#28](https://github.com/Aakvatech-Limited/csf_mu/pull/28) | feat: VAT Return Filing Phase 1 with period-aware input claims | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#29](https://github.com/Aakvatech-Limited/csf_mu/pull/29) | [Backport version-15] feat: VAT Return Filing Phase 1 with period-aware input claims | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#30](https://github.com/Aakvatech-Limited/csf_mu/pull/30) | chore(release): initialize CSF MU v15.0.0 and hotfix release | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#31](https://github.com/Aakvatech-Limited/csf_mu/pull/31) | chore(release): align production CSF MU version to 15.0.0 | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#32](https://github.com/Aakvatech-Limited/csf_mu/pull/32) | fix(vat): resolve production merge markers and exporter syntax error | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#33](https://github.com/Aakvatech-Limited/csf_mu/pull/33) | fix(vat): support name-only sales invoice items in VAT filing | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#34](https://github.com/Aakvatech-Limited/csf_mu/pull/34) | fix(vat): resolve PR #33 backport conflict for name-only sales items | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#35](https://github.com/Aakvatech-Limited/csf_mu/pull/35) | fix: show all VAT filing transaction validation errors in one pass | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#36](https://github.com/Aakvatech-Limited/csf_mu/pull/36) | [Backport version-15] fix: show all VAT filing transaction validation errors in one pass | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#37](https://github.com/Aakvatech-Limited/csf_mu/pull/37) | style: apply full pre-commit cleanup across CSF MU | version-15-hotfix | Closed unmerged | v15 / backport source |
| [#38](https://github.com/Aakvatech-Limited/csf_mu/pull/38) | Improve VAT Return Filing layout and make Boxes 12/16 editable | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#39](https://github.com/Aakvatech-Limited/csf_mu/pull/39) | [Backport version-15] Improve VAT Return Filing layout and make Boxes 12/16 editable | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#40](https://github.com/Aakvatech-Limited/csf_mu/pull/40) | fix(vat): enforce base currency throughout VAT Return Filing | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#41](https://github.com/Aakvatech-Limited/csf_mu/pull/41) | [Backport version-15] fix(vat): enforce base currency throughout VAT Return Filing | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#42](https://github.com/Aakvatech-Limited/csf_mu/pull/42) | fix(vat): stop double-converting item VAT on foreign currency invoices | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#43](https://github.com/Aakvatech-Limited/csf_mu/pull/43) | [Backport version-15] fix(vat): stop double-converting item VAT on foreign currency invoices | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#44](https://github.com/Aakvatech-Limited/csf_mu/pull/44) | feat(vat): create standalone CSF MU Company Settings records | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#45](https://github.com/Aakvatech-Limited/csf_mu/pull/45) | [Backport version-15] feat(vat): create standalone CSF MU Company Settings records | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#46](https://github.com/Aakvatech-Limited/csf_mu/pull/46) | feat(v16): Frappe Cloud readiness, CSF MU Dock/Sidebar and VAT-MRA navigation | version-16-hotfix | Merged 2026-10-16 | Direct v16 hotfix |
| [#47](https://github.com/Aakvatech-Limited/csf_mu/pull/47) | Fix VAT rounding tolerance and mixed-rate item allocation | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#48](https://github.com/Aakvatech-Limited/csf_mu/pull/48) | ux(vat): make sales and purchase invoice details collapsible | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#49](https://github.com/Aakvatech-Limited/csf_mu/pull/49) | fix(vat): apply opening VAT credit to Box 12 on draft save | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#50](https://github.com/Aakvatech-Limited/csf_mu/pull/50) | [Backport version-15] Fix VAT rounding tolerance and mixed-rate item allocation | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#51](https://github.com/Aakvatech-Limited/csf_mu/pull/51) | fix: restore missing VAT doc event handlers for Pilot validation | version-16-hotfix | Merged 2026-10-16 | Direct v16 hotfix |
| [#52](https://github.com/Aakvatech-Limited/csf_mu/pull/52) | [Backport version-15] ux(vat): make sales and purchase invoice details collapsible | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#53](https://github.com/Aakvatech-Limited/csf_mu/pull/53) | [Backport version-15] PR #49 opening VAT credit Box 12 sync | version-15 | Merged 2026-10-16 | v15 / backport source |
| [#54](https://github.com/Aakvatech-Limited/csf_mu/pull/54) | ux(vat): make MRA VAT Return the default print format | version-15-hotfix | Merged 2026-10-16 | v15 / backport source |
| [#55](https://github.com/Aakvatech-Limited/csf_mu/pull/55) | [Backport version-15] ux(vat): make MRA VAT Return the default print format | version-15 | Merged 2026-10-19 | v15 / backport source |
| [#56](https://github.com/Aakvatech-Limited/csf_mu/pull/56) | fix(v16): declare ERPNext Frappe Pilot dependency | version-16-hotfix | Merged 2026-10-16 | Direct v16 hotfix |
| [#57](https://github.com/Aakvatech-Limited/csf_mu/pull/57) | [Backport version-15-hotfix] fix: restore missing VAT doc event handlers for Pilot validation | version-15-hotfix | Merged 2026-10-19 | v15 / backport source |
| [#58](https://github.com/Aakvatech-Limited/csf_mu/pull/58) | [Backport version-15] [Backport version-15-hotfix] fix: restore missing VAT doc event handlers for Pilot validation | version-15 | Merged 2026-10-19 | v15 / backport source |
| [#59](https://github.com/Aakvatech-Limited/csf_mu/pull/59) | [Backport version-16-hotfix] Fix VAT rounding tolerance and mixed-rate item allocation | version-16-hotfix | Merged 2026-11-10 | Direct v16 hotfix |
| [#60](https://github.com/Aakvatech-Limited/csf_mu/pull/60) | fix(vat): read ERPNext v16 item-wise tax detail rows | version-16-hotfix | Merged 2026-11-10 | Direct v16 hotfix |
| [#61](https://github.com/Aakvatech-Limited/csf_mu/pull/61) | fix(vat): reconcile inconsistent migrated allocations using saved rates | version-16-hotfix | Closed unmerged | Direct v16 hotfix |
| [#62](https://github.com/Aakvatech-Limited/csf_mu/pull/62) | fix(vat): allow prior-period purchase VAT in Box 13 | version-16-hotfix | Merged 2026-11-16 | Direct v16 hotfix |
| [#63](https://github.com/Aakvatech-Limited/csf_mu/pull/63) | fix(csf-mu): expose VAT Return Filings on workspace | version-16-hotfix | Merged 2026-11-16 | Direct v16 hotfix |
| [#64](https://github.com/Aakvatech-Limited/csf_mu/pull/64) | refactor(csf-mu): introduce EBS Setting and migrate per-company MRA config | version-16-hotfix | Merged 2026-11-30 | Direct v16 hotfix |
| [#65](https://github.com/Aakvatech-Limited/csf_mu/pull/65) | fix: block cancel of a Sales Invoice fiscalised by MRA | version-16-hotfix | Merged 2026-11-30 | Direct v16 hotfix |
| [#66](https://github.com/Aakvatech-Limited/csf_mu/pull/66) | docs(csf-mu): add EBS development backlog | version-16-hotfix | Merged 2026-11-30 | Direct v16 hotfix |
| [#67](https://github.com/Aakvatech-Limited/csf_mu/pull/67) | fix: MRA hash chain, auto-send and tamper detection | version-16-hotfix | Merged 2026-12-01 | Direct v16 hotfix |
| [#68](https://github.com/Aakvatech-Limited/csf_mu/pull/68) | ci: align pre-commit and CI with icd_tz and clean all files | version-16-hotfix | Merged 2026-12-04 | Direct v16 hotfix |
| [#69](https://github.com/Aakvatech-Limited/csf_mu/pull/69) | fix: move VAT filing defaults to EBS Setting and hide MRA key file links | version-16-hotfix | Merged 2026-12-07 | Direct v16 hotfix |
| [#70](https://github.com/Aakvatech-Limited/csf_mu/pull/70) | fix: send the submit time to MRA as the invoice issue date | version-16-hotfix | Merged 2026-12-04 | Direct v16 hotfix |
| [#71](https://github.com/Aakvatech-Limited/csf_mu/pull/71) | feat: CSF MU app icon and EBS Setting in the sidebar | version-16-hotfix | Merged 2026-12-07 | Direct v16 hotfix |
| [#72](https://github.com/Aakvatech-Limited/csf_mu/pull/72) | fix: send MRA batch as one request with chained hashes | version-16-hotfix | Merged 2026-12-04 | Direct v16 hotfix |

### Maintenance

For every future PR, update this ledger and the relevant feature status, distinguishing implementation, merge, released version and installed-site evidence. Refresh README from confirmed branch-effective features, not from the PR title alone.
