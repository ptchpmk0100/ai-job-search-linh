# Template: linh-business

- **Type:** CV
- **Source extension:** `.tex`
- **Engine/toolchain:** `pdflatex`
- **Page limit:** exactly 1 page
- **Fonts:** Lato via the `lato` package with T1 encoding
- **Class/packages:** article (A4, 11 pt), fontawesome5, fullpage, titlesec, enumitem, hyperref, lato, fontenc[T1], glyphtounicode

## Compile command

    cd cv && mkdir -p build && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=build <file>.tex && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=build <file>.tex && mv build/<file>.pdf ./

The second pass settles PDF bookmarks. Keep intermediate files under `cv/build/`.

## Style rules

- Single column, A4, black and white, one page, no photo.
- Header: name, international phone, email and confirmed professional links. Omit city/country until confirmed; never print a placeholder.
- Short role-targeted summary: 2-3 sentences, no unsupported claim.
- Default section order for Linh: Professional Experience, Education, Skills, then Certificates and Courses. Investment, finance and risk skills come first.
- Use `\resumeSubheading{Title}{Date}{Organisation}{Location}` for experience and education.
- Bullets begin with a concrete action and state the supported outcome; metrics require evidence.
- Dates use ASCII hyphens and one consistent style.
- Never leave a `[PLACEHOLDER]` in a submitted CV.
- Print no `[confirm]` text and no language level. Show GPA 1.5 and 2.5 without inventing a scale.
- Power BI is supported at beginner-course level only. Add no CFA, FRM, CAIA, Bloomberg, FactSet, Capital IQ, licence, years-of-experience or proficiency claims.
- Full rules: `.claude/skills/job-application-assistant/05-cv-templates.md`.

## Known pitfalls

- Compile with `pdflatex`; the template uses `glyphtounicode`, T1 encoding, and the `lato` package.
- Keep the `microtype` and `\DisableLigatures[T,f]` lines after `lato` in every CV: without them the text layer holds ligature characters ("ﬁnancial") that an ATS cannot match. Check with `tools/verify_pdf.py --clean-words`.
- T1 encoding preserves accented names and place names in the PDF text layer.
- Escape `&`, `%`, `#`, and `_` in body text.
- A bullet that starts with `[` must wrap the text in braces.
- Long headings can collide with the right-hand date; shorten the heading before changing margins or fonts.
- The skeleton is intentionally profile-agnostic and does not compile until placeholders are replaced.
