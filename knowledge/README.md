# knowledge/

Source files for KU's verified knowledge base. Import them with:

```bash
python manage.py import_knowledge --actor <knowledge-manager-username> --dry-run   # check first
python manage.py import_knowledge --actor <knowledge-manager-username>
```

## Format

```markdown
---
type: article          # article, faq or rules
category: admissions   # slug or name of an existing category
language: en           # en or sw
department: Admissions # who owns the information
source: Admissions Office guide
reference: Section 2
review_date: 2026-12-31
---
# Document title (ignored)

## Record title
@review_date: 2027-01-31     (optional settings for this record, directly under the heading)
@keywords: apply, admission  (faq only)
@summary: One sentence.      (article only)

Body text. Everything up to the next ## heading belongs to this record.
```

- Every level-2 heading (`##`) is one record. `###` headings stay inside the body.
- `type: faq` makes each heading a question (a leading `Q:` is removed); `type: article` makes it a titled article.
- `type: rules` files (AI_RULES.md) are not imported; they feed the system prompt.
- Allowed `@` settings: category, review_date, effective_date, keywords, priority, summary.
- Dates use `YYYY-MM-DD`. Status words in front matter (status, verified_by ...) are ignored with a warning.

## What the importer will and will not do

- New records are created as **DRAFT**. It never verifies or publishes anything.
- Text in square brackets such as `[VERIFIED EMAIL]` is a placeholder. Records containing one can be
  imported as drafts but cannot be verified or published until you replace it.
- Re-importing is safe: unchanged records are left alone, drafts are updated in place.
- If the text of a **live** (verified, published or expired) record differs, it is skipped and reported.
  Use `--allow-review-changes` to submit the new text as a new version; the record then leaves the public
  site until a different knowledge manager verifies it again.
- A file with any error imports nothing; other files still import. Duplicate titles are reported.
- `README.md` is ignored.
