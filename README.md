# MedTrace

**Beyond the Label.**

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

## Data integrity

- Official CDSCO source metadata is separate from synthetic records.
- Synthetic corporate links and regulatory events are explicitly labelled.
- Corporate associations are investigative leads, not proof of wrongdoing.
- A QR or database match does not establish authenticity.
- Absence of an alert does not establish medicine safety.

## AWS deployment
The FastAPI application exposes `handler = Mangum(app)` for Lambda. Infrastructure is described in `infrastructure/template.yaml`, and deployed application records switch to DynamoDB when `MEDTRACE_ENV=aws`.

The public deployment remains subject to AWS authentication and account permissions.
