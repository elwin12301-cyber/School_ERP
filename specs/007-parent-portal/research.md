# Research: Parent Portal and Online Payment

**Date**: 2027-01-01 | **Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

Technology choices from features 001 to 006 stand and are not repeated. Facts about providers come from search summaries
of their documentation on 2027-01-01. They are tested against the provider's test mode in the build.

## R1. Guardian accounts (FR-004, FR-005)

- **Decision**: Guardians use the accounts, passwords, sessions and sign-in page of feature 001. An account has a kind,
  `staff` or `guardian`, that never changes. The database refuses a role for a guardian account.
- **Rationale**: One tested way to sign in. A guardian holds no permission, so every staff operation already refuses them.
- **Consequence**: Staff lists, counts and searches of accounts must leave guardians out. Operations for guardians declare
  a new access rule, `guardian`, that refuses staff.
- **Alternatives considered**: Separate tables and a separate sign-in (everything security-related twice).

## R2. The letter (FR-002, FR-003)

- **Decision**: The letter shows the school, the web address, a username and a code of 12 characters without look-alikes
  such as 0 and O. Opening it also needs the last four digits of the recorded phone number. Only a hash of the code is kept.
  Five wrong tries end it, and the limits on guessing from feature 001 apply too.
- **Rationale**: Children often carry letters home. The code alone is then not enough. 12 characters out of 31 are far more
  than anyone can guess.
- **Forgotten password without email**: A new letter replaces the password, ends all sessions and removes two-step
  verification. Staff check first who is asking.
- **No phone number recorded**: No letter until the school adds one.
- **Alternatives considered**: A QR code (useful, needs another package, later); SMS and email (not chosen by the owner).

## R3. What access means (FR-001, FR-006, FR-008)

- **Decision**: Every request checks the database for all of these: the access is not withdrawn, the guardian is still
  linked to the child, and the child has not left more than 90 days ago. Nothing is remembered between requests.
- **Consequence**: Removing a guardian in feature 003 ends access at once, without any extra step.
- **How other modules answer**: They have rules for staff only. Each gets a small set of functions for families in its
  `public.py`. These accept only a `Child`, which the portal makes after the check above. They return only what FR-008
  allows, and never reuse the answers made for staff.
- **Alternatives considered**: Giving guardians hidden permissions for one student (one mistake would open staff screens).

## R4. Showing results later (FR-010)

- **Decision**: A release time is kept beside each publication. Without one, families see results at once. It can be
  changed until it has passed. Publications themselves still cannot change.
- **Results published before the portal exists**: visible as soon as access is given.
- **Corrected cards**: follow the release time of their publication. Families see the newest card only.

## R5. Files for families (FR-008)

- **Decision**: The server makes PDF files of report cards and receipts with **WeasyPrint**, an open-source program with a
  BSD licence, and Noto fonts for Indian scripts. An issued card never changes, so its file is made once and kept.
- **Rationale**: Saving a page as PDF by printing is difficult on a phone. Feature 006 left this decision to this feature.
- **Tried on 2027-01-01**: WeasyPrint 70.0 on Python 3.14.2 wrote a page with Hindi, Tamil, Urdu, Kannada, Bengali and Telugu
  correctly. The fonts add about 45 MB to the server image. The print page of feature 006 stays as it is.
- **Alternatives considered**: A hidden browser on the server (about ten times larger); programs that place text themselves
  (they join Indian letters wrongly).

## R6. Which provider first (FR-017, FR-028)

