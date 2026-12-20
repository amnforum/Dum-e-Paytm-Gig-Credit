# Paytm Gig Credit

**Today a loan is a paper contract. Ours is a small AI, made for one person.**

Riders, home-service workers, freelancers and creators earn every week but have no salary slip. We turn their UPI history into proof of income. Then an AI builds a tiny neural network for each loan. Once a week it picks an amount the person can afford, and ₹0 is a valid answer.

![Sahana's loan page: this week's amount, what is left to repay, and the next 30 days](docs/images/worker.png)

> Built for the Paytm Build for India AI Hackathon, Theme 7. An independent prototype, not a Paytm product. The people, bank and lender are simulated, and the AI is trained on generated histories matched to published Indian figures.

## Live demo

**[Open the live demo](https://144-24-143-147.sslip.io)**. Press **Rahul**, **Sahana** or **Admin** on the first page. No sign-up and no password. Every visitor gets their own copies, so try anything.

Every push to `main` that changes the app is tested and goes live by itself: [deploy.yml](.github/workflows/deploy.yml).

## Results

Same 1,000 generated workers, same loans. The AI never saw these people in training.

![Neural Loan collects 93.0% on time against 86.2% for a fixed EMI. No debits bounce, against 49.0%](docs/images/results.svg)

## The new idea: an AI that writes another AI

```mermaid
flowchart LR
  A[UPI history] --> B[Income model<br/>150 decision trees]
  B --> C[Maker network<br/>trained on 15 lakh practice loans]
  C -->|writes 73 numbers| D[This person's own AI]
  D --> E[Safety layer<br/>cannot be broken]
  E --> F{Test in 400<br/>possible futures}
  F -->|Passes| G[Weekly AutoPay amount]
  F -->|Fails| H[Simple rule or a smaller loan]
```

| Part | What it does | Research behind it |
|---|---|---|
| **Maker network** | Writes a new 73-number neural network for each loan, with no training at that moment | [Hypernetworks](https://arxiv.org/pdf/2602.02137), used for data centres |
| **Practice loans** | Learns from how about 15 lakh practice loans ended, not from past approvals | [Deep hedging](https://arxiv.org/html/2410.22568v1), from trading desks |
| **Safety layer** | Never more than 30% of new income, whatever the AI learned | [HardNet](https://arxiv.org/abs/2410.10807) |
| **400 futures** | Must repay in 96.5% of them before the loan is offered | Inspired by [conformal policy control](https://arxiv.org/html/2603.02196) |

We found no product or paper that joins these four for a loan. The language model only explains decisions. It never chooses an amount.

![Left: one loan in 120 of its 400 futures. Right: the small neural network made for this borrower](docs/images/simulation.png)

**How to read it.** Left: each line is one possible future. Blue ones reach zero, orange ones are not repaid. Right: this borrower's own AI. Seven facts go in and one weekly share comes out. Blue pushes the share up, orange pushes it down.

## People stay in charge

```mermaid
flowchart LR
  A[Train] --> B[Test on 1,000 new people] --> C[A person signs off] --> D[Live] --> E[People review decisions] --> F[Feedback] --> A
```

Reviewers mark weekly amounts as too low, right or too high. After five reviews, that changes how the next AI is trained. "Too high" makes it gentler. It must then pass the same test and get a signature.

We ran the whole loop once with five trial reviews (three "too high", two "right"):

| Same 1,000 test people | v1, live | v3, trained with the feedback |
|---|---|---|
| Low-balance days added | 6.05 | **5.93** |
| Collected on time | 93.0% | 92.9% |
| Safe loans repaid | 95.5% | 95.6% |
| Checks passed | 5 of 5 | 6 of 6, waiting for a signature |

A small step in the right direction, on purpose: one round can move the setting by 30% at most.

![When reviewers say too high, the next AI adds fewer low-balance days. Our limit gives fewer loans, but more of them are repaid](docs/images/feedback.svg)

<details>
<summary>More pictures: evaluation page and risk assessment</summary>

![Evaluation page with the full cycle and live results](docs/images/evaluation.png)
![Risk assessment with grade, probability of default and risk factors](docs/images/risk.png)

</details>

## Try it yourself

You need Python 3.11 and Node 20. Run these in PowerShell, from this folder:

```powershell
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
npm install --prefix frontend
npm run build --prefix frontend
.venv\Scripts\python backend\manage.py migrate
.venv\Scripts\python backend\manage.py setup_demo
.venv\Scripts\python backend\manage.py runserver
```

Dummy accounts, for your own computer only. The password for all three is `Kamai@2026`.

| Who | Mobile | Open | Try this |
|---|---|---|---|
| Rahul, rides for Uber and Rapido | 9000000001 | http://localhost:8000 | Agree, move the amount above the limit, then apply |
| Sahana, influencer with a running loan | 9000000002 | http://localhost:8000 | See why most weeks are ₹0 |
| Admin | 9000000000 | http://127.0.0.1:8000/admin | Open Rahul and press Run simulation |

The two addresses let you stay signed in as a worker and as the admin together.

For the Model Studio (training, versions, evaluation), start a second terminal. Then open it from the admin's side menu.

```powershell
.venv\Scripts\python backend\studio
```

Run `setup_demo` again to reset the accounts. An OpenAI key is optional: copy `.env.example` to `.env`.

## Stack

| Part | Built with |
|---|---|
| Neural Loan | JAX for training, plain NumPy when live |
| Income model | scikit-learn |
| Training and versions | FastAPI Model Studio |
| Portal | Django, SQL, React |
| Signed work portfolio | Ed25519 signature, so nobody can change it |

```powershell
.venv\Scripts\python backend\manage.py test credit
```

To train from the command line, run `..\.venv\Scripts\python -m engine.pipeline` inside `backend`. Add `--quick` for a short run.

## Honest limits

- The histories are generated, because we found no public dataset of real daily gig income in India. A pilot must repeat the test on real data.
- The gain over our own simple rule is small: 93.0% against 90.6% collected on time.
- About half of the test people get no loan. That is the price of aiming for 95% of loans repaid.
- Anyone can cancel AutoPay. No AI can force a repayment.

More detail: [ARCHITECTURE.md](ARCHITECTURE.md) has the flows, datasets, checks, full results, file list and a 3-minute demo.
