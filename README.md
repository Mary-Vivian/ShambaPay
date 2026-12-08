# ShambaPay

ShambaPay records every farmer delivery at a buying centre, works out what each farmer is owed, pays them by M-Pesa and keeps the traceability records exporters and regulators ask for. It is built for a produce aggregator (avocado and mango in the demo data) with several collection points.

It has three parts that share one API:

| Part | Folder | Stack | Who uses it |
|---|---|---|---|
| API | `backend/` | Django 5.2, Django REST Framework, SimpleJWT, PostgreSQL, Celery + Redis | Everything below |
| Web app | `web/` | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, Recharts | Owner, accountant, clerk; farmer portal |
| Android app | `android/` | Kotlin, Jetpack Compose, Room, WorkManager, Retrofit | Clerks in the field, offline |

> **Guardrail.** This is a portfolio build. It ships with fake data, a mock M-Pesa and a console SMS sender, and is wired for the Safaricom and Africa's Talking **sandboxes**. Do not move real money until a real client has a registered business, an approved M-Pesa B2C shortcode and a data protection plan registered with the ODPC.

---

## Quick start

### With Docker

Needs Docker Desktop (Windows or macOS) or Docker Engine with Compose v2.24 or newer. No `.env` file is needed: the defaults run the mock M-Pesa and console SMS.

macOS or Linux:

```bash
docker compose up --build -d
docker compose exec api python manage.py seed_demo
```

Windows PowerShell (from the folder you cloned into, e.g. `C:\Users\<you>\ShambaPay`):

```powershell
docker compose up --build -d
docker compose exec api python manage.py seed_demo
docker compose logs -f api worker   # optional: watch the API and the M-Pesa/SMS worker
```

A one-off `migrate` container creates the tables before the API and worker start. `seed_demo` waits for the database and migrations, retries if Postgres is busy, and does nothing if the demo data already exists, so it is safe to run straight away or more than once.

Open http://localhost:3000. The API is at http://localhost:8000/api/v1/ and the Django admin at http://localhost:8000/admin/. Stop everything with `docker compose down` (add `-v` to also delete the database).

To use Safaricom or Africa's Talking sandbox keys, copy the example file and fill it in. Values in `.env` override the defaults.

```bash
cp .env.example .env                  # macOS / Linux
```
```powershell
Copy-Item .env.example .env           # Windows PowerShell
```

### Without Docker

Needs Python 3.12+, Node 22, PostgreSQL 16. Redis is optional: with `CELERY_TASK_ALWAYS_EAGER=1` jobs run inline.

```bash
# API
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
createdb shambapay   # or set DATABASE_URL
export DEBUG=1 CELERY_TASK_ALWAYS_EAGER=1
python manage.py migrate
python manage.py seed_demo
python manage.py runserver

# Web (second terminal)
cd web
cp .env.example .env.local
npm install
npm run dev
```

On Windows PowerShell the API steps are:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1      # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r requirements-dev.txt
$env:DEBUG = "1"; $env:CELERY_TASK_ALWAYS_EAGER = "1"
$env:DATABASE_URL = "postgres://postgres:<your-password>@localhost:5432/shambapay"
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

and for the web app: `cd web; Copy-Item .env.example .env.local; npm install; npm run dev`.

### Demo accounts

All use the password `ShambaPay#2026`.

| Email | Role | Notes |
|---|---|---|
| owner@demo.shambapay.test | Owner | Sets prices, approves pay runs, manages staff |
| accountant@demo.shambapay.test | Accountant | Approves deliveries, adds deductions, creates and executes pay runs |
| clerk.kangema@demo.shambapay.test | Clerk | Kangema Buying Centre only |
| clerk.kandara@demo.shambapay.test | Clerk | Kandara Buying Centre only |
| owner@pwani.shambapay.test | Owner of a second business | Use it to check that two businesses never see each other's data |

Farmer `FM-000016` has the phone `254711000000`. The mock M-Pesa fails any number ending in `000`, so the first pay run shows one failure you can fix (edit the phone) and retry.

The farmer portal is at http://localhost:3000/portal/mavuno-fresh. A farmer enters their phone number; with `SMS_PROVIDER=console` the one-time code appears in the API log.

### Android

