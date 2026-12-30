# Repair inventory disposition

The SOURCE working-tree inventory contains 397 files from `git ls-files -co --exclude-standard`. This repair used the following dispositions.

| Files or folder group | Disposition | What is true in TARGET |
|---|---|---|
| `.agents/**` | Keep, read-only | Plain SOURCE copy. No signed-in session or external account was used. Any future adaptation here must be reported because this tree is read-only for this task. |
| Restored `.claude/commands/**`, agents and reusable skills | Restore then adapt minimally | SOURCE bodies and safety guards were restored. Short STOP blocks disable original-user Gmail, Calendar, Drive, Notion, signed-in Chrome, LinkedIn and authenticated portal use. Original-user identity/account facts were replaced with placeholders or `[confirm]`. |
| `.claude/settings.json` | Restore plus existing denies | SOURCE hooks are present and the TARGET deny entries for Gmail, Calendar, Drive and Notion remain present. |
| Candidate-profile files in `CLAUDE.md` and `.claude/skills/job-application-assistant/01-*` through `08-*` | Deferred | Existing Linh-oriented content was left for the next profile task, apart from repository-wide removal of prohibited original-user identifiers already required by this repair. |
| `.claude/skills/job-scraper/search-queries.md`, `German job portals.txt`, watchlist and manual-search content | Updated | Linh's finance-wide English/German public search scope and role-type policy are active. |
| Root workflow/docs, `motivational_letters/RULES.md`, and `ops/**` | Restore then adapt minimally | Full SOURCE procedures were restored. Personal examples, paths, companies, account identifiers and source-only rules were anonymized, replaced with Linh's known Investment Management target, or marked `[confirm]`. External pipeline steps are stopped until Linh verifies her own accounts. |
| `tests/**` modified by the earlier pass | Restore then adapt data only | Tests were restored from SOURCE. Only original-user fixture data and assertions that intentionally pin an allowed privacy/account adaptation were changed; behavior assertions were not weakened. |
| `tools/**` modified by the earlier pass | Restore then adapt minimally | SOURCE behavior was restored. Documentation/examples and machine-specific absolute paths were anonymized; external-account callers remain governed by command STOP blocks and settings denies. |
| `templates/cv/linh-business/**` | Keep | Linh's template name is `linh-business`; no source template with an original-user name was reintroduced. |
| `job_search_tracker.csv` | Header only | The SOURCE header is retained and all application rows are absent, as required. |
| `LICENSE` | Unchanged | Byte-identical to SOURCE. |
| `CV_Phan Thuy Linh.pdf`, `Certificates/**` | Untouched | Not read or changed. |
| Original-user CVs, posting history, session logs, scraper state and systemd units absent from TARGET | Do not import | Personal/runtime artifacts were not copied into TARGET. |

The complete scratch reference was created separately from the 397-file SOURCE inventory for differential CI only. It is not a source of TARGET content.
