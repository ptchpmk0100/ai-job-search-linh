# Template: linh-banner (main format since 2026-12-11)

- **Type:** CV
- **Source extension:** `.tex`
- **Engine/toolchain:** `pdflatex`
- **Page limit:** exactly 1 page
- **Fonts:** Inria Serif (`InriaSerif`, lining figures)
- **Design:** Linh's own CV (the favoured format in her field): blue banner (RGB 46,94,123), round photo, contacts and work authorisation in the banner, centred section titles between bars, timeline dots.

## Compile command

    cd cv && mkdir -p build && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=build <file>.tex && pdflatex -interaction=nonstopmode -halt-on-error -output-directory=build <file>.tex && mv build/<file>.pdf ./

Run it twice or more: the banner and timeline use `remember picture`.

## Style rules

- Master: `cv/main_master_banner.tex`. Start every tailored CV from it; usually only the summary and skill order change.
- Photo: `documents/cv/photo.jpg` (gitignored). Photo, city, work authorisation and language levels are part of this format.
- Section order: summary, Experience, Education, Skills (Finance, Risk & Compliance, Professional, Software, Courses, Languages).
- Dates `Apr 2023 - Jul 2025` with ASCII hyphens. No hyphenation (a split word is a missed keyword).
- Only supported claims. Mark thesis work `(academic)`. Print `Power BI` and `German (B1)` (user's decision, 2026-12-11).
- Grades: `GPA: 1.5 (German scale: 1.0 = best, 4.0 = pass)`; add `current` while the degree is running. Never `x/4.0`, `x/6.0` or `x/1`. German-language CV: `Note: 1,5`.
- Education: GPA, Honor and Thesis each on their own bullet; several honours become sub-bullets. Never join them on one line.
- For a full-time role, leave "Eligible for Internship & Working Student" out of the work authorisation line.
- Check with `tools/verify_pdf.py <pdf> --pages 1 --ascii-dates --clean-words`, then read `pdftotext -raw`: name first, then top to bottom.
- Never send the Canva export to an application portal: its text layer is out of order.