Open `android/` in Android Studio (Ladybug or newer), let Gradle sync, and run on an emulator. A local build's default server address, `http://10.0.2.2:8000/api/v1/`, reaches the API running on your laptop. CI builds start with the live API address instead (see `SHAMBAPAY_API_URL` below). The sign-in screen accepts an address typed without `https://` or `/api/v1/` and adds them. Sign in as a clerk once with signal; after that, deliveries can be recorded in airplane mode and upload when the phone is back online. CI builds a debug APK on every push (Actions tab, artifact `shambapay-clerk-debug-apk`).

**Screens and test builds.** `ScreenshotTest` renders every screen with sample data to `android/app/build/screenshots` (`./gradlew testDebugUnitTest -Pscreenshots`); CI publishes them as `clerk-app-screens.zip` beside the test APK on the `clerk-app-latest` pre-release. Debug builds are signed with `android/app/shared-debug.keystore` (password `android`), so each new test APK installs over the last one and keeps the deliveries on the phone. It is not used for release builds.

**Release builds.** CI also builds a shrunk release APK and a Play Store bundle (`shambapay-clerk-release`). They are signed when the repository has these GitHub secrets: `ANDROID_KEYSTORE_BASE64` (the `.jks` file, base64-encoded), `ANDROID_KEYSTORE_PASSWORD`, `ANDROID_KEY_ALIAS` and `ANDROID_KEY_PASSWORD`. Two optional secrets: `SHAMBAPAY_API_URL` sets the server address the app starts with (without it, CI uses the free Render API, `https://shambapay-api.onrender.com/api/v1/`), and `SHAMBAPAY_SENTRY_DSN` turns on crash reports to Sentry (no farmer names or phone numbers are sent). The version code is the CI run number. To build locally, set the same names as environment variables or in `~/.gradle/gradle.properties` (`SHAMBAPAY_KEYSTORE_FILE` points at the `.jks`), then `./gradlew bundleRelease`.

Create the upload key once with `keytool -genkeypair -v -keystore shambapay-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias upload`, keep it and its passwords outside the repository, and back it up.

**Play Store internal testing.** Needs a Google Play developer account. Create the app in Play Console, turn on Play App Signing, upload the `.aab` from the CI artifact to Testing, Internal testing, and add the clerks' Google accounts as testers. Play requires a privacy policy URL and a Data safety form; the app collects farmer names, phone numbers, national IDs and delivery weights for the business's own payments.

### Tests

```bash
cd backend && pytest
```

Browser tests run against a running stack with demo data (Docker Compose, or the two dev servers): `cd web && npx playwright install chromium && npm run e2e`. They sign in as the accountant, draft a pay run, approve it as the owner, check the float, send it and see the mock M-Pesa results, and check the portal's Kiswahili switch. CI runs them on every push (job `e2e`). They create a pay run, so run them on a fresh database.

**Error reporting.** Set `SENTRY_DSN` on the API and worker to send errors to Sentry (`SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE` optional). Request bodies, cookies, query strings, auth headers and user details are stripped before anything is sent. The Android app takes its own DSN at build time (see Android). Render's health check already watches `/health/`; add an uptime monitor on that URL for alerts.

45 tests cover the spec's rules, including the worked example (120.5 kg gross, 2.5 kg crates, KES 70/kg, KES 1,000 advance, KES 7,260 paid), offline sync of 20 deliveries with no duplicates, two-person pay run approval, failed payment retry, callback forgery, the PostgreSQL append-only trigger and isolation between two businesses.

---

## How it works

### Roles

| Role | Can | Cannot |
|---|---|---|
| Owner | Everything: staff, collection points, prices, approve pay runs, all reports | Edit approved or paid records (adjustments only); approve a pay run they created |
| Clerk | Register farmers and record deliveries at their own collection point, void their own unapproved deliveries | Change prices, see other centres, approve, pay |
| Accountant | Approve deliveries, add adjustments, deductions and advances, create and execute pay runs, export reports | Record deliveries, set prices, approve pay runs |
| Farmer | See their own statement in the portal after an SMS code | See anyone else's data |

Roles are enforced on the server in permission classes (`apps/accounts/permissions.py`). The web app only hides buttons; a forbidden call gets a 403.

### New businesses

A new business signs up at `/signup` (link on the sign-in page) with its name, first collection point and the owner's details. That creates the business, the collection point and an owner account, and signs the owner in. The owner then adds prices, farmers, clerks and accountants as usual.

