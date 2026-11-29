# MedTrace

**Trace the evidence. Understand the record.**

MedTrace is an Indian pharmaceutical transparency and corporate intelligence platform.

## Run locally

```powershell
cd MedTrace
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd MedTrace/frontend
npm install
npm run dev
```

Open the Vite URL and API documentation at `http://127.0.0.1:8000/docs`.

Or start both local processes from Windows:

```powershell
.\start-medtrace.ps1
```

The launcher opens the website automatically.

## Local demonstration accounts

The public demonstration accounts are available from the login screen:

- `citizen` - citizen portal
- `doctor` - doctor portal
- `pharmacist` - pharmacist portal
- `investigator` - investigator and researcher portal
- `admin` - administrator portal

All demonstration accounts use the public local value
`MedTraceDemo123!`. This is not a production credential. The database stores
password hashes and expiring SQLite sessions; users cannot register themselves
as administrator or professional roles.

## Evidence and investigations

The evidence router accepts PDF (embedded text), TXT, CSV, and JSON files up to
10 MiB. It records a SHA-256 digest, extracts text, links the document to a
known batch, and stores the original file locally or in the configured private
S3 bucket. Scanned-PDF OCR is not provided. The investigation API exposes linked
source records, a batch/evidence graph, coverage gaps, keyword-based candidate
conflicts, corporate-name candidates, and a generated PDF brief.

The evidence and investigation endpoints require a Cognito access token and a
recognized Cognito group (`citizen`, `doctor`, `pharmacist`, `investigator`, or
`administrator`). Only investigators and administrators can view investigation
workspaces; citizen-role uploads are restricted to citizen reports. Configure
`COGNITO_ISSUER_URL` and `COGNITO_APP_CLIENT_ID` in the backend, and the
`VITE_COGNITO_*` settings listed in `frontend/.env.example` in the frontend.
The infrastructure template defines the Cognito pool, groups, client, and a
private S3 upload policy. User-to-group assignments and production callback
URLs must be configured for the deployment.

The existing compatibility APIs (including the legacy inventory-screening
endpoint) remain unchanged and are not yet protected by Cognito. The separate
portal screens enforce role checks in the frontend, but that is not a substitute
for API authorization; migrate those endpoints with the teammate-owned routers
before using them for confidential data.

Administrators can run an on-demand HTTPS availability check for the allowlisted
CDSCO public source through `/api/regulatory/refresh`. It stores status metadata
only; it does not crawl or ingest alert notices, and no scheduled polling is
configured.

## Data integrity

- Official CDSCO source metadata is separate from synthetic records.
- Synthetic corporate links and regulatory events are explicitly labelled.
- Corporate associations are investigative leads, not proof of wrongdoing.
- A QR or database match does not establish authenticity.
- Absence of an alert does not establish medicine safety.
- Coverage gaps mean a source category is not linked, not that a batch is unsafe.
- Keyword conflicts and corporate name matches are leads for human review, not findings.

Existing petition API routes remain available for compatibility. The citizen
portal's primary contribution flow is now batch reporting; investigation
briefs are generated from linked evidence instead of petitions.

WhatsApp Cloud API is not connected. No credentials or permissions are
configured; see the documented provider boundary in
[`docs/integrations.md`](docs/integrations.md).

## AWS deployment
The FastAPI application exposes `handler = Mangum(app)` for Lambda. The SAM
template extends the existing API Gateway, Lambda, DynamoDB, and private
dataset-bucket stack with Cognito role groups and a private S3 + CloudFront
frontend. Build the frontend with its deployment `VITE_*` settings, upload
`frontend/dist` to the `FrontendBucket` output, and invalidate the distribution
after publishing. The API function writes evidence documents to the existing
dataset bucket and DynamoDB table when `MEDTRACE_ENV=aws`.

For local AWS authentication without IAM Identity Center, AWS CLI v2.32.0+
supports browser-based `aws login` using an existing AWS Console identity:

```powershell
aws login --profile default --region ap-south-1
aws sts get-caller-identity --profile default --region ap-south-1
aws configure set region ap-south-1 --profile default
```

The identity must be able to sign in to the AWS Console and have the AWS
managed `SignInLocalDevelopmentAccess` policy attached (root sign-in does not
need this extra policy; prefer an appropriately scoped IAM user). This is
separate from IAM Identity Center SSO configuration. Student verification
does not itself establish an AWS CLI identity or grant deployment permissions.

Do not run `sam deploy` until existing resources, account credits/costs, target
stack, and IAM permissions have been inspected and the account holder has
approved provisioning. The live deployment remains subject to authentication,
callback configuration, and that approval.
