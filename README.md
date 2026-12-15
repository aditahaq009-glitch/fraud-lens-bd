# Fraud Lens BD

AI-powered scam investigation, response and community threat intelligence platform for Bangladesh.

Fraud Lens BD helps people in Bangladesh check suspicious messages, report scams with evidence, and see scam patterns reported by the community.

> **Course project:** CSE 327 Software Engineering, Group 6, Section 08.
> **Note:** This is an academic prototype. Reports and AI results are not proof of fraud.

---

## Features

**Scam check and AI help**
- Paste a suspicious message and get a risk score (0 to 100), risk level, scam type, warning signs and next steps.
- Upload a screenshot. The text is read in the browser (English and Bangla) using Tesseract.js.
- Upload a voice note (up to 5 MB) and get the same analysis.
- Uses the Gemini API. If Gemini fails, a rule-based check works as a backup.
- Logged-in users can see their past checks in My History.

**Community reporting and review**
- Submit a scam report with evidence (PNG, JPEG or PDF, up to 5 MiB each).
- Evidence is private by default.
- Community members vote credible or suspicious, with their own evidence.
- Reporter trust score.
- Moderator dashboard with Verify or Dismiss, a required reason, and an audit trail.
- Disputes and appeals with counter-evidence.
- AI-assisted moderation (advice only, a human makes the final decision).

**Search and alerts**
- Universal search for phone or wallet numbers, websites and seller or page names.
- Public scam registry with filters.
- Product vs Reality reports.
- Scam campaign graph (Cytoscape.js).
- Early-warning alerts.
- Trends dashboard (Recharts).
- Profile and notifications.

**Accounts**
- Sign up and log in with email and password.
- Google sign-in.

**Planned (not built yet)**
- Complaint draft and family warning message generator.
- Bangla audio guidance.

---

## Tech stack

| Part | Tools |
| :-- | :-- |
| Frontend | Next.js, React, Tailwind CSS, Recharts, Cytoscape.js, Tesseract.js |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | PostgreSQL |
| AI | Gemini API |
| Login | JWT, Google sign-in |
| Testing | pytest |
| Version control | Git and GitHub |

---

## Project structure

```
fraud-lens-bd/
├── backend/     FastAPI app, database models, tests
├── frontend/    Next.js app (pages are in src/app)
├── docs/        SRS, use case diagram and descriptions
└── README.md
```

---

## Before you start

You need:
- Python 3.10 or newer 
- Node.js 20.9 or newer
- PostgreSQL (running on your computer)
- Git
- A Gemini API key

---

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/aditahaq009-glitch/fraud-lens-bd.git
cd fraud-lens-bd
```

### 2. Create the database

Create an empty PostgreSQL database named `fraud_lens_bd`.

### 3. Backend

```bash
cd backend
python -m venv venv
```

Activate the virtual environment.

Windows (PowerShell):

```bash
venv\Scripts\Activate.ps1
```

Mac or Linux:

```bash
source venv/bin/activate
```

Install the packages:

```bash
pip install -r requirements.txt
```

If a package fails to install, check your Python version first (`python --version`).

Create your `.env` file. Copy `.env.example` to `.env`:

```bash
copy .env.example .env
```

(On Mac or Linux use `cp .env.example .env`.)

Open `backend/.env` and fill in your own values.

| Variable | What it is |
| :-- | :-- |
| `DB_USER` | PostgreSQL user (default `postgres`) |
| `DB_PASSWORD` | Your PostgreSQL password |
| `DB_HOST` | Database host (default `localhost`) |
| `DB_PORT` | Database port (default `5432`) |
| `DB_NAME` | Database name (`fraud_lens_bd`) |
| `JWT_SECRET_KEY` | A long random secret used to sign login tokens |
| `GEMINI_API_KEY` | Your Gemini API key |
| `ALLOWED_ORIGINS` | Frontend address allowed by CORS |
| `UPLOAD_DIR` | Folder where evidence files are saved |

Check `backend/.env.example` for the full and latest list. It also has the Google sign-in setting.

**Never commit your `.env` file or any real keys.**

Run the database migrations once (and again after pulling new changes that add them):

```bash
python migrate_auth_voting.py
python migrate_evidence_voting.py
```

Start the backend:

```bash
python -m uvicorn main:app --reload
```

The API runs at http://127.0.0.1:8000. API docs are at http://127.0.0.1:8000/docs.

### 4. Frontend

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

The website runs at http://localhost:3000.

---

## Demo data (optional)

To add labeled demo reports for the search, campaign and alert pages:

```bash
cd backend
python seed_demo_reports.py
```

To remove them:

```bash
python seed_demo_reports.py --remove
```

---

## Run the tests

From the `backend` folder:

```bash
python -m pytest -v
```

To check the frontend builds:

```bash
cd frontend
npm run build
```

---

## Main pages

| Page | Address |
| :-- | :-- |
| Home and search | `/` |
| Scam check | `/analysis` |
| My history | `/analysis/history` |
| Report a scam | `/report` |
| Registry | `/registry` |
| Campaigns | `/campaigns` |
| Alerts | `/alerts` |
| Dashboard | `/dashboard` |
| Product vs Reality | `/product-report` |
| Login and signup | `/login`, `/signup` |

---

## Documentation

- Software Requirements Specification (SRS): see the `docs/` folder.
- Use case diagram and descriptions: see the `docs/` folder.

---

## How we work on GitHub

- One issue for each task.
- One branch for each feature, named `feature/<short-name>`.
- We do not commit directly to `main`.
- Every change goes into `main` through a Pull Request.
- Commit messages say clearly what changed.

---

## Known limits

- Rule-based and AI results can be wrong. A low score does not mean a message is safe.
- Reports are not verified automatically and are not proof of fraud.
- Logout clears the browser session, but a login token stays valid until it expires (60 minutes).
- The app currently runs locally. The final hosting is not decided.

---

## Team

Group 6, CSE 327, Section 08

| Name | Main work |
| :-- | :-- |
| Tasmia Anam Aurthy | Scam analysis and AI assistance |
| Adita Haq | Community reporting, verification and moderation |
| Ayesha Hossain | Search, campaigns, alerts and dashboard |

---

## Disclaimer

Fraud Lens BD is an information and community-review tool. It does not give legal findings, replace the police or banks, or recover lost money. If you lost money, contact your bKash, Nagad or bank helpline right away.