All businesses on one deployment pay out from the same M-Pesa shortcode, so a business that signed itself up cannot send real payouts until the operator ticks **Payouts enabled** for it in the Django admin (`/admin/accounts/organization/`). Until then it can prepare and approve pay runs; sending them returns an error that explains the wait. With `MPESA_PROVIDER=mock` nothing is locked, because no money moves. Businesses that existed before sign-up was added keep payouts on. Set `ALLOW_SIGNUP=0` to close sign-up; the endpoint is also limited to 10 sign-ups an hour per address.

### Money rules

- **The ledger is the balance.** A farmer's balance is `SUM(ledger_entries.amount)`. Nothing stores a balance that can be edited.
- **Append-only.** Ledger entries, audit logs, price rows and delivery adjustments refuse updates and deletes in the model layer, and a PostgreSQL trigger (`ledger/migrations/0002_append_only_triggers.py`) refuses them even from raw SQL.
- **Corrections are new entries.** A wrong weight on an approved delivery gets a signed adjustment (for example −3 kg), priced at the delivery's original price, with a reason. The original row never changes.
- **Decimals only.** Money is `Decimal(12,2)`, weights `Decimal(8,2)`, rounding is half-up. The API returns decimals as strings.
- **Separation of duties.** The person who approves a delivery cannot be the clerk who recorded it. The person who approves a pay run cannot be the person who created it (checked in code and by a database constraint).
- **Idempotent money movement.** Each payment has a unique `idempotency_key`; the worker only sends a payment whose row it has locked in `queued` state, so a duplicated job, a double click or a retried request never pays twice.

### The cycle

1. **Register a farmer.** Phone numbers are accepted as `07…`, `01…`, `+254…` and stored as `2547XXXXXXXX` or `2541XXXXXXXX`. National ID and phone are unique within the business. Codes run `FM-000001`, `FM-000002`, …
2. **Set prices.** One row per crop, variety and grade from an effective date. A delivery uses the latest row in force on its delivery date, so a new price never changes a past delivery.
3. **Record a delivery.** The clerk sends weights; the server picks the price, computes net kg and amount, assigns `D-YYYYMMDD-NNNN`, saves, and queues an SMS receipt after the transaction commits.
4. **Approve.** Approval locks the delivery and writes the `delivery_credit` ledger entry. Until then the farmer is owed nothing, and a mistake is fixed by voiding and re-entering.
5. **Deductions and advances** are negative ledger entries with a reason and category.
6. **Pay run.** For each active farmer: credits dated up to the period end, minus every deduction, advance and payment whatever its date, minus money already promised in open payments. The result is rounded down to whole shillings (M-Pesa B2C takes integers) and capped at the per-transaction limit; anything under the minimum payout carries forward. Draft → a second person approves → execute queues one M-Pesa B2C request per farmer → callbacks mark each `success` or `failed` → the run ends `completed` or `partially_failed` → failed ones can be retried after fixing the phone.
7. **Statements.** Each successful payment sends an SMS summary. Accountants download a statement per farmer as PDF or CSV for any date range.
8. **Lots and traceability.** Approved deliveries of one crop are grouped into a lot (`LOT-2026-0001`). The traceability report lists each farmer, village, date, weight, collection point and maturity result, as JSON or PDF.
9. **Sales and margin.** A closed lot is sold to a buyer at a price per kg; the lot shows revenue, farmer cost (including adjustments) and margin.

### API

All paths are under `/api/v1/`. Lists are paginated (50 per page). Validation errors return 400 with field errors; role violations return 403.

