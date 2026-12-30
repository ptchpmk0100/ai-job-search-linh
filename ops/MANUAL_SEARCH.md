# Public search source status and manual links

Checked 2026-11-28 without login, account, cookies, form submission or application. `works automatically` means either the public LinkedIn CLI, a public web-search `site:` query, or `tools/watchlist.py` succeeded. `manual only` means the public page lists offers but the repo fetcher could not extract suitable links. `failed` is recorded without bypassing the block.

## Portal routes

The command for every web-search row was the exact first-priority query in `.claude/skills/job-scraper/search-queries.md`. The exclusions were always `-"Werkstudent" -"working student" -"Pflichtpraktikum"`.

| Source | Status | Command/result seen | Ready public link |
|---|---|---|---|
| LinkedIn public jobs CLI | works automatically | `bun run .agents/skills/linkedin-search/cli/src/cli.ts search --location Germany --limit 20 --format json --query '("investment management" OR Investmentmanagement OR "investment analyst" OR "asset management" OR "wealth management" OR Portfolioanalyse) (junior OR graduate OR trainee OR internship OR Praktikum) -"Werkstudent" -"working student" -"Pflichtpraktikum"'`; live result recorded in the task report | https://de.linkedin.com/jobs/search?keywords=Investment%20Management&location=Deutschland |
| StepStone | works automatically by web search; direct page manual | `site:stepstone.de/jobs "investment management" junior Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned the Investment Management listing page and live roles | https://www.stepstone.de/jobs/investment-management |
| Indeed Germany | manual only | `site:de.indeed.com/jobs "investment management" "entry level" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned no result in this check; do not scrape or sign in | https://de.indeed.com/jobs?q=investment+management&l=Deutschland |
| Xing | works automatically by web search; direct page manual | `site:xing.com/jobs "Investmentmanagement" Trainee Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned a public investment/wealth jobs page | https://www.xing.com/jobs/search?keywords=Investmentmanagement&location=Deutschland |
| Bundesagentur für Arbeit Jobsuche | manual only for this exact query | `site:arbeitsagentur.de/jobsuche/jobdetail "Investmentmanagement" "freiwilliges Praktikum" Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned no result; public Jobsuche itself listed Heilbronn finance roles | https://www.arbeitsagentur.de/jobsuche/suche?angebotsart=1&was=Investmentmanagement&wo=Deutschland |
| Stellenanzeigen.de | works automatically by web search | `site:stellenanzeigen.de/job "investment management" graduate Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned its Investment Manager page and live roles | https://www.stellenanzeigen.de/jobs/investment-management/deutschland/ |
| Jobware | works automatically by web search | `site:jobware.de/jobs "investment management" trainee Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned its Investment jobs page and live roles | https://www.jobware.de/jobs--fuer-investment |
| Kimeta | works automatically by web search | `site:kimeta.de/stellenangebot "Investmentmanagement" Berufseinstieg Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned a public investment posting | https://www.kimeta.de/stellenangebote-investment-management |
| Absolventa | works automatically by web search | `site:absolventa.de/stellenangebote "investment management" internship Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned a public Investment Management internship | https://www.absolventa.de/praktikum/beruf/investment-manager |
| Stellenwerk | manual only for the strict query | `site:stellenwerk.de "Investmentmanagement" Praktikum Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned zero; a broader public finance query returned current postings | https://www.stellenwerk.de/ |
| EnglishJobs.de | works automatically by web search | `site:englishjobs.de "investment management" "voluntary internship" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; broader public check returned finance pages for Germany, Berlin and Frankfurt | https://englishjobs.de/jobs/finance |
| Arbeitnow | manual only for this exact query | `site:arbeitnow.com/jobs "investment management" "entry level" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; exact and broader checks returned zero; no workaround attempted | https://www.arbeitnow.com/jobs |
| eFinancialCareers Germany | works automatically by web search | `site:efinancialcareers.de/jobs-Germany "investment management" junior Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"`; returned the Germany finance job board and current roles | https://www.efinancialcareers.de/ |

