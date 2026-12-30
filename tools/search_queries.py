"""The LinkedIn query groups of /daily (one place, so the window state and the runner agree).

Linh's decision of 2026-12-11: 80% finance, 20% banking, led by the MBA (not the B.Sc.). 20 groups: 16 finance
and 4 banking. Four of the finance groups and one banking group ask for English-speaking postings, or ones that
call German a plus. The search wording never hides a posting and never raises a fit score (CLAUDE.md).

Each group is one boolean LinkedIn query: area terms AND an entry level term, minus the role types Linh
excludes. The group number is the query prefix `li-<n>` that `search_window` tracks.
"""

EXCLUDES = '-"Werkstudent" -"working student" -"Pflichtpraktikum"'
LEVELS = '(junior OR "entry level" OR graduate OR trainee OR internship OR Praktikum OR Berufseinsteiger OR Absolvent)'
ENGLISH = ('("English speaking" OR "working language is English" OR "fluent in English" OR "German is a plus" OR '
           '"German is an advantage" OR "German not required")')

# (label, area terms, ask for English-friendly wording)
GROUPS = [
    ("investment and asset management",
     '"investment management" OR Investmentmanagement OR "investment analyst" OR "asset management" OR "fund analyst"', False),
    ("portfolio, wealth and investor relations",
     '"portfolio analyst" OR "portfolio management" OR "wealth management" OR "family office" OR "investor relations" OR "alternative investments"', False),
    ("private equity and venture capital",
     '"private equity" OR "venture capital" OR "private debt" OR "infrastructure investment"', False),
    ("corporate finance, M&A and valuation",
     '"corporate finance" OR M&A OR valuation OR "due diligence" OR "transaction services" OR Unternehmensbewertung', False),
    ("financial analysis and FP&A",
     '"financial analyst" OR FP&A OR "finance analyst" OR "financial planning" OR Finanzanalyse', False),
    ("controlling",
     'controlling OR "business controller" OR "finance controller" OR "cost controlling" OR Finanzcontrolling', False),
    ("sustainable finance and ESG",
     '"sustainable finance" OR ESG OR SFDR OR "EU taxonomy" OR "responsible investment" OR CSRD', False),
    ("treasury and accounting",
     'treasury OR "cash management" OR "finance trainee" OR accounting OR IFRS', False),
    ("audit, tax and financial advisory",
     'audit OR "financial advisory" OR "financial consulting" OR "deal advisory" OR "transfer pricing" OR Wirtschaftsprüfung', False),
    ("finance risk, regulatory reporting",
     '"financial risk" OR "market risk" OR "risk analyst" OR "regulatory reporting" OR "model validation" OR Risikocontrolling', False),
    ("fintech, payments, insurance, real estate finance",
     'fintech OR payments OR "insurance analyst" OR "real estate finance" OR "finance transformation" OR "finance systems"', False),
    ("finance graduate and trainee programmes",
     '"finance graduate programme" OR "finance graduate program" OR "finance traineeship" OR "Traineeprogramm Finanzen" OR "graduate programme finance"', False),
    ("English-speaking: investment and PE",
     '"investment analyst" OR "asset management" OR "private equity" OR "venture capital"', True),
    ("English-speaking: finance and controlling",
     '"financial analyst" OR controlling OR FP&A OR treasury', True),
    ("English-speaking: M&A and advisory",
     '"corporate finance" OR M&A OR valuation OR "transaction services"', True),
    ("English-speaking: risk, ESG and reporting",
     'ESG OR "sustainable finance" OR "risk analyst" OR "regulatory reporting"', True),
    ("corporate and commercial banking, credit",
     '"commercial banking" OR "corporate banking" OR "credit analyst" OR "relationship manager" OR Firmenkundenbetreuung OR Kreditanalyse', False),
    ("investment banking and markets",
     '"investment banking" OR "capital markets" OR "equity research" OR "debt capital markets" OR "banking analyst"', False),
    ("financial crime, KYC and bank compliance",
     'AML OR KYC OR "financial crime" OR "transaction monitoring" OR "fraud analyst" OR "bank compliance"', False),
    ("English-speaking: banking",
     'bank OR banking OR "credit analyst" OR KYC', True),
]
BANKING_GROUPS = 4  # the last four; 20% of the groups

LINKEDIN_QUERIES = [f"({terms}) {LEVELS} {ENGLISH + ' ' if english else ''}{EXCLUDES}" for _label, terms, english in GROUPS]
LABELS = [label for label, _terms, _english in GROUPS]
LINKEDIN_PREFIXES = tuple(f"li-{n}" for n in range(1, len(GROUPS) + 1))