| Endpoint | Roles | Purpose |
|---|---|---|
| `POST auth/login/`, `auth/refresh/`, `GET auth/me/` | Anyone | JWT sign in, refresh, profile |
| `GET, PATCH organization/` | All / owner | Business settings (minimum payout, SMS signature) |
| `GET, POST, PATCH users/`, `collection-points/` | Owner | Staff and collection points |
| `GET, POST farmers/`, `GET, PATCH farmers/{id}/` | Clerk, owner (write) | Register and search (`?q=` code, phone, name, ID) |
| `GET farmers/lookup/?updated_since=` | Staff | Compact list for search boxes and the Android cache |
| `GET farmers/{id}/ledger/`, `statement/?from=&to=&format=json\|csv\|pdf` | Accountant, owner | Balance, entries, statement |
| `GET, POST prices/`, `GET prices/current/` | Owner (write), all (read) | Price list |
| `GET, POST deliveries/` | Clerk, owner (write), all (read) | Record and list |
| `POST deliveries/sync/` | Clerk, owner | Offline batch upload, deduplicated by `client_uuid` |
| `POST deliveries/{id}/approve/`, `deliveries/approve-bulk/` | Accountant, owner | Lock for payment |
| `POST deliveries/{id}/adjust/` | Accountant, owner | Signed correction with reason |
| `POST deliveries/{id}/void/` | Clerk (own), accountant, owner | Cancel an unapproved delivery |
| `GET, POST ledger/entries/` | Accountant, owner | Deductions and advances |
| `GET, POST payruns/`, `GET payruns/{id}/` | Accountant, owner | Draft and view pay runs |
| `POST payruns/{id}/approve/` | Owner (not the creator) | Approve |
| `POST payruns/{id}/execute/`, `retry-failed/`, `cancel/` | Owner, accountant | Send, retry, cancel |
| `POST mpesa/b2c/result/{token}/`, `timeout/{token}/` | Safaricom only | Payment results (no JWT; secret path token and stored ConversationID check) |
| `GET, POST lots/`, `POST lots/{id}/add-deliveries/`, `close/`, `GET lots/{id}/traceability.pdf` | Accountant, owner | Lots and traceability |
| `GET, POST, PATCH lots/{id}/sale/`, `GET, POST buyers/` | Accountant, owner | Sales, buyer payment, margin |
| `GET reports/daily-collection/?date=&format=csv`, `reports/payments.csv`, `reports/dashboard/` | Staff | Reports and dashboard data |
| `GET sms/`, `audit-logs/` | Accountant, owner | SMS log and audit log |
| `POST portal/request-code/`, `portal/verify/`, `GET portal/statement/` | Farmers | One-time-code portal |
| `POST sms/delivery-report/{token}/` | Africa's Talking only | SMS delivery reports |

Example request and response for recording a delivery are in the build spec; `apps/deliveries/tests/test_deliveries.py::test_worked_example_from_spec` asserts them.

---

## Decisions that fill gaps in the spec

The spec left these open. Each choice below is implemented and can be changed.