Apply the complete English/German area × level cross-product from `search-queries.md`, not only the first-priority sample above.

## Automated company career-page watchlist

Command used for every row:

```text
PYTHONDONTWRITEBYTECODE=1 python3 tools/watchlist.py check --config /tmp/linh-watchlist-candidates.json --out /tmp/linh-watchlist-result.json --hits-out /tmp/linh-watchlist-hits.json
```

These pages were opened by the robots-aware repo tool and returned offer links matching the finance scope. They are in both `ops/watchlist.example.json` and the gitignored live config.

| Source | Status | Matching offer links seen |
|---|---|---:|
| Bright Capital — private credit, Frankfurt | works automatically | 1 |
| Afinum — private equity, Frankfurt/Munich | works automatically | 5 |
| Lennertz — family office, PE/VC | works automatically | 1 |
| DW Real Estate — asset management, Frankfurt | works automatically | 3 |
| LAIQON — asset/wealth management | works automatically | 5 |
| Crossgate — corporate finance/M&A, Frankfurt | works automatically | 3 |
| FalkenSteg — corporate finance/forensic | works automatically | 20 |
| QPLIX — investment finance/wealth tech | works automatically | 14 |
| Merantix — venture capital | works automatically | 5 |
| 360T — treasury/FX/payments, Frankfurt | works automatically | 8 |
| Cashlink — fintech/compliance/risk, Frankfurt | works automatically | 2 |
| Finlex — insurance fintech/transaction risk | works automatically | 2 |
| PKF Wulf — audit/tax/controlling, Stuttgart | works automatically | 51 |
| Munich Re and MEAG — insurance investments | works automatically | 3 |

## Company pages to open manually

The same repo command above produced the recorded result. Keep these out of the JSON watchlist.

| Source | Status | Command/result seen | Ready public link |
|---|---|---|---|
| BNP Paribas Asset Management Frankfurt | failed for automation; manual only | `refused — robots.txt does not allow this page`; no bypass | https://group.bnpparibas/en/careers/all-job-offers/bnp-paribas-asset-management/frankfurt |
| KfW | manual only | fetched, but `0` finance links matched on the listing page | https://jobs.kfw.de/index.php?ac=search_result |
| Mercedes-Benz, Stuttgart | manual only | `0` anchors; list is JavaScript-built | https://jobs.mercedes-benz.com/en |
| Allianz Global Investors / Allianz Investment Management | manual only | fetched, but `0` matching offer anchors; public page showed Germany and Frankfurt counts | https://careers.allianz.com/global/en/search-results?rk=l-allianz-global-investors |
| Porsche / Porsche Financial Services, Stuttgart region | manual only | fetched, but `0` suitable anchors through the repo parser; public page listed 21 finance internships/roles | https://jobs.porsche.com/index.php?ac=search_result&search_criterion_activity_level%5B%5D=128 |
| Union Investment — fund/asset management, Frankfurt | manual only | fetched; the HTML exposed only navigation and share links, not posting anchors | https://jobs.union-investment.de/index.php?ac=search_result |
| Commerzbank — banking/finance/risk | manual only | fetched; the HTML exposed only navigation and share links, not posting anchors | https://jobs.commerzbank.com/?ac=search_result |
| Schwarz Group — finance/accounting/controlling, Neckarsulm/Heilbronn | manual only | fetched; only brand and search-navigation anchors were exposed | https://jobs.schwarz/en/jobsearch |
| Deutsche Bank and DWS — banking/asset management/AFC | manual only | fetched; no posting anchors were exposed | https://careers.db.com/professionals/ |
| BlackRock Germany — investment/portfolio roles | manual only | fetched; only search/navigation anchors were exposed | https://careers.blackrock.com/location/germany-jobs/45831/2921044/2 |

When checking any manual source, filter out working-student-only and mandatory-internship-only postings but list them with the reason. Keep mixed voluntary/mandatory and unspecified internships; flag unspecified type and any current-enrolment requirement.
