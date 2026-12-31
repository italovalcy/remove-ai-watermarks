# Academic PDFs for learn-style

Use python3 scripts/review.py learn-style --input PATH --corpus-dir NEW_PRIVATE_DIR.
Only the PDF extracts go into that directory. Include any designated plain text
samples separately when reading a mixed collection. Use a fresh directory outside
the input and repository. Do not upload papers to conversion services.

Poppler pdftotext -bbox-layout supplies coordinates. The importer estimates
one or two columns, skips common front matter until Abstract, Resumo,
Introduction, Introdução or an explicitly included heading and stops at known
bibliography or biography headings. Companion JSON uses the same basename
as the PDF. Match headings without numbering, case insensitive, keeping accents.
Exclude takes priority. Lettered and decimal subsections normally inherit
the parent. Exact matching and section boundaries are heuristic.

Check the report against the PDF and inspect extracted Markdown before using it.
Verify column order, missing paragraphs, attribution, line-end hyphens, repeated
headers, citations, math, tables and captions. Hard hyphens are preserved.
Mixed layouts, typography and unnumbered sections can defeat segmentation.
Correct the exported copy and rerun learn-style on the corrected folder if needed.
The standard text analyzer skips markup-heavy lines including bracketed citations.
Avoid treating metrics as exact. Separate languages and genres manually.
Do not infer authorship from author order. Request author-selected sections for
ambiguous coauthored material. Flag AI-assisted samples for separate review.

No OCR. Pages without text are skipped and listed in warnings. Check them for scans. Import stops for wholly textless PDFs, unreadable PDFs or
missing requested sections. Isolate the affected file and use an authorized
searchable copy. Continue with references/profile.md after checking the corpus.
