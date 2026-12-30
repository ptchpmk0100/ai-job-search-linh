---
framework_version: 1.0.4
---

# Cover Letter Templates and Tailoring Guide

## Template: Custom cover.cls (XeLaTeX)

Cover letters use a custom LaTeX document class (`cover.cls`) with Lato/Raleway fonts.

**Output file:** `cover_letters/cover_<company>_<role>.tex`
**Compile with:** XeLaTeX (cover.cls requires fontspec)
**Font directory:** `cover_letters/OpenFonts/fonts/`

### Compile command

```bash
cd cover_letters && xelatex -interaction=nonstopmode cover_<company>_<role>.tex
```

Expected output: `Output written on cover_<company>_<role>.pdf (1 page, ...)`. Any page count other than 1 is a failure that must be fixed before presenting to the user.

## Compile-and-Inspect Loop (MANDATORY)

After writing the cover letter and before presenting to the user, always compile and visually inspect the PDF. Iterate until the layout is clean:

1. Run `xelatex -interaction=nonstopmode cover_<company>_<role>.tex`
2. Confirm page count is exactly 1 and compile succeeded
3. Read the PDF via the Read tool and visually check: signature fits at the bottom, no text cut off, bullet font matches body

### Known template pitfall: itemize inside `\lettercontent{}`

The `\lettercontent{}` macro appends `\\` to its argument. This breaks when the argument ends in `\end{itemize}` because `\\` has no line to break after the environment closes, producing `! LaTeX Error: There's no line here to end.` and no PDF output.

**Wrong (breaks compile):**
```latex
\lettercontent{Here is how my experience maps:
\begin{itemize}
    \item ...
\end{itemize}}
```

**Correct — close `\lettercontent{}` before the list and wrap the list in the matching Raleway-Medium font so typography stays consistent:**
```latex
\lettercontent{Here is how my experience maps:}

{\raggedright\fontspec[Path = OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont
\begin{itemize}
    \item ...
\end{itemize}\par}
\vspace{6pt}

\lettercontent{[next paragraph]}
```

The font wrapper is mandatory — if you just move `\begin{itemize}` outside `\lettercontent{}` without the `\fontspec` block, bullets render in the default body font (Lato) and visually mismatch the rest of the letter.

## Document Structure

```latex
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
% Cover Letter - [Company], [Role]
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\documentclass[]{cover}
\usepackage{fancyhdr}

\pagestyle{fancy}
\fancyhf{}

\rfoot{Page \thepage \hspace{0pt}}
\thispagestyle{empty}
\renewcommand{\headrulewidth}{0pt}
\begin{document}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     TITLE NAME
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
\namesection{}{\Huge{[YOUR_NAME]}}{  \href{mailto:[YOUR_EMAIL]}{[YOUR_EMAIL]} | [YOUR_PHONE] |  \urlstyle{same}\href{[YOUR_LINKEDIN_URL]}{LinkedIn}
}

%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%
%     MAIN COVER LETTER CONTENT
%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%%

\currentdate{\today}
\lettercontent{Dear [Name/Team],}

\lettercontent{[Opening paragraph - role, connection to background, 2-3 sentences]}

\lettercontent{[Body paragraph - most relevant experience, introducing the bullet list]}

{\raggedright\fontspec[Path = OpenFonts/fonts/raleway/]{Raleway-Medium}\fontsize{11pt}{13pt}\selectfont
\begin{itemize}
    \item {[Concrete achievement/skill 1]}
    \item {[Concrete achievement/skill 2]}
    \item {[Concrete achievement/skill 3]}
\end{itemize}\par}

\lettercontent{[Connection to company - why this role, why this company specifically]}

\lettercontent{[Personal fit paragraph - behavioral strengths, team contribution, 2-3 sentences]}

\lettercontent{I look forward to hearing from you.}

\begin{flushright}
% No trailing \\ inside \closing{} - cover.cls appends its own \\, and a
% doubled break triggers "! LaTeX Error: There's no line here to end."
\closing{Kind regards,}

\signature{[YOUR_NAME]}
\end{flushright}
\end{document}
```