**Accounts and auth**
- Staff sign in with **email and password**; JWT access tokens last 30 minutes, refresh tokens 7 days with rotation. Login is rate limited (20/minute).
- **The web app never exposes a JWT to page scripts.** Sign-in goes through `/api/auth/login` on the Next.js server, which keeps the access and refresh tokens in httpOnly, SameSite=Lax cookies scoped to `/api` (Secure over HTTPS). Every staff API call goes to `/api/proxy/...`, which adds the token, refreshes it once on a 401, and refuses state-changing requests whose `Origin` is another site. In Docker the proxy reaches Django at `API_INTERNAL_URL` (`http://api:8000/api/v1`); elsewhere it uses `NEXT_PUBLIC_API_URL`. The farmer portal still calls the API directly with its own 12-hour, read-only token.
- Users are deactivated, never deleted. An owner cannot deactivate themselves.
- The Android app is for clerks (owners may also use it). Accountants are told to use the web app.
- The phone keeps only the clerk's own collection point's active farmers. `farmers/lookup/` returns changes since the last sync in pages of 2,000, plus a `removed` list (suspended, or moved to another point) that the phone deletes. Signing in as a different user clears the cache.
- **Rejected deliveries.** When the server rejects an uploaded delivery, the phone shows the reason in plain words. The clerk opens it, corrects the entry (same delivery, same time) and it uploads again, or deletes it; only rejected deliveries can be changed or deleted on the phone, because the server never stored them.
- **Receipt at the scale.** After saving a delivery the phone shows a receipt the clerk can send by SMS from the phone (the phone's own SMS app, so it works without data) or share to another app, including Bluetooth thermal-printer apps that accept shared text. Before upload it carries a provisional reference and the phone's price, marked as an estimate; once uploaded it shows the server's receipt number and amount. Tapping any delivery on the home screen opens its receipt. The server's own SMS receipt is still sent after upload.
- **Farmers can be registered offline** on the phone. Each registration carries a `client_uuid`, uploads through `farmers/sync/` before any deliveries, and a retried upload never creates a second farmer. If a farmer with the same national ID **and** phone already exists (for example registered at another point), the phone uses that farmer instead; if only one of the two matches, the registration is rejected and the clerk fixes it on the phone. Deliveries for a new farmer wait on the phone until the farmer has a code. Room migration 1 to 2 adds this; a unit test checks it against the schema Room generates.

**Data model additions** (beyond the spec's twelve tables)
- `organizations`: every table has an `organization` foreign key now, and every query is filtered by the caller's organization. This delivers the phase 3 "two businesses on one system" requirement; there is a test for it.
- `sequences`: row-locked counters for farmer codes, receipt numbers and lot codes, so two clerks never get the same number.
- `delivery_adjustments`: the signed corrections, linked one-to-one with their ledger entry.
- `sales`: phase 3 buyer sales and margin per lot.
- `payment_attempts`: raw request/response/callback bodies for every M-Pesa interaction, for reconciliation.
- `farmer_otps`: hashed one-time codes for the farmer portal.
- Farmers have two consents: `consent_data` (required to register, under the Data Protection Act 2019) and `consent_sms` (optional; without it the SMS is logged as `skipped`, not sent).
- Delivery status adds who approved or voided and when; `void` is only possible before approval.
- `ledger_entries.entry_date` is the business date (delivery date for credits) and drives statements and pay run periods; `created_at` is when the row was written.

**Delivery rules**
- Avocado deliveries must include dry matter % and a pass or fail maturity result. Other crops leave them empty. The clerk records the test result; the system does not derive pass/fail from a threshold, because the standard differs by variety and buyer.
- A delivery older than 14 days, or more than 10 minutes in the future, is rejected (protects against a phone with a wrong clock).
- Tare defaults to 1.25 kg per crate in both apps; the clerk can type the actual tare.
- Receipt numbers are per business per day: `D-20261203-0042`.

**Pay runs**
- Minimum payout defaults to KES 100 per business (owner can change it); M-Pesa's own minimum (KES 10) and per-transaction maximum (KES 250,000, configurable) also apply.
- Payouts are whole shillings; cents carry forward.
- A draft can be cancelled, which releases the reserved balances.
- A Daraja **queue timeout** means Safaricom did not process the request, so the payment is marked failed and can be retried. A network error while sending leaves the payment as `sent` and waits for the callback, because Safaricom may have received it.
- **Float check.** B2C pays out of the shortcode's Utility Account. Before a pay run is sent (or failed payments retried), the API requires an Account Balance answer from Safaricom less than 30 minutes old (`MPESA_BALANCE_MAX_AGE_MINUTES`; 0 turns it off) showing enough to cover the run plus payments already in progress since that reading. The pay run page has a **Check float** button; the answer arrives by callback at `mpesa/balance/result/<token>/`. The mock reports `MPESA_MOCK_BALANCE`.
- **Lost callbacks.** If no result arrives, the payment would stay `sent` forever. A Celery beat job (every 5 minutes, run by the worker with `--beat`) sends a Daraja Transaction Status Query for every payment still `sent` 15 minutes after submission, and again every 15 minutes. `Completed` settles it as paid; `Cancelled`, `Declined`, `Expired` or `Failed` marks it failed so it can be retried; "not found" never fails a payment on its own, because the money may still have moved. After 4 checks with no final answer, or if M-Pesa reports a different amount, the payment is flagged **needs review**: the owner looks it up on the M-Pesa statement and resolves it by hand (paid, with the receipt number, or failed), which is audited. Staff can also press "Check now" on a pay run. Timings are `MPESA_STATUS_CHECK_*` settings. The mock pays phones ending `999` without sending a callback, to demonstrate this.
- Callbacks are matched on `OriginatorConversationID` (ours, unique per attempt) and must agree with the stored `ConversationID`; duplicates are ignored. The endpoint always answers 200 so Safaricom stops retrying.
- Advances recorded in the ledger are cash or goods already given to the farmer. Paying an advance out by M-Pesa is not built.

**SMS**
- Each farmer has an SMS language, English or Kiswahili (`language`), chosen at registration on the web or the phone. All farmer messages come from `apps/notifications/messages.py`, and a test checks that both languages use the same placeholders. The farmer portal has an English/Kiswahili switch that starts in the farmer's SMS language. The Kiswahili wording should be checked by a native speaker before going live.
- Messages: delivery receipt, void notice, correction notice, payment statement and portal code. All are written to `sms_logs` inside the same transaction as the change and sent after commit.
- Africa's Talking delivery reports update the log through a token-protected callback.

**Farmer portal**
- A farmer opens `/portal/<business-slug>`, enters their phone, receives a 6-digit code (5 minutes, single use, 5 guesses, rate limited per phone and IP; stored hashed), and gets a 12-hour signed token that only reads their own statement. The request endpoint answers the same way whether or not the phone is registered.

**Reports**
- PDFs are generated with ReportLab (pure Python, no system packages), so the Docker image stays small.
- CSV and PDF exports are recorded in the audit log.

**Hosting**
- **Free hosting (what `render.yaml` sets up):** the API on a free Render web service, the database on a free Neon Postgres (Render's free Postgres is deleted after 30 days; Neon's free tier does not expire), no Redis and no worker (`CELERY_TASK_ALWAYS_EAGER=1` runs jobs inside the request), and the web app on Vercel's free Hobby plan. No card is needed for any of them. Limits: the API sleeps after 15 minutes idle and takes about a minute to wake, the 5-minute M-Pesa status check does not run (use "Check now"), and Neon gives 0.5 GB. This is fine for a portfolio demo with the mock M-Pesa, not for real payments. Steps:
  1. Create a free project at neon.tech and copy its connection string.
  2. In Render: New, Blueprint, pick this repo. Paste the Neon string as `DATABASE_URL`, and leave `CORS_ALLOWED_ORIGINS` and `MPESA_CALLBACK_BASE_URL` for after the first deploy. `SEED_DEMO=1` loads the demo accounts.
  3. In Vercel: import the repo, root directory `web`, environment variable `NEXT_PUBLIC_API_URL=https://<render service>.onrender.com/api/v1`.
  4. Back in Render, set `CORS_ALLOWED_ORIGINS` to the Vercel address (the farmer portal calls the API from the browser) and `MPESA_CALLBACK_BASE_URL` to the Render address.
  5. The test APK from CI starts with `https://shambapay-api.onrender.com/api/v1/`. For a different service, type its address, such as `<render service>.onrender.com`, as the server address on the sign-in screen. The first sign-in after the free service has slept can take about a minute.
- **Paid hosting, for a real client:** add a Celery worker running `celery -A config worker --beat` (one instance), Redis (Render Key Value or Upstash), set `CELERY_TASK_ALWAYS_EAGER=0`, `USE_REDIS_CACHE=1` and `REDIS_URL`, and use a database with backups. Railway or Fly.io work the same way with the two Dockerfiles. Check each host's current pricing before choosing.
- Daraja needs a public HTTPS callback URL even in development: run `ngrok http 8000` or `cloudflared tunnel --url http://localhost:8000` and put that address in `MPESA_CALLBACK_BASE_URL`.

**Left out**, as the spec says: USSD, AI features, multi-currency, tax rules, and anything that needs real money.

---

## Going from sandbox to real money

1. Create an app at https://developer.safaricom.co.ke, enable the B2C API, and copy the sandbox consumer key and secret. Generate the `SecurityCredential` by encrypting the initiator password with Safaricom's sandbox certificate.
2. Set `MPESA_PROVIDER=daraja`, the keys, `MPESA_SHORTCODE`, `MPESA_INITIATOR_NAME`, `MPESA_SECURITY_CREDENTIAL`, `MPESA_CALLBACK_BASE_URL` and a long random `MPESA_CALLBACK_TOKEN`.
3. For Africa's Talking, create a sandbox app, set `SMS_PROVIDER=africastalking`, `AT_USERNAME=sandbox`, `AT_API_KEY`, and register `https://<api>/api/v1/sms/delivery-report/<SMS_CALLBACK_TOKEN>/` as the delivery report URL.
4. Production needs the client's own approved B2C shortcode, `MPESA_ENVIRONMENT=production`, a funded B2C account, a registered sender ID, and the business's data protection registration.

## Repository layout

```
backend/
  config/            settings, URLs, Celery app
  apps/accounts/     organizations, users, collection points, roles, audit log, sequences, seed_demo
  apps/farmers/      registration, search, statement endpoints
  apps/pricing/      price list
  apps/deliveries/   recording, offline sync, approval, adjustments, void
  apps/ledger/       append-only ledger, deductions and advances, statements
  apps/payments/     pay runs, M-Pesa B2C client and mock, callbacks
  apps/lots/         lots, buyers, sales, traceability
  apps/notifications SMS log and providers
  apps/reports/      daily collection, payments CSV, dashboard, PDF builders
  apps/portal/       farmer one-time-code portal
web/src/app/         Next.js pages ((staff) console, login, portal)
android/app/         Kotlin clerk app
```
