**What this page is.** The privacy page, the beta terms and the consent screen, drafted from what the service
really keeps (owner decision 38). Each draft is below as the site shows it, then the facts behind every claim
(F1-F35, each pointing at the code or config). Nothing goes live until you approve the final text: until then the
site shows a yellow **"Draft, not approved"** banner on all three (private tester build only).

**How to approve.** Answer the choices below (or say "your picks"), fill the three blanks (name, country, contact
address), and say "approve the legal text". We then change each draft's `Status: draft` line to
`Status: approved <date>`; the banner disappears and the words are what you approved, word for word
(`web/scripts/legal_words.mjs` copies them; a test fails if the site's words and the drafts ever differ).

**Where the data goes (today)**

```mermaid
flowchart LR
  U["Your phone / computer"] -- "originals (with location)" --> R2o["Cloudflare R2<br/>originals<br/><b>7 days</b>"]
  R2o --> M["Modal computers<br/>prepare photos, find + group faces<br/>working copies <b>7 days unused</b>"]
  M -- "screen + full copies (no location), face pictures" --> R2a["Cloudflare R2<br/>album files<br/><b>until you delete + 30 days</b>"]
  M -- "picks, reasons, face boxes, names, date + place numbers" --> N["Neon database (US East)<br/><b>until you delete + 30 days</b>"]
  M -. "face fingerprints + scores (cache)" .-> C["Neon feature cache<br/><b>no expiry: gap C1</b>"]
  U -- "sign-in" --> K["Clerk<br/>email, sign-in id"]
  classDef gap fill:#FDECEC,stroke:#B3261E,color:#1B1714
  class C gap
```

## Your choices

| # | Choice | Options | Our pick | Cost |
|---|---|---|---|---|
| C1 | **Face data left behind on delete** (F7, F8): face fingerprints and photo scores stay in the feature cache with no expiry; the worker's folder on Modal may keep each album's results | (a) fix before the beta widens: remove them with the album and give the cache a 7-day limit for uploads; (b) keep and say so (the draft's line "Not yet removed on delete") | **(a)**: a privacy page should not need that line; BIPA-style laws want a destruction deadline | ~1-2 days (a sighting + a small spec); until then the line stays |
| C2 | **Withdrawing face grouping** (F30, REVIEW F12) | (a) as today: no new album until you agree again, existing albums keep their people; (b) also remove face data from every album; (c) let albums be made without people (the `minimal` style) | **(b) + (c)**: consent then is never a condition of using Albumify, and withdrawing really removes it | ~2-3 days; the Account note and the consent text change with it (both are marked TODO) |
| C3 | **Regions** (F19-F21) | (a) pin processing to US regions in Modal and set R2's location, then say "in the United States"; (b) as drafted: "these companies are based in the United States, so your data may be processed there" | **(b) for the invite-only beta**, (a) before opening to everyone | (a): a Modal setting (may need a paid plan) + checking R2's bucket location |
| C4 | **Who we are** | your name, country, and a contact address (a new address such as privacy@&lt;domain&gt; is better than a personal one) | a dedicated address once the domain exists (15 Feb); your own until then | none |
| C5 | **Governing law** | leave out (jurisdiction-neutral, as drafted), or name your country's law and courts | leave out for the beta; add with the lawyer | none |
| C6 | **Age and notice** | minimum age 18 (as drafted) or 16; days of notice before the beta ends | **18**, **30 days** | none |
| C7 | **Retention periods** | as today: originals 7 days, deleted albums 30 days, albums until you delete them; add: accounts unused for 12 months are removed after a warning | as today, plus the 12-month rule before launch | the 12-month rule: ~1 day |
| C8 | **A lawyer** (spec-122 open decision) | our draft only; a lawyer now; a lawyer before opening to everyone | **a lawyer before opening to everyone** (their checklist is at the end) | a lawyer's fee later |
