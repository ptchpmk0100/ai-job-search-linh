# Search Queries for Linh

Germany is confirmed. The search covers the whole business field an MBA opens, not only banking (`CLAUDE.md`, Search priority). Target cities, preferred industries, languages, residence/work permission and earliest start remain `[confirm]`; they are flags, never search exclusions. Search public, logged-out sources only. Do not use email alerts, accounts, cookies, saved searches or signed-in browsers.

## Included levels and exclusions

Run each area term below with every included level in both languages:

- English levels: `junior`, `entry level`, `graduate`, `trainee`, `voluntary internship`, `internship`
- German levels: `Junior`, `Berufseinstieg`, `Absolvent`, `Trainee`, `freiwilliges Praktikum`, `Praktikum`
- Append to every query: `-"Werkstudent" -"working student" -"Pflichtpraktikum"`

Exact English form:

```text
"<English area>" "<English level>" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
```

Exact German form:

```text
"<German area>" "<German level>" Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
```

This is a cross product: every term below × all six levels in the matching language. `internship` / `Praktikum` results are kept when the posting is silent about internship type and flagged `internship-type-check`. A posting accepting voluntary and mandatory interns is kept. Only working-student-only and mandatory-internship-only postings are excluded, and they remain visible with the reason.

## Area terms, in search order (reference, never a limit)

Linh's MBA opens the whole business field, so the search is not limited to banking or finance (`CLAUDE.md`, Search priority). The groups below follow that priority. `tools/search_queries.py` holds the grouped LinkedIn queries that run every time; the lists here are the wider vocabulary for the public web-search route and for adding terms. Add any other entry-level business title that fits; a title missing here is still in scope. Breadth is discovery only: it never raises a fit score or turns studied or basic exposure into work experience.

### 1. Strategy, business analysis and consulting (first priority)

Strategy Analyst, Junior Strategy Consultant, Corporate Strategy Analyst, Business Analyst, Strategy & Operations Analyst, Strategic Planning Analyst, Strategy & Transformation Analyst, Business Development Analyst, Junior Business Development Manager, Market Intelligence Analyst, Competitive Intelligence Analyst, Market Research Analyst, Management Consulting Analyst, Junior (Management) Consultant, Internal Consultant, Business Performance Analyst, Corporate Development Analyst, Management Trainee, Graduate Programme (Rotational), Assistant to the CEO / Managing Director, Chief of Staff Assistant, Innovation / Venture Builder Analyst, Digital Transformation Consultant (Junior).
German: Unternehmensberatung, Strategieberatung, Junior Berater, Geschäftsentwicklung, Marktanalyse, Wettbewerbsanalyse, Traineeprogramm, Nachwuchsführungskraft, Assistenz der Geschäftsführung, Referent Strategie.

### 2. Project and programme management

Project Management Assistant, Project Coordinator, Junior Project Manager, PMO Analyst, PMO Coordinator, Program Management Assistant, Assistant Project Manager, Project Controller, Project Support Specialist, Project Operations Analyst, Technical / IT Project Coordinator, Change Management Analyst, Transformation Office Analyst, Junior Scrum Master / Agile Coordinator, Product Owner (Junior).
German: Projektassistenz, Projektkoordination, Projektmanagement, Projektcontrolling, Change Management, Transformationsbüro.

### 3. Finance, investment and risk

- Investment, fund and asset management: Investment Analyst (Junior, Trainee programme), Fund Analyst, Private Equity Analyst, Venture Capital Analyst or Associate, Portfolio Analyst, Portfolio Management Assistant, Asset Management Analyst, Real Estate Investment Analyst, Infrastructure Investment Analyst, Investment Due Diligence Analyst, Investment Research Analyst, Fund Operations Analyst, Family Office Analyst, Investor Relations Analyst, Alternative Investments Analyst, Impact Investment Analyst. German: Investmentmanagement, Vermögensverwaltung, Portfolioanalyse, Fondsmanagement, Unternehmensbewertung.
- Banking and corporate finance: Financial Analyst, Corporate Finance Analyst, Investment Banking Analyst, M&A Analyst, Credit Analyst, Equity Research Analyst, FP&A Analyst, Controlling Analyst / Junior Controller, Business Controller, Cost Controlling Analyst, Treasury Analyst, Valuation Analyst, Relationship Manager Assistant (Corporate Banking), Graduate Trainee Banking, Transaction Services Analyst (Big 4), Internal Audit Assistant, Audit and Tax Assistant. German: Firmenkundengeschäft, Kreditanalyse, Controlling, Finanzplanung, Rechnungswesen, Wirtschaftsprüfung, Steuern, Transaktionsberatung.
- ESG and sustainable finance (thesis): ESG Analyst, Sustainable Finance Analyst, ESG Investment Analyst, ESG Data Analyst, SFDR / Regulatory Reporting Analyst, Sustainability Reporting Analyst (CSRD), ESG Risk Analyst, Climate Risk Analyst, Green Finance Analyst, EU Taxonomy Analyst, Responsible Investment Analyst, Sustainability Consultant, Sustainability Manager (Junior). German: Nachhaltigkeitsberichterstattung, nachhaltige Finanzierung.
- Risk, compliance and financial crime (CIMB): Risk Analyst, Credit / Operational / Market Risk Analyst, Enterprise Risk Management Analyst, Compliance Analyst, KYC / AML Analyst, Financial Crime Analyst, Fraud Analyst, Fraud Prevention Specialist, Transaction Monitoring Analyst, Sanctions Screening Analyst, Regulatory Compliance Analyst, Third-Party Risk Analyst, Internal Audit Associate, Risk & Controls Analyst, Onboarding / KYC Operations Specialist, Model Validation Analyst, Risk Reporting Analyst. German: Risikomanagement, Geldwäscheprävention, Betrugserkennung, Compliance.
- Fintech, payments, insurance, real estate: Product Analyst (Fintech), Fintech Operations Specialist, Payments Analyst, Insurance Analyst, Real Estate Finance Analyst, Consulting Analyst Risk & Regulatory Advisory (Big 4 or boutique), Finance Transformation Analyst, Finance Systems Analyst. German: Fintech, Zahlungsverkehr, Versicherung, Immobilienfinanzierung, regulatorisches Meldewesen.