| Question | Razorpay | Cashfree |
|---|---|---|
| Messages can be proved genuine | Yes, signed, with its own number for each event ([source](https://razorpay.com/docs/webhooks/validate-test)) | Messages exist. Signing was not confirmed here |
| Ask for the state of a payment | Yes, by order ([source](https://razorpay.com/docs/payments/payment-gateway/payment-status-recovery)) | Yes |
| Settlement with each payment and charge | Yes ([source](https://razorpay.com/docs/api/settlements/fetch-recon)) | Settlement list confirmed, details not |
| Refund, also in part | Yes, safe to repeat ([source](https://razorpay.com/docs/webhooks/best-practices/?preferred-country=IN)) | Yes, within six months ([source](https://www.cashfree.com/docs/payments/manage/refunds/overview)) |
| Each school its own account, connected by the platform | Yes ([source](https://razorpay.com/docs/partners/technology-partners/onboard-businesses/?preferred-country=IN)) | Not checked |
| Price for schools | Not compared. Needs quotes | Not compared. Needs quotes |

- **Decision**: Razorpay first, behind an adapter. PayU and PhonePe were not examined.
- **Adapter**: Seven actions: check the account, start an order, read an order, prove a message, refund, read a refund, read
  settlements. Nothing outside the adapter knows the provider.
- **Connecting**: The organization administrator copies the keys from the provider's page. Connecting by one button needs a
  partner contract and can follow.

## R7. Only the provider's own answer counts (FR-018 to FR-020)

- **Decision**: A message from the provider, the guardian's return and a timer all do the same thing: they cause the system
  to **ask the provider** for the state of the order, server to server. Only that answer is entered.
- **Rationale**: False, repeated, late and wrongly ordered messages are then harmless. The state is always the present one.
- **What counts as paid**: `captured`, in rupees, for this order, on this school's account. `authorized` is not yet paid.
- **Timer**: After 2, 5, 15 and 60 minutes, then every 6 hours. An attempt expires after 3 days. Settlements (R10) find what
  comes even later.
- **Once only**: The provider's payment number is unique in the database. A second entry is impossible, also when two
  workers handle it at the same moment.
- **Amount differs**: Nothing is entered by itself. It is listed for a person.

## R8. Entering the money (FR-016, FR-021)

- **Decision**: The fees module enters it, as with every payment. New method `online`, without a collector, on the day of
  confirmation, with the time of payment kept. It pays the chosen dues as far as they are still open. The rest becomes an
  advance. The receipt uses the school's one number series.
- **Who recorded it**: Entries caused by the provider have no person. The history says "Payment provider". Until now every
  entry needed a person, so a database rule changes: no person is allowed only for these entries.
- **Staff** can neither choose `online` when collecting, nor cancel an online receipt. They refund it instead, because the
  money really arrived.
- **Part payments**: Oldest dues first, not below the lowest amount set by the school.

## R9. Money going back (FR-025, FR-026)

- **Decision**: A refund is asked for and approved as in feature 005, and names the online payment. When approved, it is
  entered in the account and sent in the same step, so the same money cannot be used twice. If the provider finally refuses,
  a linked entry cancels the refund, and the money is an advance again.
- **Which money**: A family may have paid at the office too. The dues are then moved to the office payment, so that
  the online one is free to return.
- **Most that can be returned**: the smaller of the advance and what is left of that payment.
- **Chargeback**: Dues paid with that money are opened again, and a linked entry takes the amount out. This also works for
  part of a payment or after a partial refund. If the school wins the dispute, it is cancelled by another entry.
  The entry is made when the provider has taken the money, which can be later than the bank's first question. The
  difference is listed for the accountant from the first question on.

## R10. Settlements (FR-024)

- **Decision**: Every night the system reads the settlements of the last 7 days for each connected account and compares line
  by line. Differences become a list for a person: paid at the provider but not in the accounts, in the accounts but not
  settled after 7 days, other amount, unknown line.
- **Ours or not**: Orders carry the attempt's number. A payment with it is asked for and entered by itself (scenario 5.4).
  One without it came from another use of the same account, and is only listed.

## R11. The payment page (FR-022)

- **Finding** (changed while building): Razorpay documents two ways. Its program `checkout.js` runs inside our page, or a
  plain form sends the browser to Razorpay's own page
  ([source](https://razorpay.com/docs/payments/payment-gateway/web-integration/hosted/integration-steps)).
- **Decision**: The plain form. No program of the provider ever runs beside a signed-in guardian session. The pages
  `/family/pay/…` may send a form to `https://api.razorpay.com`, and nothing else is opened. All other pages keep the
  strict rule without an exception.
- **Money is taken at once**: The order says so itself
  ([source](https://razorpay.com/docs/payments/payments/capture-settings/api)), so it does not depend on a setting that the
  school might have on the provider's page.
- **Not sent**: The guardian's phone number and email address, although Razorpay's table calls them mandatory to fill in
  before. The guardian enters what is needed there. **To be proved with a test account (T045)**, together with the addresses
  to which Razorpay leads the browser on the way.

## R12. Messages that arrive without a person

- **Decision**: A new access rule, `provider`, for two operations. They need no sign-in, accept no browser session, work
  while an organization is suspended, and do nothing until the signature is proved. The address contains the account, and
  that account's secret must fit. The message is stored and answered at once, and worked on afterwards.
- **The guardian's return**: Nothing in it is trusted. It starts a check and leads back to the payment's page.

## R13. Keeping the secrets (FR-027)

- **Decision**: Encrypted with the existing keys of feature 001. Only the last four characters of the key number are shown.
  A replaced message secret works for 24 more hours, because repeated messages still use it.

## R14. Test and real money (FR-029)

- **Decision**: Razorpay's keys say whether they are for tests. A real installation refuses test keys, and a development
  installation refuses real ones.
- **For development and demonstrations**: an invented provider with its own page to choose "paid", "failed" or "no answer".
  It lets every test run without an account or the internet. A real installation refuses to start with it.

## R15. Leave requests (FR-013)

- **Decision**: They belong to attendance. Accepting one records leave with the rules and permission that exist already
  (`attendance.mark`). Requests can begin up to 7 days back.

## R16. Privacy notice (FR-034)

- **Decision**: Each school writes its own notice. Access cannot be given before one exists. A changed notice is shown again
  at the next visit. Showing it is not consent, and the system does not call it that.

## R17. Speed (SC-007)

- **Estimate**: 1,000 guardians in 10 minutes with about 8 requests each are about 14 requests a second. Feature 001 was
  measured well above this. PDF files are the slow part, so at most two are made at once and the others wait.
