# Paytm Gig Credit: credit that fits how gig workers earn

Paytm Build for India AI Hackathon, Bengaluru. Theme 7: Cross-Cutting Plays (underserved segment).

## 1. The idea

**Pitch:** "Today a loan is a paper contract. Ours is a small AI, made for one person."

| Part | What it does | Gig worker's benefit |
|---|---|---|
| Work portfolio | Turns past UPI and bank payments into proof of income | Can apply without a salary slip, even as a new user |
| Neural Loan | Creates a small AI for this person and this loan, then tests it | Sees how safe an amount is before applying |
| Weekly AutoPay | That AI chooses one safe amount a week. The bank pays the lender directly | No fixed EMI. ₹0 when there is no spare money |

**Who does what:** the lender (a bank or NBFC) owns the loan and takes the risk. Paytm proves income, chooses the weekly amount, reminds and helps. The money never passes through Paytm.

## 2. The problem

- Gig workers earn unevenly, but loans expect a salary slip and a fixed EMI.
- Press reports on the Economic Survey 2025-26 say India has about 1.2 crore gig workers, about 40% earn under Rs 15,000 a month, and uneven income makes credit hard to get.
- Lenders worry about collection. A fixed EMI often meets an empty account. We ask each week for an amount that fits what came in.

One engine serves four kinds of work. The main difference is how the money arrives:

| Work | Paid by | How money arrives |
|---|---|---|
| Delivery and rides | Swiggy, Uber, Rapido | Daily |
| Home services | Urban Company, NoBroker, office contracts | About weekly |
| Freelancer | Upwork, Fiverr, direct clients | Per project |
| Creator | YouTube, Instagram, brand deals | Monthly or per deal |

## 3. Flow

```mermaid
flowchart TB
  A[Paytm payments] --> B[Read who paid for work]
  N[New user: statement of any bank or UPI app] --> B
  B --> C[Work portfolio and score]
  C --> D[Maker AI writes a small AI for this person]
  D --> E{Test in 400 possible futures}
  E -->|Passes| F[Safe amount shown]
  E -->|Fails| G[Simple rule takes the same test]
  G --> F
  F --> H[Worker applies and approves AutoPay with a maximum]
  H --> I[Lender approves and pays the loan]
  I --> J[Every week: amount chosen and announced a day before]
  J --> K[Bank pays the lender directly]
  K --> J
```

| What can go wrong | What happens |
|---|---|
| Slow week, no spare money | The amount is ₹0. It is not a missed payment |
| Account is empty on the day | Nothing is taken. Next week's amount is worked out again |
| Worker needs a break | Two free skips in each loan |
| AutoPay is cancelled | A pay link with the same weekly amount, and one tap to turn AutoPay on again |
| No work income is seen | The worker is asked to add the account they are paid in now |
| 4 missed weeks | A person calls to agree on an easier plan. No late fee, no shaming |
| 13 missed weeks, or past the last date | The lender takes over, as with any loan |
| The bank is down | Not the worker's fault. It is tried again next week |

No method can force a repayment. A worker can always cancel AutoPay, so the limit is kept small and tested first.

**New users (cold start):** 45 days of history is the least we need. From 45 to 89 days the limit is at most Rs 5,000. From 90 days the full test decides.

## 4. Real or simulated

| Real: we built it | Simulated or missing |
|---|---|
| Reader for bank and UPI statements (CSV and Excel) | Rahul and Sahana |
| Filter for loans, refunds, friends, round trips and fake notes | Lender's approval and bank's debits |
| Trained income forecast, Neural Loan and safe limit | Balance and payments after the loan starts |
| Weekly amounts and problem handling | A live bank check. An uploaded file can be changed, so the lender asks for a bank check first |
| Signed work portfolio | PDF statements |

Needed for a real launch: Paytm's own payment data with consent, Account Aggregator for other banks and the balance, a lending partner, and UPI AutoPay through Paytm's gateway.

**Training data:** we found no public dataset of real daily gig income in India. The histories are generated, then matched to published figures. The admin's Proof test page shows both side by side.

