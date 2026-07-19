# Reddit Import Design

**Date:** 2026-07-19  
**Status:** Approved in conversation  
**Scope:** Non-commercial ingestion of public quotation posts from `r/Offertes`

## Objective

Replace the fictional public dataset with an automatically maintained index of real quotation posts from `r/Offertes`. The index must help visitors compare quotations by category, components, price, date, country, and region while retaining a direct link to the original Reddit post.

The initial project is non-commercial. Advertising, subscriptions, paid access, licensing, or another commercial use requires separate written permission from Reddit before Reddit-backed functionality is used commercially.

## Access and policy boundary

The integration uses only Reddit's approved OAuth Data API. It does not scrape Reddit HTML, bypass listing or rate limits, mask its identity, or use unapproved third-party archives. Production access remains disabled until Reddit explicitly approves the application and valid credentials are configured.

The app is read-only. It does not post, comment, vote, send messages, moderate communities, or act on behalf of a Reddit user. The requested scope is limited to `r/Offertes` and the minimum API permissions required to read public submissions.

Reddit content is not used to train an AI or machine-learning model. The system does not profile authors, infer sensitive attributes, match Reddit identities to off-platform identities, or expose author-based search.

## Architecture

The ingestion pipeline is kept behind the existing Django ingestion boundary:

1. An OAuth client requests permitted public submissions from `r/Offertes`.
2. The source service normalizes Reddit identifiers, URLs, timestamps, and source state.
3. A text and OCR extraction service derives quotation facts from the post and permitted public attachments.
4. A privacy filter removes personal and transactional identifiers.
5. Classification services determine category, components, price, date, country, and region with per-field confidence.
6. Domain validation decides whether the offer can be published or must enter the internal review queue.
7. Synchronization updates, hides, or removes public records when the source changes or disappears.

The Reddit client, extractors, classifiers, and publisher are separate components so they can be tested independently with recorded fictional responses. The existing fixture importer remains available for tests but fictional offers are removed from the public local database before the real-data phase.

## Stored data

For each source submission the system stores only the data required to synchronize and display the quotation index:

- Reddit submission ID and canonical URL;
- title and quotation-relevant text;
- published, modified, and last-synchronized timestamps;
- active, changed, removed, or inaccessible source state;
- processing state and retry metadata;
- category and structured components;
- total amount, currency, and quotation date;
- country, region, and municipality when reliably present;
- confidence for automatically derived values.

The public site does not mirror Reddit images. Permitted images may be processed transiently for OCR, but downloaded originals and OCR working files are not published or committed. Visitors use the canonical Reddit link to view the source material.

## Extraction and classification

Title and body text are processed first. Local OCR is used when important quotation information exists only in an image. Extraction supports Dutch and Belgian price and date formats and recognizes totals, VAT, quantities, units, brands, models, capacity, materials, labor, and installation lines.

The classifier supports all existing taxonomy categories, including air conditioning, solar panels, heat pumps, kitchens, bathrooms, frames and glazing, roofing, and electrical work. Unknown subjects use the `Overig` fallback. A single quotation may have multiple structured components.

Every derived field receives high, medium, or low confidence. Low-confidence values are omitted or displayed as unknown rather than asserted as fact. Conflicting totals, dates, or locations are not resolved by guessing.

A submission is publishable only when it has a valid source identity and URL, represents an actual quotation, has a category, contains enough useful quotation information, passes privacy filtering, and satisfies domain validation. Posts that merely request contractor recommendations without presenting a quotation are not published as offers.

## Privacy and content handling

Before storage or display, the privacy filter removes or masks:

- telephone numbers and email addresses;
- IBANs and other payment identifiers;
- customer names and signatures;
- full residential addresses;
- customer, quotation, invoice, and account numbers.

Business names may remain when they are clearly part of the quotation, but the app does not enrich them with unrelated data. Reddit usernames are not required for comparison and are not exposed as indexed data.

When a source is deleted, removed, or becomes inaccessible, its public offer is hidden. Known sources are revisited over time so deletions and edits propagate. Internal retention is limited to source identity, state, and the technical information necessary to prevent re-publication and diagnose synchronization.

