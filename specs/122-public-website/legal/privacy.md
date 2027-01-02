# Privacy
Status: draft
<!-- site text starts -->
Albumify is an invite-only beta. This page says what we keep, where, for how long, and what you can do about it. Every claim here is checked against how the service works today.

## Who we are
Albumify is run by [owner's name], [country]. Write to [contact address] about anything on this page. We answer within 30 days.

## What we keep and for how long
- Your original photos: deleted 7 days after your upload finishes. They are kept a little longer only if an album you asked for has not started yet.
- Smaller working copies we make to choose your photos: deleted once no album has used them for 7 days.
- Face fingerprints and photo scores worked out from your photos, kept so the same photo isn't worked out twice: deleted once nothing has used them for 7 days.
- Your album: a screen copy and a full-size copy of each photo, with the location removed, the face pictures and names you gave, and why each photo was picked or left out. Kept until you delete the album.
- The date and place each photo was taken, as numbers in our database, to order and group your album. They are never shown to anyone or put in a photo you save. They go when the album goes.
- Your account: your email, your sign-in id, when you joined, and the dates you agreed to face grouping and to the beta terms.
- Each upload: the file names, sizes and types, the trip name, and when it was sent.
- A report you send about a photo: what you wrote and, if you gave one, how to reach you. It goes when the album or account goes.

## Deleting
- Delete an album and it is hidden at once. You can restore it for 30 days; then it is removed with its copies, face pictures and reports. It still counts toward this month's albums.
- "Delete for good now" removes it at once. We keep only a count, with no file names or trip name, until the month ends, so the monthly limit still works.
- Delete your account and every album is hidden at once. You can restore it for 30 days; then everything is removed. Until the button is on the Account page, write to [contact address] and we will do it.
- When an album is removed (at once with "Delete for good now", or after the 30 days), the face fingerprints and photo scores worked out from its photos are removed with it, unless another album still holds the very same photo; then they go with the last such album, or 7 days after they were last used. The album's working files on our processing computers go within a day.

## Faces
Face grouping finds the faces in your photos and puts the same person's faces together, so your album can show who was there. For each face we keep a small picture, where it sits in the photo, and a face fingerprint: a list of numbers describing the face, used only to group faces within your albums. Face data is special: we use it only because you agreed to it, only for your albums, and never to recognise anyone across accounts or for anything else.

## Where your photos and faces are processed
- Sign-in: Clerk, with Google or an email link. We never see or keep your password.
- Preparing photos, finding and grouping faces: rented computers at Modal.
- Storing photos, copies and face pictures: Cloudflare R2.
- Our database: Neon, in the United States (US East).
- The website: Vercel. Photo links are sent straight from storage, never through Vercel's image service.
These companies are based in the United States, so your photos and data may be processed there. They handle it only to run Albumify for us.

## Friends, family and children in your photos
Your photos will show other people, children too. Face grouping runs on every face in the photos you upload; there is no age check. Only you see your albums and the people in them. Upload photos of others only when you may share them with a service like this, and ask before you give anyone a name. If someone asks you to, delete the album or change the name you gave them.

## Sharing
Albums are private: only you can open them, until you share one. A shared link shows the photos to anyone who has the link, signed in or not, and they can pass it on or save those photos. Share a link only with people you would show the photos to.
- A link shows the album's name and the photos you chose (Best 5 to 50, without any photo you hid from it), with why each was picked and when it was taken. Never the photos left out, your name or email, your other albums, or the details for developers.
- Faces and names are off in a shared link. If you turn them on, it shows only the people you gave a name to, in the shared photos.
- Each album has one link. It stops working at once when you turn it off, when the end you chose passes, or when you delete the album or your account; restoring the album does not bring it back.
- The link's secret part is never sent to our servers in an address, and our records name a link only by a short code made from it. Shared pages tell search engines not to list them.

## What we don't do
No advertising. No analytics or tracking scripts. We don't sell or rent your data, and we don't use your photos to train anything. The only cookies are the ones that keep you signed in, and one that remembers the developer view switch.

## Records we keep to run the service
Our service records each request by its type, time and result; they never hold your sign-in token, what you sent, or a photo's contents. When a photo can't be read, the processing record may name the file so we can fix the problem.

## Limits
Each person can make 3 albums and send 3,000 photos a month. An upload holds up to 1,000 photos, 25 MB each. An album that fails on our side doesn't count; a deleted one does. All accounts together stop for the month at a fixed computing budget; you'll see a message if that happens.

## Your choices and rights
- You agreed to face grouping on your first visit, and we recorded the date. You can withdraw it on the Account page.
- You can ask us for a copy of what we hold about you, to correct it, or to delete it, and you can object to how we use it. Write to [contact address].
- If you think we got something wrong, you can also complain to the data protection authority where you live.

## Changes
This is a beta; this page may change. If a change affects what we keep or where, we'll tell you when you next sign in, and ask again where the law needs your agreement.
<!-- site text ends -->

## Notes for the owner and a lawyer (not shown on the site)

Facts: every claim maps to a row in `facts.md` (F1-F39). Points a lawyer should check before the beta opens beyond
invited friends:

1. **Controller identity and country.** The law that applies (GDPR, UK GDPR, a US state law, Israel's Privacy
   Protection Law, ...) depends on where the owner and the users are. The draft is written GDPR-aware and
   jurisdiction-neutral.
2. **Face data is biometric data** (GDPR Art. 9; Illinois BIPA; Texas, Washington). Is the consent screen
   "explicit" enough? BIPA also wants a written retention schedule and a destruction deadline: the F7 gap (face
   fingerprints kept with no expiry) is fixed (SIGHTING-173): removed with the album, and at most 7 days after
   their last use. Check that this schedule, written down here, is enough for those states.
3. **People in photos who are not users** (friends, children). The draft puts the duty on the uploader and keeps
   face groups private to them. A lawyer should say whether that is enough, or whether the "household" exemption
   reasoning needs spelling out.
4. **International transfers.** All providers are US companies. Check that each has a data processing agreement
   with Standard Contractual Clauses / the EU-US Data Privacy Framework: Clerk, Modal, Cloudflare, Neon, Vercel.
5. **Retention periods** (7 days originals, 30 days deleted albums, albums until deleted): fine for a beta? Should
   inactive accounts expire?
6. **Age.** No age check exists. The terms say 18+; confirm the age (16 in parts of the EU for consent).
7. **Legal basis** for the rest (account, uploads, logs): contract; for face grouping: consent. Check that
   withdrawing consent (choice C2) is as easy as giving it and has the right effect on data already made.
8. **Response time** "within 30 days" matches GDPR's one month; check for the owner's country.
9. **Logs.** The processing log can name a photo file (F26). Is a file name personal data here (often holds a date
   or a person's name)? If yes, add a log retention period (Modal's log retention applies today).
10. **Sharing (spec-123, built 2027-01-02).** The sharing section now describes what the code does (facts F31,
    F36-F39). Check: is "anyone with the link" with no expiry by default acceptable for photos of children, or should
    links end after 30 days unless renewed (owner choice in spec-123)? Viewers can save the shared photos.