### 4. Operations, production, supply chain and procurement (Mercedes-Benz)

Production Planner, Production Planning Analyst, Production Controller, Production Coordinator, Production Administrator, Operations Analyst, Operations Coordinator, Operations Manager Trainee, Business Operations Analyst, Manufacturing Operations Analyst, Plant Controlling Analyst, Lean / Continuous Improvement Specialist, Process Excellence Analyst, Process Improvement Analyst, Quality Management Assistant, Operational Excellence Trainee, Supply Chain Analyst / Planner, Demand Planner, Procurement / Purchasing Analyst, Strategic Purchasing Assistant, Junior Buyer, Sourcing Analyst, Supplier Management Coordinator, Logistics Coordinator / Analyst, Materials Planner, Category Management Analyst, Supply Chain Risk Analyst, Import/Export Coordinator, Order Management Specialist.
German: Produktionsplanung, Produktionscontrolling, Prozessoptimierung, Einkauf, Einkäufer, Disposition, Lieferkettenmanagement, Logistik, Qualitätsmanagement.

### 5. Data, reporting and product

Reporting Analyst, Data Analyst (Business / Finance), Business Intelligence Analyst, Performance Analyst, KPI / Performance Management Analyst, Data Quality Analyst, Sales Analyst, Pricing Analyst, Revenue Analyst, Product Analyst, Digital Business Analyst, Customer Analytics Analyst. German: Berichtswesen, Datenanalyse, Controlling Reporting.

### 6. Sales, marketing, HR and corporate functions

Key Account Manager (Junior), Sales Operations Analyst, Customer Success Manager (Junior), Account Manager (International), Marketing Analyst, Market Research Analyst, HR Business Partner Assistant, HR Analyst / People Analytics, Talent Acquisition Specialist (Junior), International Mobility Coordinator, Regulatory Affairs Coordinator, Corporate Governance Coordinator, Public Affairs / Policy Analyst (Junior). German: Vertriebsinnendienst, Kundenbetreuung, Personalreferent, Recruiting.

A level qualifier is required in every query (see the cross product above). Titles that carry a Manager or Head label are checked against the level marker: a "Manager" title is above target level only when the posting asks for several years of experience.

## Installed portal CLI

Use only `.agents/skills/linkedin-search`, which searches LinkedIn's public job pages and is suitable for business roles. Run the sixteen grouped queries in `tools/search_queries.py` (run by `tools/portal_prefetch.py`); location is `Germany`, limit is 20, and no login is used. The installed `freehire-search` skill is tech-first and is not used for Linh's business search. The disabled Denmark skills do not match the confirmed country.

## Exact public web-search queries

For each source, replace `<terms>` with one cross-product query above, including all three exclusions. These are web-search queries, not instructions to scrape a portal that blocks automation.

```text
site:stepstone.de/jobs <terms>
site:de.indeed.com/jobs <terms>
site:de.linkedin.com/jobs/view <terms>
site:xing.com/jobs <terms>
site:arbeitsagentur.de/jobsuche/jobdetail <terms>
site:stellenanzeigen.de/job <terms>
site:jobware.de/jobs <terms>
site:kimeta.de/stellenangebot <terms>
site:absolventa.de/stellenangebote <terms>
site:stellenwerk.de <terms>
site:englishjobs.de <terms>
site:arbeitnow.com/jobs <terms>
site:efinancialcareers.de/jobs-Germany <terms>
```

Example exact queries, one per source, rotating the field (first priority first):

```text
site:stepstone.de/jobs "strategy analyst" junior Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:de.indeed.com/jobs "business analyst" "entry level" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:de.linkedin.com/jobs/view "Unternehmensberatung" Absolvent Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:xing.com/jobs "Projektkoordination" Trainee Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:arbeitsagentur.de/jobsuche/jobdetail "Einkauf" "freiwilliges Praktikum" Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:stellenanzeigen.de/job "management trainee" graduate Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:jobware.de/jobs "supply chain" trainee Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:kimeta.de/stellenangebot "Produktionsplanung" Berufseinstieg Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:absolventa.de/stellenangebote "business development" internship Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:stellenwerk.de "Controlling" Praktikum Deutschland -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:englishjobs.de "project coordinator" "voluntary internship" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:arbeitnow.com/jobs "reporting analyst" "entry level" Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
site:efinancialcareers.de/jobs-Germany "investment analyst" junior Germany -"Werkstudent" -"working student" -"Pflichtpraktikum"
```

## Decision and presentation rules

- The system finds and suggests; Linh decides.
- Never drop, hide or skip a posting for weak fit, low score, missing experience or a different field. Show score, label, evidence level (`done it`, `studied it`, `basic`, `none`) and gaps.
- A top-N or scoring limit may control detailed processing, but all remaining postings must appear in a compact table with title, company, URL and reason they were not detailed yet.
- Work rights, language, eligibility and current-enrolment requirements are flags. For internships requiring current enrolment, flag `Graduation 12.2026; enrolment end date [confirm]`. State no legal conclusion.
- Only working-student-only and mandatory-internship-only roles are excluded by Linh's stated rules; list them with the reason. Handle duplicates, closed and scam postings under the existing safety rules.
- Never apply, mark `not interested`, or change an application status without Linh's choice.