## Key Commands Reference

| Command | Purpose |
|---------|---------|
| `\namesection{}{Name}{contact info}` | Header with name and contact |
| `\currentdate{date}` | Date field (use `\today` or explicit date) |
| `\lettercontent{text}` | Body paragraph (adds spacing after) |
| `\closing{text}` | Closing line |
| `\signature{name}` | Printed name below signature |

## Cover letter rules (from Huong_dan_CV_va_Anschreiben.md, added 2026-11-10)

Source guide: `Huong_dan_CV_va_Anschreiben.md` (repo root). These apply to the cover letter (Anschreiben) and, where noted, to the motivational letter. Where they conflict with older text in this file, these win.

**Same rules as the CV** (see `05-cv-templates.md`, "CV writing rules")
- Use Linh's confirmed email and phone from the profile. Sender city/country, language levels and availability remain `[confirm]` and must be omitted until confirmed. GPA numbers are confirmed but their scales are not; do not discuss a scale.
- Never print a street address in a letter unless the application explicitly requires it.
- Preserve confirmed names and places with their correct diacritics.
- Use posting keywords only where the candidate profile supports them. Never stuff a keyword for a gap.

**Structure (3-4 blocks, 250-300 words of body, exactly one page)**
1. **Opening, 2-3 sentences:** the role applied for, tied at once to the strongest matching background. Never open with "I am writing to apply" or "Hiermit bewerbe ich mich".
2. **Why this company, early:** one concrete product, project or field, independently verified on the company's own site (never from the posting text, never guessed).
3. **What I can solve for them:** forward-looking, 3-5 bullets, each with one concrete proof from confirmed experience, education, or projects.
4. **Short, confident close:** "I look forward to discussing how I can contribute." (DE: "Ich freue mich auf ein persönliches Gespräch.")

**Availability sentence:** write only Linh's confirmed start date, weekly hours, and duration. These remain `[confirm]`; omit the sentence until Linh supplies them.

**Do not write**
- Em dashes (use commas or full stops).
- Stock phrases without proof: "I am passionate about", "great fit", "leverage my skills", "hit the ground running", "team player", "hochmotiviert".
- Hedging or begging ("I think I could maybe contribute"). Write "I bring X, shown by Y."
- A copy of the CV: the letter says why and what next, the CV lists what was done.
- A salary figure, unless the posting demands one. If it does, one number, never a range.

**Salutation:** named contact if the posting gives one ("Dear Ms Müller," / "Sehr geehrte Frau Müller,"), else "Dear Hiring Team," / "Sehr geehrte Damen und Herren,". If the posting gives a phone number, a short call before applying is worth it; only then may the letter thank for the call, and only if it happened.

**Scope:** use the motivational letter as the cover letter only after Linh confirms that preference. Otherwise follow the posting's requested document set.

**Language:** the posting's explicit requirement is a flag because Linh's levels are `[confirm]`. Draft only in a language Linh chooses; never infer ability from the page language, residence or education.

**Skill evidence:** `[unverified]` skills may appear only in a tailored CV skills section when the posting asks for them. Never use one in a letter, story or experience bullet. List every such keyword in the application summary so Linh can confirm it.

**Sample files:** the compiled EN/DE masters in `cv/` show the matching CV style.

## Tailoring Guidelines

### Salutation
- If you know the hiring manager's name: "Dear Mr/Ms [Last name]," inferring the title from the first name given in the posting. If the first name's gender cannot be read with reasonable confidence (unisex, ambiguous, or a name the drafter does not recognize), use the full name instead and skip the title: "Dear [First Last],"
- If you know the team: "Dear [Company] hiring team,"
- Generic: "Dear [Company]," (avoid "To whom it may concern")

