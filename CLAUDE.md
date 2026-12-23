# Deeva Orders — project notes for Claude

Made-to-order jewellery order system for **Deeva Diamonds** (lab-grown diamond store, VIP Road, Raipur). Owner: Mayuresh
Sisodiya (always "Sisodiya"; brand always "Deeva", never "Diva"). He talks in Hindi/Hinglish and is not a developer: he says
*what* should change, Claude does code, test and deploy, then explains in plain Hindi what changed and what he must do himself.
**All UI text is formal English** (owner's decision, 27 Oct 2026) — the app, notifications, WhatsApp messages, receipts,
Android strings. British spelling (colour, jewellery, centre, cancelled), sentence case, polite and plain ("Please enter…",
"Awaiting approval"). Dates as "27 Oct". **No 🎤 dictation on any field** (owner's decision, 29 Oct 2026: `micBtn()` returns
'' and the dictation-language card is gone); the only recording is the voice note with photos / videos (`makePicker`).

**Completely separate from Team Kaam** (his task app): own GitHub repo, own Firebase project, own logins. Never share code
paths, Firebase projects or users between the two.

## Where things live

| What | Where |
|---|---|
| Repo | `github.com/deevadiamonds/deeva-orders`, branch `main`, public |
| Live app | https://deevadiamonds.github.io/deeva-orders/ — `.github/workflows/pages.yml` on push to `web/**` |
| APK | https://github.com/deevadiamonds/deeva-orders/releases/latest/download/DeevaOrders.apk — `apk.yml` on push to `android/**`; secrets `DO_KEYSTORE_B64` / `DO_KEYSTORE_PASS` (alias `deevaorders`, key made 27 Oct 2026, owner holds the only copy) |
| Firebase | project `deeva-orders` (number 395857273671, Blaze): Auth Email/Password, Firestore asia-south1, Storage `deeva-orders.firebasestorage.app` (US-CENTRAL1), Functions asia-south1, FCM. Web config + VAPID in `web/config.js`; Android `android/app/google-services.json` |
| Rules, indexes, storage rules, functions | auto-deployed by `firebase.yml` (secret `FIREBASE_SERVICE_ACCOUNT` = `github-deploy@deeva-orders.iam.gserviceaccount.com`, role Owner). Read failures via `gh api repos/deevadiamonds/deeva-orders/check-runs/<job_id>/annotations` |
| Go-live guide (Hindi) | Claude Doc https://claude.ai/artifact/DLnzTmKMQZhYG6jJjoo1Vu |
| Login check | `.github/workflows/login-check.yml` (push to `tools/login-check.txt` — first line = words to look for — or dispatch): annotations list factory logins + matching Login IDs → user, role, factory, active, account, last sign-in. Never prints passwords. Use when someone "cannot log in" |

## The problem it solves

Before: store manager (Nishant) filled a paper "Custom Jewellery Order Form", then re-typed it into a WhatsApp message to
Darshana (owner, places orders with the factory), who re-sent it to the factory. Details got lost or changed on the way
(paper said 16 inch, WhatsApp said 18"). Now the order is entered once on the phone in front of the client, with
mandatory fields, and the same record goes to Darshana/Admin for approval and then to the factory, who updates stages.

## People & roles (users/{uid}.role)

| Role | Who | Can |
|---|---|---|
| `admin` | Mayuresh (first setup, real Gmail) — main admin | everything, all stores, every activity: approve → factory, query, edit any time, CAD OK, stage, dispatch, cancel/reopen, payments, final bill, Dashboard, Team, Stores, Deeva receipt signature |
| `subadmin` | Darshana — approvals are mainly hers | same as admin (`isAdmin()` = admin or subadmin), but cannot change an `admin` account or login, cannot create admins, and has none of the main Admin's corrections below |

**Main Admin's corrections (owner's rule, 1 Dec 2026 — "whatever cannot be edited or deleted, give it only to the admin"):**
only `isOwner()` (Mayuresh), never the Sub Admin or store:
- **Order payments:** Edit (`sheetPayEdit` / `doPayEdit`: amount, date, mode, note → `edited`, `editedBy`, log "Payment
  changed") and Delete (`sheetPayDel` / `doPayDel`, reason required → `payments.{k}.deleted` + `delAt/delBy/delName/delReason`,
  log "Payment ₹x (mode, date) deleted: reason"). Deleted payments are left out of totals, receipt, dashboard and Sheet.
  Rules: private doc update = `isOwner()` or (Sub Admin / that store's manager with `paymentsOnlyAdded()` — no changed or
  removed payment keys). Shine Plan payments: same rule, see the Shine section.
- **Notes and photos:** "Delete" on a note in the timeline (`delLogEntry` → `log.{k}.deleted`, hidden in timeline and
  Activity) and "del" on any photo / video (`delMedia` → `media.{id}.deleted` + log).
- **Undo a status** (card "⚙️ Admin corrections" on dispatched / received / delivered orders, reason required,
  `sheetUndoStatus` / `doUndoStatus`, log type `reopened`): Delivered → back to received (or dispatched), Received → back
  to dispatched, Dispatch → back to the factory at stage `ready` with `dispatch: null` (old slip summary kept in the log;
  the factory dispatches again). `orderUpdated` sends nothing for dispatched → received/delivered after an undo.
- **Edit a delivered order** (`canEdit()`: owner any status except cancelled; Sub Admin until delivered).
| `store` | one manager per store (`users.storeId`), e.g. Nishant = VIP Road Raipur | only HIS store's orders: create, see client + price + payments, edit until approved, reply to queries, CAD OK / change, date/priority change any time, notes & media, payments + receipt photo, final bill, "Store पर मिल गया", Delivered, receipt PDF |
| `factory` | logins of one factory (`users.factoryId`; several factories = vendors, e.g. KK Diamonds, Vermil) | only approved orders given to ITS factory (`factoryVisible == true && factoryId == myFactory()`), only product details + factory media + voice notes. **Never** client name/phone, price, payments, internal notes, queries. Updates stage, adds photos (CAD), dispatches (time punch) |

**Who sees whom (owner's rule, 27 Oct 2026):** the factory never sees a store person or the office by name or phone —
only "Deeva Diamonds — <store>" and the store address (`whoLabel()`, `mediaWho()`, `deevaLabel()`); a store manager never
sees the factory person — only "Factory" — and never the factory bill. `users` reads: Admin / Sub Admin all; store manager
only `role in [admin, subadmin]` (WhatsApp buttons); factory only its own doc. Media items carry `role` of the uploader.
Today's rate (`config/rates`) may be set by Admin, Sub Admin or a store manager (📈 banner on the Orders page).

**Order weight for the factory (22 Nov 2026):** the gross weight typed in the estimate and its net gold (`specWeights()`) are
saved on the order as `spec.grossWt` / `spec.netWt` (3 decimals) at placement and on edits, so the factory sees
"Weight (as ordered)" in the product details (for the CAD) and in the slip's "As ordered" column — never any price.
A weight change after approval alerts the factory like any product change. `tools/migrate-weights.js` (firebase.yml)
filled older orders from their private estimate.

## 💎 Deeva Shine Plan — savings plan CRM (owner's request, 24 Nov 2026)

The owner's monthly jewellery savings plan (public page: claude.ai artifact 78zUDbfvJ3A6bJdbdZ5jLa, pinned) is run **inside
Deeva Orders** (his decision — not a separate app), behind its own tab. Store manager (his store only), Admin, Sub Admin;
the factory never sees it (no tab, rules deny, no listener).
- **Mode switch:** tab "💎 Shine Plan" (2nd tab, gold) → `#/crm`; the header turns into "Shine Plan · DEEVA · MEMBERS"
  (`body.crm`) and the tabs become 📦 Orders · Dues · Members · ＋ Enrol · Messages (Admin). Routes: `#/crm` (dues dashboard),
  `#/crm/members`, `#/crm/new`, `#/crm/m/<pid>`, `#/crm/settings`. Badge = due today + overdue.
- **Plan rules** (`shineCalc(p, today)`, same code in `functions/shine.js`, test checks both copies are identical between
  `SHINE-CALC-START/END`): installment ≥ ₹5,000 in multiples of ₹1,000 (rules check on create). **Date based (owner's
  rule, 24 Nov 2026):** installments are paid in advance on the first installment date and the same date every month —
  1–10 full, 11 = half on the same date of month 11 (10½). Maturity = first installment date + 12 months − 1 day
  (15 Sep → 14 Sep next year; 5 Sep → 4 Sep), redeem within 15 days after maturity (`redeemBy` = maturity + 15 days).
  An installment is on time when paid before the next installment date (`lateFrom`); each installment date that passes
  moves every later date and the maturity by one month (plan pauses — no arrears, only one installment is "due" at a time).
  Contribution: 6/7/8/9/10 installments → 30/40/55/70/90 % of one installment; full plan at maturity → 150 % (1½).
  Admin can set `matDay` (management decision). Payments are allocated in date order; partial payments are fine.
- **Enrolment** (`renderShineNew`, form state `SPF`, rendered once per visit): customer (mobile → "already a member, use
  details"), address, photo ID (optional), nominee, installment chips + other amount, live summary (10½ / 1½ / 12, dates),
  first installment now (amount, mode, paid by / from, reference, proof photo), 13 terms, acceptance + customer signature
  (or "over phone / WhatsApp"). `counterTx('shineCounters/YYMM')` → account `SP-YYMM-NNN`. Store manager: enrolment date =
  first installment date = today (fixed). **Admin / Sub Admin** (members who joined before the app): "Enrolment date"
  (`enrolDay`, ≤ today) + "First installment date" (`startDay`, follows the enrolment date until changed); when it is in
  the past, "Installments already paid" chips (0…installments due by today) → one payment per installment on its own due
  date, one mode / paid by / reference, `old: true` (left out of "Receipts not sent"). `spEnrolDay(p)` = `enrolDay` or the
  day it was entered.
- **Payments:** amount (quick chips: this installment / 2 / balance), date, mode (UPI, Cash, Card, Bank transfer, Cheque),
  paid by / from, reference, note, proof photo (Storage `shine/{pid}/…`, `makePicker(…, {base})`). Receipt no. `ACCT/NN`
  (= highest existing NN + 1, so a deleted payment never makes two receipts share a number).
  After saving: "Send receipt on WhatsApp". **Store manager (owner's rule, 24 Nov 2026): only enrols, records today's
  payments (date fixed), sends receipts / reminders / enrolment form / statement — no editing at all** (no member details
  edit, no dates, no redeem; rules: store may only add `payments`, `sent`, `remind`, `log` on an active plan). Admin / Sub
  Admin: edit installment / enrolment date / first installment date, set maturity, redeem. **Editing or deleting a payment
  = main Admin only** (owner's rule, 1 Dec 2026, "payment entered twice"): Edit (`spPayEditOpen`: amount, date, mode, paid
  by, reference, note — logged) and Delete (`void.{key}` with a reason — the row disappears from the ledger, totals,
  statement and dues; "N deleted payment(s) not shown — see the history"; Sheet status "Deleted — reason"). Rules
  (`shineNoPaymentChange()`): Sub Admin may only ADD payments and may not touch `void`.
- **PDFs** (`spEnrolHtml`, `spReceiptHtml` (amount in words, which installments, totals as at that payment), `spStatementHtml`;
  the owner's stamp + signature `stampBlock()`) → `sharePdf(..., toWhatsApp)`: APK puts the PDF straight into the
  member's chat (one tap — WhatsApp does not allow fully automatic sending without the paid WhatsApp Business API);
  browser downloads + opens the chat. Sending marks `sent.{key}` (enrolment also marks the first payment's receipt).
- **Dues dashboard:** to collect now, active members, received this month, savings held, full plans; 🔔 reminders to send
  today (due within `remindBefore` days (2) or overdue, again every `remindGap` days (3); one tap = wa.me with the template,
  writes `remind{at,day,due,kind,by,name}`), receipts not sent, overdue, due today, next 7 days, full plan / maturity
  (maturity message), month calendar (‹ month ›, grouped by date, paid ✓ / pending).
- **Member page:** header (installment, paid x of 10½, next due / overdue, maturity), 12-box strip (✦ = Deeva), plan facts,
  installment dates, ledger with running total + receipt buttons, documents, member details (edit), early redemption,
  history; sticky bar 💬 Reminder + ＋ Payment (🎁 Redeem when fully paid — Admin / Sub Admin). Redeem: contribution (Admin may change), bill
  no., jewellery → `status: redeemed`, `redeem{…}`; Admin can undo, close / reopen, edit installment / start, set maturity;
  main Admin only: permanent delete (account no. typed).
- **Messages** (Admin, `config/shine` = `{tpl{welcome, receipt, reminder, overdue, maturity}, remindBefore, remindGap}`;
  read by Admin / Sub Admin / store): words in {curly brackets} filled per member (`SP_WORDS`). Defaults `SP_TPL` (English).
- **Notifications** (`functions/index.js`): `shineCreated` (new member → admins + store), `shineUpdated` (payment, cancelled
  payment, redeemed), `shineDaily` (09:40 IST, Cloud Scheduler: per store "N due today (₹) · N overdue · N due in 2 days ·
  N ready to redeem" → store manager; all stores → admins; link `#/crm`), `shineDeleted` (removes proofs, gives the
  account number back). `notify(..., hash)` takes the link. `firebase.yml` enables `cloudscheduler.googleapis.com`.
- **Google Sheet** (owner's request, 24 Nov 2026 — same sheet as the orders): `sheet.shineSync()` rewrites three tabs from
  `shinePlans` on every create / update / delete, every morning (`shineDaily`) and on "Copy everything again" (`rebuild`):
  **Shine members** (one row per member: details, nominee, installment, paid, x of 10½, balance, next due, overdue,
  months moved, maturity, redeem by, last payment / reminder, redemption, enrolled by), **Shine payments** (receipt no.,
  date, amount, mode, paid by / from, reference, received by, OK / Cancelled + reason, receipt sent, `=IMAGE()` proof),
  **Shine dues** (every installment of every active member by date: Paid / Part paid / Overdue / Due today / Upcoming).
  Rows are written first, then the rest of the tab below is cleared (never empty). Card on Shine Plan › Messages (Admin).
  The weekly archive and daily backups also include it (whole database + all files).

## Factories (vendors, owner's request 29 Oct 2026)

`factories/{fid}` = `{name, contact, phone, city, active, at}` — Admin / Sub Admin create and edit them (Team › 🏭 Factories);
a factory login reads only its own factory doc; the store never reads factories. Each factory login has `users.factoryId`.
Admin / Sub Admin choose the factory when approving (`sheetApprove` chips, required) → `orders.factoryId`; "Change factory"
on the order header (status `factory` only) moves it: stage back to `new`, log type `factory_change` (Admin-only in the
timeline), the new factory is notified. A factory sees only its orders (rules + query `factoryVisible == true,
factoryId == me, status in …`, composite index), never another factory's log entries (`fid` on factory log entries),
never the client, price or store staff. Notifications to factories go only to that factory's logins (`tokensFor` checks
`users.factoryId`). Admin Orders list: 🏭 factory on each card + factory filter chips; Dashboard: Factory-wise table;
Google Sheet: "Factory" column at the end of All orders and Dispatched. `tools/migrate-factories.js` (run by firebase.yml)
links factory logins / approved orders without `factoryId` to the first factory (creates "Factory 1" if none).

## Stores

`stores/{sid}` = `{name, city, address, phone, active, at}`. First setup creates the store "Raipur" (VIP Road address). Names are short ("Raipur", "Bilaspur", "Raipur A"); the
receipt prints "Deeva Diamonds — <store>".
Orders and their private doc carry `storeId` (+ `storeName` on the order). Admin can filter Orders and the Dashboard by store.
Team page: add store, one active store manager per store (UI blocks a second one), move a manager to another store.

## Order flow (orders/{id}.status)

`review` (store submitted) → `query` (admin asked; store edits + replies → back to `review`) → `factory` (approved; admin sets
`factoryDue` + `cadRequired`) → `dispatched` (factory punch) → `received` (at store) → `delivered`. `cancelled` from any active state (admin; can reopen).

Factory `stage` while `status == factory`: `new` → `received` → `cad` → `cad_approval` → `casting` → `filing` → `setting` →
`polish` → `qc` → `ready` → `dispatched`. If `cadRequired`, factory cannot go past `cad_approval` until store/admin sets `cad.ok`
("CAD OK" moves to `casting`; "बदलाव चाहिए" moves back to `cad`). Admin edits after approval set `factoryAck: false` → factory
sees a red "Order में बदलाव" box with the diff until it taps "देख लिया".

Order number: `DD-YYMM-NNN` (monthly counter `counters/{YYMM}`, incremented in the same Firestore transaction that creates
the order and its private doc; rules check `seq` against the counter with `getAfter`).

## Pricing (calcValues)

Owner's rule: EVERYTHING is on net gold weight. 1 ct = 0.200 g (200 mg). net gold g = gross weight g − (every diamond
line's ct + every gemstone's ct) × 0.2; gold = net × gold rate; making = net × making ₹/g; each diamond line = ct × its ₹/ct.
Gemstone carat (`spec.gem{n}Ct`, numeric, required when a gemstone is chosen) also reduces net weight; `spec.gem{n}Size` is
free text (mm). `weightHtml()` shows gross − each stone (ct = g) = net gold in the form, final bill and order page; carat
fields show "= 0.080 g (80 mg)" live. Example: gross 5 g with 5 ct diamond → 1 g → net 4 g. value = gold + diamonds + gemstone ₹ + making + other; + GST %. "Client से तय amount" (price.est) is
what balance is counted against. `config/rates` = `{day, gold{9KT,14KT,18KT,22KT,Silver,Platinum: ₹/g}, making, gst, by, byName}`
set by admin / sub admin ("📈 आज का Rate"); picking purity or Gold-rate-booked fills gold rate + making unless typed by hand.
Final bill (delivery) recomputes with the factory's final gross weight (`dispatch.grossWt`); booked rate stays, else today's rate.

## Factory dispatch slip (पर्ची) and factory bill

Factory (or admin) dispatches with `sheetDispatch()`: actual gross g, net g (auto = gross − all actual stone ct × 0.2, can
be typed), per diamond line actual ct / pcs / certified yes-no + certificate no, per gemstone actual ct / pcs, hallmark
yes-no + HUID, courier, note, slip photo. Each diamond line can be split into several sizes / sieves with their own
rate ("＋ Add another size / rate": e.g. cluster −2, +6), each size with shape / colour / clarity / ct / pcs; the factory can also
add up to 4 diamonds not in the order (n 5–8, "Extra diamond 1…", `DIA_X`). Saved in `orders/{id}.dispatch.actual` = `{grossWt, netWt, hallmark, huid,
dias[{n,type,ct (sum),pcs (sum),cert,certNo,shape,parts[{size,shape,color,clarity,ct,pcs}],extra?}], gems[{n,type,ct,pcs}]}` — visible to store, admin, factory (`slipBlock()` shows order vs
actual, differences in orange). The factory's money side goes to `orders/{id}/factory/bill` = `{goldMode 'fine'|'money',
touch %, fine g (= net × touch %), goldRate, goldAmt (= net × rate), lines[{kind d|g, n, type, size, shape, color, clarity, ct, pcs, rate, amt}] (one line per size),
labourRate, labour (= net × rate), other, total}` — admin + sub admin + factory only, never the store or the client.
Default touch by purity: `TOUCH` (14KT 58.5 …), editable. Final bill (`sheetFinal`) starts from the slip: gross, net
(`calc.netWt` overrides the computed net), actual carats (`calc.dct{n}`, `calc.gct{n}` override the ordered ct), with the
client's own rates (diamond ₹/ct, making, booked gold rate). Extra diamonds come into the final bill as `calc.dct5..8` + `dtype5..8`
with a client rate `d5Rate..d8Rate` (0 = no charge); `calcValues()` adds them to the stones and the diamond total.

**Correcting the slip (owner's rule, 23 Dec 2026):** while `status == 'dispatched'` the factory (and Admin / Sub Admin)
get "✏️ Edit dispatch slip" (`canEditSlip()`, slip card + sticky bar → `openSlipEdit()` → `sheetDispatch(id, true)`, the
form prefilled from `dispatch.actual` + the bill by `dpPrefill()`; save = `saveSlipEdit()`). The dispatch time punch, status
and stage stay; `dispatch.edited/editedBy/editedByName` are set and the order history gets a `slip_edit` entry with what
changed (`slipDiff()` — weights, carats, sizes, certificates, hallmark, shipping, never money: the store reads that log).
A changed bill keeps its earlier totals in `bill.history[]` (shown as "Earlier total" to factory / Admin only). Once the
store marks the piece received the slip is locked ("can no longer be changed"); only the main Admin's "Undo received"
reopens it. Rules: factory update of a dispatched order may not change `stage` or `dispatch.at`; factory writes to
`factory/bill` only while the order is `factory` or `dispatched`. Functions: `orderUpdated` → "✏️ Dispatch slip corrected"
to Admin / Sub Admin + store (and the factory when the office corrected it) + refreshes the Sheet rows (`slip` event also
rewrites the order's row in "Dispatched"); `factoryBillUpdated` refreshes the Sheet when only the bill changed.

Factory bill PDF = **"Dispatch slip & bill"** (owner's word, 1 Dec 2026; heading "DISPATCH SLIP · FACTORY BILL", file
`Dispatch-Slip-Bill-<order no>.pdf`): `factoryBillHtml()` + `makeFactoryPdf()` — offered right after dispatch and on the slip
("📄 Dispatch slip & bill — PDF", factory + Admin / Sub Admin): order no., bill to Deeva Diamonds — store + address, item, actual weights, hallmark,
gold fine / money, every line, labour, other, total. Saved on the phone: APK `DeevaApp.savePdf` → Downloads › Deeva Orders.
`htmlToPdf()` is shared with the client receipt.

**PDFs on iPhone / in browsers (owner's report 1 Dec 2026: "PDFs do not download on iPhone"):** Safari opens the Share
sheet only while a tap is being handled (WebKit does not carry the tap over to the seconds html2canvas takes), and an app
added to the Home Screen cannot download at all — so the old "build, then share / download automatically" did nothing on
iPhone. Now every browser PDF goes through `pdfReady(blob, name, {text, phone, toWhatsApp})`: on iPhone / iPad (`IOS`,
incl. iPadOS) or wherever `navigator.canShare({files})` works, a **"📄 PDF ready" sheet** opens; its button
(`data-act="pdf-share"` → `pdfShareTap()`) calls `navigator.share({files})` straight inside the tap (Save to Files ·
WhatsApp · Print), plus "⬇️ Download" (real `<a download>` link) and "👁️ Open the PDF" (blob in a new tab). Computers /
browsers without file sharing: normal automatic download (+ the WhatsApp chat sheet for receipts). APK unchanged (native
bridge). `savePdfFile()` (factory bill, Shine PDF buttons) and `sharePdf()` (receipts) both end in `pdfReady()`.
**`tools/pdf_check.py`** (`python3 tools/pdf_check.py [--old <ref>]` → PASS) builds the demo, uses the REAL html2canvas /
jsPDF (npm copies of the cdnjs files when cdnjs is blocked), and on an emulated iPhone 13 (mocked `navigator.share`
recording how long after the tap it was called) and a desktop (download) makes every PDF — factory dispatch slip & bill,
client receipt (save + WhatsApp), Shine enrolment form / payment receipt / statement / receipt to WhatsApp, Admin's
factory bill — and opens each with pypdf (1 page, A5 width, image inside). `--old HEAD~1` shows the old flow failing
(share asked 200–500 ms after the tap). Run it after any PDF change.
Receipt to the client: only the Android app can put the PDF straight into the client's chat (`sharePdfWhatsApp`, jid
extra); a browser downloads it and opens the chat (WhatsApp does not let websites attach files).

## Backups and the Google Sheet copy (owner's request, 27 Oct 2026)

- Database: Firestore daily backups (kept 30 days) + 7-day point-in-time recovery; photos/videos: Storage soft delete 30 days.
  Set (idempotently) by `firebase.yml` → annotation "Backups".
- Live data is never deleted by anything (only the Admin's permanent delete). The 30 days above are how long each *backup copy* is kept.
- Permanent archive: `.github/workflows/archive.yml` — weekly (Mon 03:00 IST, also on dispatch) `gcloud firestore export` into
  `gs://deeva-orders-archive-asia-395857273671/database/<date>` + `gcloud storage rsync` of all photos / videos / voice notes into
  `…/files` (adds only). Bucket in the ASIA multi-region (export needs `asia` or `asia-south1`), Nearline, retention policy 10 years (unlocked), soft delete 90 days.
  Restore = `gcloud firestore import <folder>` (into the live or a new database).
  Each run writes `config/archive` = `{at, ok, stamp, copies, files, size, bucket}` (`tools/archive-status.js`) → Team page card
  "🗄️ Permanent archive" with a Google Cloud console link (Admin / Sub Admin read only).
- Past Orders (`#/past`, tab for everyone): delivered + cancelled (factory: also received) loaded on demand, grouped by month;
  nothing is ever removed automatically. Only the main Admin (`isOwner()`, role `admin`, not the Sub Admin) can delete an order
  permanently: "🗑️ Delete this order permanently" on the order page, order no. typed to confirm → batch delete of the order +
  private/info + factory/bill (rules: delete only `isOwner()`). The function `orderDeleted` then removes its Storage files,
  its Google Sheet rows, and lowers `counters/{ym}` to the highest remaining seq (deleted test orders give their numbers back).
- Google Sheet: `functions/sheet.js` (called from `orderCreated` / `orderUpdated`, plus `sheetSetup` on `config/sheet`).
  Admin pastes the sheet link under Team › 📊 Google Sheet backup (`config/sheet` = `{id, url, syncReq, status{ok,msg,at,working,count}}`,
  Admin / Sub Admin read only). The owner shares the sheet (Editor) with the functions' account
  `395857273671-compute@developer.gserviceaccount.com`. Tabs (+ the three Shine Plan tabs, see above): **All orders** (one row per order: status, details, estimate,
  `=IMAGE()` photo, then dispatch summary + factory bill), **Orders placed** (row appended at placement), **Dispatched** (row
  appended at dispatch). Any status change refreshes the order's row in All orders (matched on order no. in column B).
  Saving the link / "Copy all orders again" (`syncReq`) rewrites all three tabs. Errors go to `config/sheet.status` and show
  on the Team page; `tools/sheet-status.js` prints the status in the deploy run. Offline test: fake Sheets server (scratch).

## Sign-in

One link for everyone (store, office, factory): the Login ID decides what the person sees. Login IDs are lowercased and
trimmed. **Passwords (owner's report 3 Dec 2026 — a new factory login "krishna123" never worked):** the Admin's "Create
login" / "Set a new password" fields were plain text inputs, so the phone capitalised the first letter (and a keyboard
may add a space). Now `u-pw` / `np-pw` have `autocapitalize="none" autocorrect="off"` and are trimmed, the login form has
a Show / Hide button (`pw-eye`), and `signInTolerant()` retries a wrong password once more trimmed and with the first
letter's case flipped (for logins made before the fix).

## Data model (Firestore)

| Path | Fields | Who |
|---|---|---|
| `config/admin` | `uid`, `at` | public get; created once at first setup |
| `users/{uid}` | `name`, `role`, `loginId`, `phone` (WhatsApp, 10 digits), `active`, `micLang`, `at`, `by`, `prevUid`/`replacedBy` | own get; active users read; admin writes; self may change `micLang` |
| `logins/{loginId}` | `email` (synthetic `<id>-<rand>@<projectId>.firebaseapp.com`), `uid` | public get (login lookup); admin list/write |
| `counters/{YYMM}` | `n` | staff |
| `stores/{sid}` | see Stores | active users read; admin writes |
| `config/brand` | old drawn signature — **no longer used** (the stamp image replaced it, 24 Nov 2026) | active users read; admin writes |
| `pushTokens/{token}` | `uid, role, storeId, platform ('web'/'android'), at` | own create/delete; only the notification server reads |
| `orders/{id}` | `no, ym, seq, orderDay, createdAt, createdBy, createdByName, storeId, storeName, status, factoryVisible, stage, stageAt{stage: ms}, priority, deliveryDay, factoryDue, cadRequired, cad{ok,by,at,note}, factoryNote, factoryAck, factoryAckAt, approvedAt, approvedBy, query{open,text,by,at,reply,replyAt}, dispatch{at,by,byName,mode,ref,note}, received{at,by}, delivered{at,by}, cancel{at,by,reason}, spec{jtype, jtypeOther, qty, metalColor, purity, size, engraving, design, dia{1..4}{Type (remark: Solitaire / Side / Cluster …), Ct (dia1Ct may be 'NA'), Pcs, Shape, Color, Clarity, Cut, Cert}, gem{1,2}{Type, Color, Shape, Ct (carat, number), Size (mm text), Pcs}, stoneNote}, media{id: {kind image/video/audio, url, path, desc, voiceUrl?/voicePath? (voice note recorded for THIS photo/video), by, byName, at, size, stage?, deleted?}}, dispatch also has goldWt, diaCt, edited{spec_size: ms…}, log{key: {at, by, name, role, type, text}}, updatedAt, updatedBy` | staff; factory only when `factoryVisible` |
| `shinePlans/{pid}` | `acct (SP-YYMM-NNN), ym, seq, storeId, storeName, name, phone, cust{alt, email, dob, anniv, address, city, idType, idNo, nominee, nomRel, nomPhone, note}, inst (int), enrolDay, startDay, status active/redeemed/closed, payments{key: {amount, mode, day, from, ref, note, at, by, name, rno, proofUrl?, proofPath?, old? (paid before the app)}}, void{key: {at, by, name, reason}}, sent{enrol / key: ms}, remind{at, day, due, kind, by, name}, ack{accepted, remote, at, terms, signData}, redeem{day, at, by, name, paid, installments, bonus, value, billNo, item, note}, close{…}, matDay, createdAt, createdBy, createdByName, updatedAt, updatedBy, log{…}` | Admin / Sub Admin all; store manager his store (may only add payments and mark sent / reminded); delete main Admin only |
| `shineCounters/{YYMM}` | `n` | staff |
| `config/shine` | message templates + reminder days | Admin / Sub Admin / store read; Admin / Sub Admin write |
| `orders/{id}/private/info` | `storeId`, `client{name, phone, city}`, `price{est (= amount agreed with client), goldRateBooked yes/no, goldRate, calc{grossWt, goldRate, making (₹/g), d1Rate..d4Rate (₹/ct per diamond line), gemAmt, other, gst + computed gross, dias[{n,type,ct,g,rate,amt}], gems[{n,type,ct,g}], diaCt, gemCt, stoneCt, stoneG, net, gold, diaTotal, mk, gem, oth, value, gstAmt, final}, final (final bill), finalCalc}`, `payments{key: {amount, mode, day, note, receiptUrl?, by, name, at, edited?, editedBy?, deleted?, delAt?, delBy?, delName?, delReason?}}` (edit / delete main Admin only), `internalNote`, `media{…}` (store-only media; receipts have `receipt: true`), `ack{accepted, remote, at, signData (PNG data URL), terms}`, `log{…}` (price/payment/client changes) | admin + that store's manager only |

Maps (not arrays) for media/payments/log so concurrent writers never overwrite each other; the adapter flattens nested
objects into dot paths on `update`. Media are soft-deleted (`deleted: true`).

**Downloading attachments (owner, 23 Dec 2026: "the factory cannot download photos / videos / CAD"):** every photo,
video and voice note in an order gallery (and the enlarged photo) has "⬇️ Download" for everyone who can see it
(`mediaDlBtn()` → `mediaDownload()`; names like `DD-2612-004-Photo-2.jpg`, `…-CAD-1.jpg` for CAD-stage photos).
Android app (from the release after 23 Dec 2026): bridge `DeevaApp.downloadUrl(url, name, mime)` → the phone's
DownloadManager → Downloads › Deeva Orders (also used by the WebView download listener); an older app opens the file in
the phone's browser. Browsers: `fetch()` → `fileReady()` — iPhone / Android browser get the "Photo / Video ready" sheet
whose button opens the Share sheet inside the tap (Save Image / Save Video / Save to Files), computers download. The
fetch needs CORS on the Storage bucket: `storage-cors.json` (origin https://deevadiamonds.github.io, GET/HEAD), applied
by firebase.yml ("Downloads" annotation). Without it the app falls back to opening the file in a new tab.
Attachments are photos, videos and voice notes only (storage rules: image / video / audio) — CAD *files* (.stl, .3dm,
PDF) cannot be attached yet; CAD is shared as photos.

Storage: `shine/{pid}/…` (Shine Plan payment proofs; staff only, image / PDF < 30 MB), `orders/{orderId}/{mediaId}.{ext}` (any active user reads; image/video/audio < 300 MB) and
`private/{orderId}/signature-*.png` (staff only). Images are compressed in the browser (max 1800 px, JPEG 0.84).

## Files

- `web/index.html` — the whole app (HTML + CSS + 2 scripts). Script 1: `window.DO_CONFIG` (Firebase web config, public) +
  adapter → `window.DO_BACKEND` (`auth`, `db`, `storage`). **The app only talks to `DO_BACKEND`.** Firebase compat SDK
  10.12.2 between `<!--FIREBASE-SDK-->` markers (the test harness swaps them for the fake). Script 2: the app — state `S`,
  hash routes (`#/`, `#/new`, `#/o/<id>`, `#/edit/<id>`, `#/team`, `#/account`), `render()` → `doRender()`, `patch()` keeps
  typed text/focus, one delegated click handler on `data-act`, bottom sheets (`openSheet`). The order form is rendered once
  per visit (`renderForm`), values live in `F`, a draft is kept in localStorage `do.draft`.
  `makePicker()` = photo/video/voice-note uploader (MediaRecorder for voice notes). `micStart()` (dictation) is no longer
  reachable — `micBtn()` returns '' by the owner's decision; keep it that way unless he asks for dictation back.
- `web/config.js` — `self.DO_CONFIG` (Firebase web config + `vapidKey`), shared by the page and `sw.js`.
- **Stamp + signature** (owner's image, 24 Nov 2026): `web/icons/stamp.png` — round "GLITTERING DIAMONDS · GST NO.
  22AASHM684TH1ZR" stamp with his signature, one transparent PNG (single ink colour #160071, 32 alpha levels, 600 px,
  ~19 KB; made from the photo he sent). `STAMP` / `stampBlock(label)` print it, labelled "For Deeva Diamonds (Glittering
  Diamonds)", on the client's order receipt and the Shine Plan enrolment form, payment receipt and statement — never on the
  factory's bill (that is the factory's document to Deeva). It replaced the drawn seal (`sealData`) and the drawn
  authorised signature (Team › signature, `config/brand`), both removed; the Team page shows the stamp (card `#stamp-card`).
  To change it, replace the PNG (keep it transparent) — `sw.js` caches it (VERSION bump), `make_demo.py` inlines it.
- `web/sw.js` (app-shell cache, never touches Firebase traffic; imports `config.js` + firebase-messaging for closed-app
  notifications), `web/manifest.webmanifest`, `web/icons/*` (from the official Deeva logo: gold mark on Deeva green).
- Receipt PDF: `receiptHtml()` builds the client receipt, ONE page A5 wide and as long as needed (logo, order no, client,
  delivery date, item + diamond / gemstone lines (actual carats + "Certified" after dispatch), net / gross weight,
  hallmark + HUID, the ESTIMATE exactly as worked out — gold net g × rate, each diamond ct × ₹/ct, making, GST — owner's
  rule: the client must see the diamond and gold rates; the FINAL BILL breakdown at actual weight once made; agreed amount,
  booked gold rate, payments, balance, 7 terms, client signature, Deeva stamp + signature; never the factory bill) → html2canvas 1.4.1 + jsPDF 2.5.1 (cdnjs,
  on demand) → `sharePdf(blob, name, text, phone, toWhatsApp)`: APK `DeevaApp.sharePdfWhatsApp` opens the client's chat in
  WhatsApp Business / WhatsApp with the PDF attached (jid extra), `DeevaApp.sharePdf` = share sheet; browser: Web Share with
  file, else download + "open client's chat" link.
- Activity (`#/activity`, admin + sub admin): every log entry of every order (main + private logs) newest first,
  filters store / who (Store, Admin/Sub Admin, Factory, Payments) / search; uses the dashboard load + live open orders.
  Store managers are shown as "Name · Store" (`personName()`), also inside log entries.
- Dashboard (`#/dash`, admin + sub admin): loads all orders + `collectionGroup('private')`; KPI tiles, 3 SVG line charts
  (orders / avg making days approve→dispatch / business ₹ per month, hover crosshair + table view), pipeline bars,
  store-wise table, top items. Filters: store, 6/12 months/all. Chart colours `--chart` (#1d7f4b light, #bf8a2a dark).
- `functions/index.js` — notification server (Node 22, 2nd gen, asia-south1): `orderCreated` → admins; `orderUpdated` →
  query → store, reply → admins, approved → factory + store, CAD approval → admins + store, CAD OK/change → factory,
  `factoryAck` false (edit / date / priority) → factory, factory notes → admins + store, staff notes → factory,
  dispatched → admins + store, delivered → admins. Never sends client name / phone / price.
- `android/` — thin WebView shell (AGP 8.5.2, Gradle 8.9 in CI, firebase-messaging; the google-services plugin is applied
  only when `android/app/google-services.json` exists). `MainActivity.java` loads `APP_URL`, bridge
  `window.DeevaApp`: `isApp, isForeground, notifyUser, copy, listen(lang), sharePdf(b64, name, text), requestPushToken() → window.__doPushToken, retry`; file chooser with camera; grants mic to
  the page for voice notes; Android back closes open sheets via `window.__doBack()`. Web changes reach APK users without a new APK.
- `storage.rules` read `users/{uid}` from Firestore, so the Storage service agent needs `roles/firebaserules.firestoreServiceAgent`
  (granted by `firebase.yml`; without it every upload says "permission denied"). `tools/storage-selftest.js` (run by
  `firebase.yml`) signs in as the Admin with a custom token and uploads a 1-px PNG — annotation "Upload self-test".
- `firestore.rules`, `storage.rules`, `firestore.indexes.json` (factoryVisible + status index; the app falls back to a
  one-field query while the index is missing), `firebase.json`, `.firebaserc`.
- `.github/workflows/pages.yml` (site), `apk.yml` (APK release, needs secrets `DO_KEYSTORE_B64` / `DO_KEYSTORE_PASS`),
  `firebase.yml` (rules + storage rules + indexes + notification functions, needs secret `FIREBASE_SERVICE_ACCOUNT` with
  Owner role and the Blaze plan; without it the owner pastes rules in the console and there are no closed-app notifications).
- `tools/make_demo.py` — builds the fake-data demo page published as a claude.ai artifact.
- `tools/fake-backend.js` + `tools/test_flow.py` — in-memory fake + Playwright end-to-end test of the whole flow
  (setup → logins → order with photo + voice note + calculator + signature → query → reply/edit → approve → factory view
  without client/price → CAD → admin edit alert → dispatch → payment → delivered → Shine Plan: enrol, payment, receipt /
  enrolment PDFs, reminders, dues calendar, store isolation, no factory access, admin cancel / redeem / templates / delete).
  Run `python3 tools/test_flow.py [shots_dir]` → `PASS`.
- `functions/shine.js` — Shine Plan schedule on the server (copy of `shineCalc`) + daily digest.

## How to make a change

1. Attach the repo (`add_repo deevadiamonds/deeva-orders`, push), clone, read this file.
2. Edit `web/index.html` (+ rules if data/permissions change; `android/` only for shell changes). Keep UI and rules in sync,
   UI copy in formal English, phone width 400 px without sideways scroll, light + dark tokens.
3. Run `python3 tools/test_flow.py` — extend it for new behaviour. Must print `PASS`.
4. Commit, push to `main`, watch the Actions run. Tell the owner in Hindi what changed (the app updates itself on reopen).
