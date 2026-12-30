# Live search test — 2026-11-28

This test used public, logged-out routes. Portal and watchlist outputs and all
state files were written under `<scratch>/search-test.JOswIe`; no daily gate was
claimed, no tracked output was used, and no real seen-state was committed.

## Route results

### Enabled portal CLI

Command:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/portal_prefetch.py \
  --dir "<scratch>/search-test.JOswIe/portal"
```

Result: `linkedin-search` made 6 successful calls and returned 60 postings.
The content filter classified 2 as working-student-only and 0 as
mandatory-internship-only.

Five included examples:

1. [Investment Analyst Program (all genders)](https://de.linkedin.com/jobs/view/investment-analyst-program-all-genders-at-hasso-plattner-foundation-4423904491)
2. [Investment Analyst — Single Family Office](https://de.linkedin.com/jobs/view/investment-analyst-single-family-office-at-thronsberg-private-capital-recruitment-4492033742)
3. [Investment Analyst (m/w/d)](https://de.linkedin.com/jobs/view/investment-analyst-m-w-d-at-brost-stiftung-4494950380)
4. [Investment Analyst — Single Family Office](https://de.linkedin.com/jobs/view/investment-analyst-single-family-office-at-thronsberg-private-capital-recruitment-4494660297)
5. [Investment Analyst (m/f/x)](https://de.linkedin.com/jobs/view/investment-analyst-m-f-x-at-luxcara-4495023002)

### Public web-search route

Query:

```text
site:de.linkedin.com/jobs/view ("investment analyst" OR "junior investment") Germany -Werkstudent -Pflichtpraktikum
```

Result: the public search returned 7 actual posting pages (landing and category
pages were not counted). Their visible titles/snippets produced 0
working-student-only and 0 mandatory-internship-only exclusions.

Five posting results:

1. [Investment Analyst — Direct Investments Team](https://de.linkedin.com/jobs/view/investment-analyst-%40-direct-investments-team-at-b2venture-4485594590)
2. [Investment Analyst (m/f/x)](https://de.linkedin.com/jobs/view/investment-analyst-m-f-x-at-luxcara-4495023002)
3. [Investment Analyst — Strategische Asset Allokation](https://de.linkedin.com/jobs/view/investment-analyst-all-genders-strategische-asset-allokation-d%C3%BCsseldorf-m%C3%BCnster-at-provinzial-konzern-4481561972)
4. [Investment Analyst (w/m/d)](https://de.linkedin.com/jobs/view/investment-analyst-w-m-d-at-kfw-capital-4485343366)
5. [Investment Analyst](https://de.linkedin.com/jobs/view/investment-analyst-at-jobgether-4486333825)

### Company watchlist

Command:

```bash
PYTHONDONTWRITEBYTECODE=1 python3 tools/watchlist.py check \
  --config job_scraper/watchlist.json \
  --state "<scratch>/search-test.JOswIe/watchlist-state-v2.json" \
  --out "<scratch>/search-test.JOswIe/watchlist-result-v2.json" \
  --hits-out "<scratch>/search-test.JOswIe/watchlist-hits-v2.json"
```

Result: 14 of 14 retained pages opened and exposed real offer links. The extractor found
123 matching offer links and emitted 82 first-check postings after each
page's configured safety cap. It excluded 6 working-student-only links and 0
mandatory-internship-only links. The isolated result was accepted by `commit`
with its scratch-only `--state` path.

Five included examples:

1. [Investment Analyst Private Credit (f/m/d)](https://brightcapital.jobs.personio.de/job/2881425)
2. [Analyst (m/w/d) im Investment Team Frankfurt](https://afinum-management-gmbh.jobs.personio.de/job/2832082?language=de)
3. [Associate (m/w/d) im Investment Team Frankfurt](https://afinum-management-gmbh.jobs.personio.de/job/2608992?language=de)
4. [Analyst (m/w/d) im Investment Team Muenchen](https://afinum-management-gmbh.jobs.personio.de/job/2550039?language=de)
5. [Associate (m/w/d) im Investment Team Muenchen](https://afinum-management-gmbh.jobs.personio.de/job/2831959?language=de)

## Per-URL watchlist validation

`Links` is the number of eligible offer links visible to the extractor before
the first-check emission cap. `WS` and `Mandatory` are exclusions.

| Career page | Status | Links | WS | Mandatory |
|---|---:|---:|---:|---:|
| 360T — treasury, FX and payments | works automatically | 8 | 2 | 0 |
| Afinum — private equity | works automatically | 5 | 0 | 0 |
| Bright Capital — private credit | works automatically | 1 | 0 | 0 |
| Cashlink — fintech, compliance and risk | works automatically | 2 | 0 | 0 |
| Crossgate — corporate finance and M&A | works automatically | 3 | 1 | 0 |
| DW Real Estate — asset management | works automatically | 3 | 0 | 0 |
| FalkenSteg — corporate finance and forensic | works automatically | 20 | 0 | 0 |
| Finlex — insurance fintech and transaction risk | works automatically | 2 | 0 | 0 |
| LAIQON — asset and wealth management | works automatically | 5 | 1 | 0 |
| Lennertz — family office, private equity and venture capital | works automatically | 1 | 0 | 0 |
| Merantix — venture capital | works automatically | 5 | 0 | 0 |
| Munich Re and MEAG — investment and insurance | works automatically | 3 | 2 | 0 |
| PKF Wulf — audit, tax and controlling | works automatically | 51 | 0 | 0 |
| QPLIX — investment finance and wealth tech | works automatically | 14 | 0 | 0 |

Five pages opened but did not expose real posting anchors to the watcher and
were moved to `ops/MANUAL_SEARCH.md`: Union Investment (only navigation/share
links), Commerzbank (only navigation/share links), Schwarz Group (brand/search
navigation), Deutsche Bank/DWS (no posting anchors), and BlackRock Germany
(search/navigation links only). No retained watchlist URL failed.

## `/daily` isolated dry validation

The wrapper was syntax-checked with `bash -n ops/daily-run.sh`; it was not run,
because even `--dry-run` intentionally claims the real Berlin-day gate. Every
Python tool named by `/daily`, `/daily-rank` and the wrapper accepted `--help`;
the positional `robots_check.py` was exercised against `https://example.com/`
and returned `ALLOWED`.

Using only `<scratch>/search-test.JOswIe` paths, the pipeline then completed
portal prefetch, watchlist check, watchlist commit, rubric build, prepare,
store, candidate selection, non-writing sweep, dry-run apply, and digest
render. `prepare` produced 134 entries (2 role-type exclusions from the portal
route), `store` accepted all 134, candidate selection returned 1 selected and
131 deferred, dry-run apply returned zero errors and wrote nothing, and the
digest rendered with status `ok`. No production seen-state, watchlist state,
daily report, run log, or gate stamp was created or changed.

The account-backed stages consist only of one-line skip notices: the pipeline
does not call Gmail, calendar, Drive, Notion or a signed-in browser. A command
scan and shell inspection found no package installation, timer installation,
`systemctl enable/start`, or crontab operation in `ops/daily-run.sh`.
