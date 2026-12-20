# Paytm Gig Credit

Credit for delivery partners, home-service workers, freelancers and creators, without a salary slip or a fixed EMI. The worker's payment history becomes a work portfolio. Each loan is run by a small AI made for that one person: once a week it chooses a safe UPI AutoPay amount, and the bank pays the lender directly.

Built for the Paytm Build for India AI Hackathon, Theme 7. This is an independent prototype, not a Paytm product. The dummy people, bank and lender are simulated. The AI is trained on generated histories that are matched to published Indian figures, because no public dataset of real daily gig income exists.

## Set it up once

You need Python 3.11 and Node 20. Run these from this folder in PowerShell:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
npm install --prefix frontend
npm run build --prefix frontend
.venv\Scripts\python backend\manage.py migrate
.venv\Scripts\python backend\manage.py setup_demo
```

## Start it

```powershell
.venv\Scripts\python backend\manage.py runserver
```

The Model Studio is a second server. Start it in a second terminal. The portal works without it.

```powershell
.venv\Scripts\python backend\studio
```

| Open | Who | Address |
|---|---|---|
| Worker portal | Rahul (Uber and Rapido), Sahana (influencer), or a new sign-up | http://localhost:8000 |
| Admin portal | Dummy admin | http://127.0.0.1:8000/admin |
| Model Studio | Dummy admin, in the side menu | http://localhost:8000/admin/studio |
| Model Studio API | Anyone can read the documentation. Calls need the admin's sign-in | http://localhost:8001/docs |
| Database tables | Dummy admin | http://127.0.0.1:8000/database/ |

The two addresses are the same server. Using one for the worker and one for the admin lets you stay signed in to both in one browser.

The dummy mobile numbers and their shared password are at the top of `backend/credit/management/commands/setup_demo.py`. Run `setup_demo` again to reset Rahul, Sahana and the admin. Add `--all` to also delete accounts made on the sign-up page.

Restart the server after every new frontend build. Until then, it serves a blank page.

OpenAI is optional. To use it, copy `.env.example` to `.env` and add your key.

## Where things are

| Place | Job |
|---|---|
| `backend/engine/` | The AI and lending rules, in plain Python with no Django |
| `backend/engine/forecast.py` | Our trained income model and the search for similar workers |
| `backend/engine/neural_loan.py` | The Neural Loan: creates each person's own AI and lets it decide |
| `backend/engine/lending.py` | Agreed limits, safe limit, and the test every AI must pass |
| `backend/engine/statement.py` | Reads bank and UPI statements, and finds who paid for work |
| `backend/engine/portfolio.py` | The work score and the signed portfolio a lender sees |
| `backend/engine/care.py` | What to do when a weekly payment does not go through |
| `backend/engine/settings.py` | Every setting of a training run, with its limits. The form in the Model Studio is made from it |
| `backend/engine/datasets.py` | The six datasets and their checks |
| `backend/engine/pipeline.py` | The seven training steps, and the checks before a version can go live |
| `backend/engine/registry.py` | The saved versions, and which one is live |
| `backend/engine/train.py` | Trains the loan model, with JAX |
| `backend/engine/workers.py` | Generated work histories, checked against published Indian figures |
| `backend/engine/partners.py` | Simulated bank and lender |
| `backend/engine/proof.py` | Compares the Neural Loan with a fixed EMI, a fixed share and a simple rule |
| `backend/studio/` | The Model Studio API, with FastAPI |
| `backend/credit/models.py` | SQL tables |
| `backend/credit/services.py` | The loan journey, from income check to last repayment |
| `backend/credit/views.py` | API for both portals |
| `frontend/src/worker/` | Worker portal pages |
| `frontend/src/admin/` | Admin portal pages, with the simulation for each person |
| `frontend/src/studio/` | Model Studio pages |
| `frontend/src/banker/` | The virtual banker: face, voice, words and walkthrough |

## Check it

```powershell
.venv\Scripts\python backend\manage.py test credit
```

## Train the models

Use the Model Studio, or run this inside `backend`. A full run takes about 10 minutes on this laptop, and `--quick` about 2.

```powershell
..\.venv\Scripts\python -m engine.pipeline
```

Each run makes a new version in `backend/engine/data/versions/`. Add `--live` to use it in the portal if it passes every check.
