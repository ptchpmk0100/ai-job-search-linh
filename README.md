# Linh's job-search workspace

![Job-search routes](assets/readme/hero.svg)

This repository helps Phan Thuy Linh find and assess public German entry-level
business vacancies (strategy, consulting, project work, finance, operations,
supply chain, data and corporate functions), then prepare evidence-based
application documents. Search order is in `CLAUDE.md`, Search priority. The
system finds and suggests; Linh decides.

## Start

### 1. Fork and clone

If this workspace is ever copied from its upstream public repository, note that
`gh repo fork` creates a public fork for a public source. `/setup` writes personal
data into tracked files. Use the private-remote recipe in `SETUP.md` section 8
before publishing personal data. This prepared Linh workspace should normally be
used locally and must not be published without her review.

```bash
cd "<repo folder>"
claude
```

Use `/daily` for an account-free public search, `/scrape` for a focused search,
`/rank` to compare visible results, and `/apply` only to prepare local drafts.
No command may apply, mark a posting not interested, or change an application
status without Linh's explicit choice. Low scores, missing experience and a
different finance area never hide a posting: the output shows the score,
evidence level and gaps. Working-student-only and mandatory-internship-only
postings are listed separately with their exclusion reasons.

## External steps

Email, calendar, Drive, signed-in browsers and authenticated portals remain
disabled. Notion is enabled only for Linh's fixed Applications Pipeline and
Daily Job Digest containers recorded in gitignored state; the commands never
search or access another Notion page. Daily searches use public portal pages
and company career pages directly. No timer or schedule is installed.

## Facts Linh must confirm

- Target cities, residence and work-permit/work-rights status
- Language names and levels, and preferred application-document language
- Earliest start date
- Preferred industries and any other deal-breakers
- Referees and salary expectations
- GPA scales for the stated values 1.5 and 2.5
- Enrolment end date for internships that require current enrolment
- Other professional links, if any
- Work-environment preferences, tasks that energise or drain her, study-calendar
  constraints, and professional-development priorities

The supplied profile statement says “MBA graduate,” while the recorded
graduation date is December 2026. Before that date, check this wording for every
application. Do not silently change the master CV statement.

Every skill marked `[unverified]` in the candidate profile must be confirmed
before it is relied on in an application. The complete checklist is
[`ops/SKILLS_TO_CONFIRM.md`](ops/SKILLS_TO_CONFIRM.md). Until confirmed, such a
keyword may appear only in the CV skills section when a posting explicitly asks
for it; it may never support an experience bullet, story or letter claim, and
the application summary must list it for Linh.

The canonical profile and rules are in [`CLAUDE.md`](CLAUDE.md) and
[`01-candidate-profile.md`](.claude/skills/job-application-assistant/01-candidate-profile.md).
The one-page master CV is [`cv/main_master.pdf`](cv/main_master.pdf).