| Source | Used for |
|---|---|
| [IDinsight study of delivery workers](https://www.idinsight.org/wp-content/uploads/2025/02/DERII-India_-Descriptive-Study-Report.pdf) | Riders' income, costs and weekly ups and downs, from platform payout records |
| [Urban Company partner earnings](https://investorrelations.urbancompany.com/esg) | Home services. Read from a search summary, so check it before quoting |
| [BCG figures on creators, in the press](https://www.etvbharat.com/en/!technology/the-reality-of-content-creator-earnings-in-india-only-a-handful-earn-handsome-income-enn25050502714) | Creators |
| Our own assumption | Freelancers. We found no reliable figure |

## 5. The Neural Loan

| Step | What happens | Idea taken from |
|---|---|---|
| Learn | The maker AI lives through about 1.5 million practice loans, and learns from how each one ended | [Deep hedging](https://arxiv.org/html/2410.22568v1), used on trading desks |
| Create | The maker writes 73 numbers: a new small AI for this person and this loan. No training is needed | [Hypernetworks](https://arxiv.org/pdf/2602.02137), used for data centres |
| Limit | The last layer cannot take more than 30% of new income, more than the AutoPay maximum, or two days of essential expenses, whatever was learned | [HardNet](https://arxiv.org/abs/2410.10807) |
| Test | It must repay in 96.5% of 400 futures and add at most 1 tight day a month. The aim is 95% in real life, and 96.5% was the lowest mark that gave it on separate workers. If not, the simple rule takes the same test | [Conformal policy control](https://arxiv.org/html/2603.02196) inspired the fallback. We do not use its mathematical guarantee |

We found no product or paper that joins these for a loan. We read summaries, not every paper in full, so do not claim that nobody has done it.

| Other decisions | How |
|---|---|
| Forecast | Gradient boosting predicts a low and a middle income. Workers beat the low one about 9 times in 10 |
| Possible futures | Finds workers with a similar past and uses what happened to them next |
| Eligible limit | The largest loan that passes the test |
| No loan | Offered to nobody whose expected income is below their living cost |
| Work score | Average of the parts on the worker's page: length of history, steady income, earnings above living cost, and past repayments. It explains and never decides |

Limits agreed once, in the Flex Contract:

| Limit | Value |
|---|---|
| Largest share of the income since the last debit | 30% |
| AutoPay maximum at a time | 6 weeks of even pace, never above Rs 15,000 |
| Notice before each debit | 1 day |
| Time to repay | 26 weeks, plus up to 6 more |
| Cost in the demo | 18% a year, flat |
| Largest loan | Rs 75,000 |

**Safety rule:** the language model only explains decisions. It never chooses an amount.

**Why AI is the core:** without the model there is no limit, no weekly amount and no forecast. A chatbot cannot replace it, because the decision comes from a model trained on payout histories and tested on workers it has not seen.

## 6. What the lender sees

- A signed summary: kind of work, who pays, average and careful month, score, other loans, weeks paid on time, and whether a bank confirmed it.
- Never the payments themselves.
- The worker sees the same summary before applying, and can delete the history when no loan is open.
- The signature shows that nobody changed it. It expires, so old income cannot be reused for long.

### Risk assessment (admin only)

`engine/risk.py` describes each borrower in the terms a credit team uses. It needs no extra model: the figures come from the 400 possible futures. For an open loan they are worked out from today on.

| Figure | Meaning |
|---|---|
| Probability of default | Share of futures in which the loan is not fully repaid by the final date |
| Expected loss | Average amount still unpaid across all futures |
| Risk grade | A and B are within policy, C is up to 3 times the policy, D is above that |
| Account status | RBI groups by days past due: Standard, SMA-0, SMA-1, SMA-2, NPA. Planned ₹0 weeks do not count |
| Risk factors | Seven facts, each against a benchmark. The benchmarks are prototype policy |

Workers never see the grade. The assessment supports the lender's decision and does not replace it.

## 7. Stack

```mermaid
flowchart LR
  R[Worker portal] --> A[Django API]
  D[Admin portal] --> A
  A --> S[Loan journey]
  S --> E[AI engine]
  S --> P[Simulated bank and lender]
  S --> Q[(SQL database)]
  D --> M[Model Studio API]
  M --> T[Training pipeline]
  T --> V[(Model versions)]
  V -->|Live version| E
```

| Part | Choice |
|---|---|
| Portals | React with Vite |
| API, login and admin rights | Django with Django REST Framework |
| Database | SQLite. Django can move to PostgreSQL or MySQL by changing its settings |
| Neural Loan | Trained with JAX, then run with plain NumPy inside Django |
| Forecast | scikit-learn |
| Model Studio | FastAPI on its own port. It uses the admin's sign-in from the portal. On the public website it allows only small runs, and no sign-off |
| Signed pass | PyJWT with Ed25519 |
| Answering questions about a weekly amount | OpenAI small model, optional. Fixed answers work without it |
| Voice | The browser's own speech tools |
| Tests | Django's test tool |

**Why two servers:** training is heavy and must never slow down the portal, so it runs apart. The live model is small and stays inside Django, so a loan decision needs no second server.

| SQL table | Holds |
|---|---|
| Worker | Login, city, balance |
| Payment | Each payment in or out, and whether a bank confirmed it |
| IncomeProfile | Safe limit, forecast, signed portfolio |
| LoanApplication | Each request, the lender's decision and the summary shared |
| Loan | Amount, total due, amount left, AutoPay on or off, help needed, and the person's own AI. The database allows one open loan per worker |
| Debit | Each week's income, amount, result and reason |
| Review | What a person thinks of one weekly decision |
| PartnerSettings | How the simulated bank and lender behave |

### Where things are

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
| `backend/engine/feedback.py` | Turns human reviews and live results into the setting for the next training run |
| `backend/engine/risk.py` | Risk grade, expected loss and risk factors for the admin |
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

## 8. Model Studio: how a model is made

```mermaid
flowchart LR
  A[Make 6 datasets] --> B[Check the data]
  B --> C[Train the income model]
  C --> D[Train the loan model]
  D --> E[Set the pass mark]
  E --> F[Final test on new people]
  F --> G{All checks passed?}
  G -->|Yes| H[A person signs off, with a reason]
  G -->|No| I[Cannot go live]
  H --> J[Live in the portal]
  J --> K[Compare with real results]
  J --> L[People review weekly decisions]
  L --> M[Feedback changes one training setting]
  M --> A
```

| Dataset | People | Used for |
|---|---|---|
| Income training | 10,000 | The income model learns from them. They are also the possible futures |
| Income safety margin | 1,200 | Corrects the low estimate |
| Practice loans | 16,000 | The loan model practises on them |
| Pass mark | 700 | Finds how strict the safety test must be |
| Final test | 1,000 | Never used for training. The same people test every version |
| New users | 300 | Tests people with only 60 or 90 days of history |

| Check before going live | Version 1 |
|---|---|
| At least 95% of safe loans are repaid | 95.5% |
| Collects more than a fixed EMI | 93.0% against 86.2% |
| Income stays above the low estimate at least 88% of the time | 90.0% |
| Data is within 25% of every published figure | Yes |
| Tested on at least 1,000 people | 1,000 |
| Not worse than the live version on the same people | First version |

| Good practice | How |
|---|---|
| A run can be repeated | Its settings are saved, and each dataset has a fingerprint |
| A run never touches the portal | Only "Put live" does, and an admin must confirm it |
| Running loans do not change | Each loan keeps the AI it was agreed with |
| Own data can be tested | Upload incomes as CSV. It is read once and not saved. It tests the income model only |

### Evaluation, human review and feedback

| Part | How |
|---|---|
| Evaluation | The Evaluation page shows the test result next to the live result: low estimate held, payments completed, people who agree, forecast error |
| Review queue | Decisions that need attention come first: not completed, ₹0 in a week with income, or more than 20% taken |
| Human review | The admin marks the amount as too low, right or too high. It never changes a payment |
| Feedback | After 5 reviews, the cost of low-balance days moves by up to 30%. "Too high" raises it, so the next AI takes less |
| Safety | The new version must pass the same checks, then a person signs it off. Their name, reason and time are saved |
| Fresh start | Reviews count only since the live version went live, so the same feedback is never used twice |

The test people and the goals never change because of feedback. Otherwise the model could pass by making the exam easier.

Limits: runs are one at a time on one computer, and files are kept in a folder. A real launch needs a job queue, shared storage, and reviewers who are not the people who trained the model. If many versions are tried on the same final test people, the best one is partly luck, so use new people before a launch.

## 9. Design rules in the code

| Rule | Where |
|---|---|
| One job per file | Statement, forecast, lending, care, portfolio and partners are separate in `engine/` |
| One decision path, reused | The same Neural Loan code runs in the portal, the limit search, the admin simulation and the proof test |
| Engine does not know about the website | `engine/` has no Django code |
| The API holds no business rules | `views.py` checks input and rights, then calls `services.py` |
| Each side sees only its own data | Workers cannot open admin data or the Model Studio. Tests check this |
| Settings live in one place | `engine/settings.py` makes the form, the limits and the checks of a run |

## 10. Proof test

1,000 generated gig workers, 250 of each kind, never used for training or tuning. Same person, same loan of half a month's income.

| Measure | Fixed EMI | Fixed share | Simple rule | Neural Loan |
|---|---|---|---|---|
| Money collected on time | 86.2% | 86.7% | 90.6% | 93.0% |
| Months behind schedule | 31.2% | 32.1% | 22.3% | 16.3% |
| Debits that failed | 49.0% | 30.8% | 0% | 0% |
| Low-balance days added | 6.1 | 5.0 | 5.7 | 6.0 |

| Work | Fixed EMI, on time | Neural Loan, on time | Got a safe loan | Average safe loan | Safe loans repaid |
|---|---|---|---|---|---|
| Delivery and rides | 74% | 84% | 34% | Rs 9,976 | 95% |
| Home services | 86% | 94% | 64% | Rs 11,450 | 96% |
| Freelancer | 92% | 97% | 51% | Rs 16,736 | 93% |
| Creator | 97% | 99% | 48% | Rs 15,504 | 98% |

| Other checks | Result |
|---|---|
| Eligible limit | Predicted 96.7% repaid, 95.5% were. The aim was 95% |
| Same total money lent by income alone | 90.9% repaid |
| New users with 60 days of history | 47% got a loan, average Rs 4,818, 97.1% repaid |
| New users with 90 days of history | 48% got a loan, average Rs 15,290, 95.2% repaid |
| One debit in ten fails at the bank | Still 92.7% collected on time |
| Passed the test with their own AI | 89%. The simple rule ran the rest |
| Monthly forecast error | Rs 7,547, against Rs 8,721 for a 3-month average |

What this means, honestly:

- The Neural Loan collects more than a fixed EMI with about the same number of short days.
- It beats our simple rule by about 2 points on collection, with slightly more short days. The gain is real but small.
- Debits do not fail in this test because the amount is checked against the balance a day before. It assumes the worker does not empty the account or cancel AutoPay, which real people will do.
- Half of the people are refused, and two thirds of riders. That is the price of a 95% promise.
- Freelancers fell below the 95% aim, and their income figures are our own assumption.
- On earlier tuning workers, one shared AI did about as well as a personal one. Do not claim that being personal is what makes it better.
- The histories are generated to match published figures. A pilot must repeat this test on real data.

## 11. Demo (3 minutes)

Open the worker portal and the admin portal side by side.

| Step | Where | Do | Say |
|---|---|---|---|
| 1 | Worker | Sign in as Rahul, press "Show me around" | "Rahul rides for Uber and Rapido. No salary slip. His UPI history is his proof." |
| 2 | Worker | Agree, then look at the portfolio and "What the lender will see" | "The lender sees this summary, never his payments." |
| 3 | Worker | Move the amount above the limit, then back, then apply | "We say no before he gets into trouble, not after." |
| 4 | Admin | Open Rahul, press Run simulation | "This is the AI made for him, and the 400 futures it was tested in." |
| 5 | Admin | Usual week, then No income | "He was ill. The AI asks for zero, and it is not a missed payment." |
| 6 | Worker | Turn AutoPay off, then Admin: Usual week | "He cancelled AutoPay. He gets a pay link, not a threat." |
| 7 | Admin | Open Sahana | "Same engine, an influencer. She is paid twice a month, so most weeks are zero." |
| 8 | Admin | Open Model Studio, show the datasets and version 1's checks | "Every model is tested on 1,000 new people before it can touch a loan." |
| 9 | Admin | Open Evaluation, review five decisions, press "Use this feedback in a new run" | "People check the AI, and their answers train the next version. Nothing goes live without a signature." |
| 10 | Worker | Sign up as a new person and add a statement | "New to Paytm? Bring the history from any bank or UPI app." |