## Historical and recurring synchronization

After approval, an initial backfill walks all submissions exposed through the approved API. Official listing orders may be used to improve coverage, but the integration does not circumvent Reddit's historical or pagination limits. The product therefore promises the maximum history made available by the approved API, not a complete archive.

Reddit submission IDs provide idempotency. Overlapping backfill and incremental runs update the same source instead of creating duplicate offers.

The initial local schedule is:

- every six hours: fetch new and recently changed submissions, process retries, and publish valid offers;
- daily: gradually recheck older known sources for edits, removals, and accessibility;
- after downtime: continue from the stored synchronization cursor and safely overlap recent data.

Windows Task Scheduler invokes Django management commands while the project remains local. No imports run while the computer is off; the next run catches up. A future hosted scheduler can invoke the same commands without changing domain logic.

Temporary network, authentication, rate-limit, or server failures never delete a valid existing offer. Retries use increasing delays and bounded attempt counts. One failed record does not abort the batch. Each run records counts for fetched, new, changed, published, skipped, removed, and failed records.

## GitHub and secret management

The source code will be published in a public GitHub repository for Reddit's review. The repository includes:

- an English README describing purpose, scope, installation, and tests;
- privacy, deletion, and non-commercial-use documentation;
- a sample configuration containing placeholders only;
- the Reddit access-request description;
- a notice that live ingestion is disabled without approval.

The repository excludes `.env` files, OAuth credentials and tokens, the local database, logs, downloaded media, OCR artifacts, and personal data. The OAuth client uses a truthful, recognizable User-Agent containing the project name, version, and contact Reddit account. Missing credentials cause the import command to fail safely without affecting the public website.

## Access request workflow

The delivery order is:

1. remove fictional public records from the local database;
2. audit the repository for secrets and personal data;
3. publish the sanitized repository on GitHub;
4. add the repository URL to the Reddit Data API request;
5. submit the non-commercial, read-only request for `r/Offertes`;
6. build and test the adapter against fictional recorded responses while approval is pending;
7. configure OAuth and perform a small controlled live import after approval;
8. enable recurring synchronization only after the trial import passes acceptance checks.

## Error handling and review queue

Source and import state remain explicit. Records transition independently through pending, processing, processed, and failed states, while source state tracks active, changed, removed, and inaccessible content.

Privacy failures, insufficient quotation content, conflicting facts, and validation errors prevent automatic publication. Such records enter an internal review queue. Routine valid records require no manual action, and failures remain visible through Django administration and run summaries.

## Testing strategy

Automated tests use fictional local Reddit responses and never require live API access. Coverage includes:

- complete text quotations;
- image-only quotations and OCR output;
- Dutch and Belgian currencies, amounts, VAT, and dates;
- multiple components and line items;
- missing or conflicting totals;
- posts that do not contain an actual quotation;
- all supported personal-data patterns;
- changed, deleted, removed, and inaccessible submissions;
- repeated import of the same Reddit ID;
- pagination, rate limits, timeouts, authentication, and server failures;
- unknown subjects falling back to `Overig`;
- confidence thresholds and publication gating.

Regression tests confirm existing public filters, source links, and domain invariants. Repository checks confirm that secrets and local artifacts are not tracked.

## Acceptance criteria

Before recurring live import is enabled:

- the complete Django test suite passes;
- Django system and migration checks pass;
- a clean installation succeeds from the public repository;
- repeated imports produce no duplicate offers;
- low-confidence values are not presented as facts;
- privacy fixtures never reach public output;
- removed or inaccessible sources are hidden;
- missing or invalid OAuth configuration fails safely;
- a small approved live trial produces correct source links, categories, amounts, locations, and privacy filtering.

Only after those checks pass may historical backfill and the recurring local schedule be activated.

## Explicitly deferred work

- commercial use or monetization;
- access to subreddits other than `r/Offertes`;
- user accounts, voting, commenting, or messaging;
- a completeness guarantee beyond Reddit's approved historical access;
- permanent mirroring of Reddit images;
- training models on Reddit content;
- continuous cloud hosting.