### Length - Hard 1-Page Limit
- Target: 1 page including signature block
- Maximum: **never exceed 1 page**
- **Word budget: 250-300 words** of body text (not counting LaTeX markup). This is the safe maximum. 350 words will overflow.
- **Always count**: opening paragraph + bullet list paragraph + closing paragraph = 3 blocks. Add a 4th only if the others are short.
- When adding company-specific content, trim other content to compensate rather than adding net length

### Line Spacing
- Add `\usepackage{setspace}` and `\setstretch{1.0}` if the letter is long and needs to fit on one page
- Use `\vspace{.5cm}` between major sections for readability (only if space permits)

### Bullet Lists
- Place `\begin{itemize}...\end{itemize}` **outside** a `\lettercontent{}` block (see "Known template pitfall" above), wrapped in the matching Raleway-Medium `\fontspec` so the bullet font matches the body
- 3-5 bullets is ideal
- Start each bullet with bold label or action verb
- Use `\textbf{Label:}` for category-style bullets
- A bullet whose text begins with a literal `[` must be braced: `\item {[text]}`. Unbraced, LaTeX parses `[text]` as `\item`'s optional label and renders it off the left page edge, missing from the PDF text layer entirely

### LaTeX Special Characters
Escape these wherever they appear in body text:
- Ampersand: `\&` (company names: Brüel \& Kjær, H\&M) - unescaped, the compile fails loudly
- Percent: `\%` ("grew revenue 30\%") - unescaped, it does **not** fail: everything after the `%` on that line is silently eaten as a LaTeX comment
- Dollar: `\$`, hash: `\#`, underscore: `\_`
- Tilde: `\textasciitilde{}`, caret: `\textasciicircum{}`, backslash: `\textbackslash{}`

### Language of the Letter
- The Language Gate in `04-job-evaluation.md` flags requirements; it never decides eligibility. Linh's language levels are `[confirm]`.
- A posting's page language does not prove the role's working language or Linh's ability to submit in that language.
- Ask Linh to choose before drafting in a language whose level is unconfirmed.
- A German letter: same template structure; salutation "Sehr geehrte Damen und Herren," (or the named person, "Sehr geehrte Frau/Herr Nachname,"); closing "Mit freundlichen Grüßen,"; date as "27. Oktober 2026"; keep sentences plain and short enough that the candidate can defend them; add a line to the report noting it was drafted for review by a German speaker.
- English letter to a German employer: "Dear Hiring Team," or the named person; closing "Kind regards,"; date in the same long form is fine.
- Do not mention date of birth, nationality or marital status. Mention work-rights or availability only as the Work-rights Gate allows.

## Checklist Before Finalizing
- [ ] No em-dashes (use commas or periods instead)
- [ ] No cliches or empty filler
- [ ] Every claim backed by specific example
- [ ] Forward-looking framing: focuses on tasks you'll solve, not just past duties
- [ ] Motivation section references this specific company's mission/values
- [ ] Company name and role are correct throughout
- [ ] Date is current
- [ ] Fits on one page
- [ ] Language matches the job posting language
- [ ] Salutation is appropriate (named person if possible)
- [ ] Gaps named in the evaluation are acknowledged honestly, not hidden and not apologised for
- [ ] Every experience and project claim matches `CLAUDE.md`
- [ ] Headline is engaging and specific, not generic
- [ ] No street address anywhere; phone is `+49 157 57954594`; sender location remains omitted while `[confirm]`
- [ ] No `[unverified]` skill appears in the letter; any used in the CV skills section is listed in the application summary
- [ ] Opening is 2-3 sentences and names the role; no "I am writing to apply"
- [ ] Company reason appears early and was verified on the company's own site
- [ ] Availability sentence states only confirmed facts
- [ ] Posting keywords used where true, none stuffed

## Submission Guidelines (Best Practice)
- Submit only the documents the employer requests
- Export as PDF to preserve formatting
- Name files clearly: "[Your Name] CV" and "[Your Name] Cover Letter"
- Follow all employer instructions regarding anonymity or specific materials
