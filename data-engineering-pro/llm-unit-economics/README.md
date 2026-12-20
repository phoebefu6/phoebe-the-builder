# Token Cost Is Not the Cost

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/phoebefu6/phoebe-the-builder/blob/main/data-engineering-pro/llm-unit-economics/demo.ipynb)
[![Binder](https://mybinder.org/badge_logo.svg)](https://mybinder.org/v2/gh/phoebefu6/phoebe-the-builder/main?labpath=data-engineering-pro/llm-unit-economics/demo.ipynb)

> We picked the model that was 161 times cheaper per token, and every finished ticket cost us almost six times more.

![left: cost per completed task for each model tier, split into tokens, people and wrong answers that reached the customer; right: the cheapest policy as the cost of one wrong answer changes](unit_cost.png)

## The short version

NOT a spend logger (see built `llm-cost-tracker`, Day 85), a pre-build estimator (`token-cost-estimator`, Day 125) or a
router (`llm-router`, Day 90): this build prices an LLM workflow per **completed task**, counting every retry, every
escalation, every person who fixes a flagged answer, and every wrong answer that gets past the validator to a customer.

A fictional support workflow (50% extract, 30% summarise, 20% resolve) runs on four fictional model tiers from
$0.13 to $20.96 per million tokens. A validator catches 70% of wrong answers and flags 3% of right ones. Flagged answers
are retried twice with the error appended, then go to a person ($4). A wrong answer that reaches the customer costs a
reopened ticket ($15). All prices, accuracies and costs are illustrative; every number below is in `evidence.txt`.

| policy | $ per Mtok | $ per completed task | tokens share | wrong answers reaching customers |
|---|---|---|---|---|
| premium-large | 20.96 | **0.54** | 23.1% | 2.53% |
| balanced-mid | 4.19 | 0.82 | 3.2% | 4.83% |
| fast-small | 1.12 | 1.71 | 0.5% | 10.33% |
| budget-nano | 0.13 | 3.20 | 0.0% | 19.34% |
| cascade nano > mid > large | mixed | 1.70 | 0.8% | 11.15% |

## What it found

- **The order reverses completely.** Cheapest per token is the dearest per completed task: budget-nano is 161x cheaper
  per token than premium-large and 5.9x dearer per finished task. Routing each task type to its cheapest-per-completed-task
  tier picks premium-large for all three.
- **Tokens are not the bill.** They are 23.1% of the dear model's cost per task and under 1% of every cheaper tier's. The
  bill is wrong answers that reach customers.
- **Retries on a cheap model buy more escapes.** A retry is another roll past a validator that misses 30% of wrong
  answers. budget-nano's wrong answers reaching customers go from 10.13% with no retries to 19.34% with two, and its
  cost per task rises from $2.58 to $3.20. Only premium-large and balanced-mid get cheaper by retrying.
- **The cascade's saving is a validator's promise.** It sends only 0.27% of tasks to a person, because each escalation
  happens only after a flag. It wins once the validator catches 99% of wrong answers ($0.10 vs $0.26 per task), and not
  at 90%.
- **Price an escape before you compare models.** At $1 or less per wrong answer that reaches a customer the cascade is
  cheapest; at $2 balanced-mid; from $3 premium-large.
- The cheapest policy is premium-large in all 10 other seeds; nano costs 5.4x-6.5x as much.

**Negative results and limits.** The accuracies are invented, not measured; replace `ACCURACY` with your own eval set.
Latency, rate limits and caching are not modelled. Failures are either "sticky" (every retry on that model fails) or
independent, with nothing in between. The validator is free and equally good on every tier. A person always fixes a
flagged task correctly.

## Business Impact
- **Before:** model choice made from a price-per-token table; the cost of retries, people and wrong answers shows up
  later in support queues and nobody connects it to the model.
- **After:** one table, cost per completed task, with the share that is tokens and the two numbers that decide it: the
  validator's catch rate and the price of a wrong answer.
- **Estimated ROI:** in this fictional workflow the wrong choice costs $2.66 more per task; at 10,000 tasks a day that
  is about $26,600 a day.

## Tech Stack
Python, NumPy (simulation with a closed-form oracle), matplotlib, Streamlit, pytest, Docker.

## Demo

**[Run the interactive demo notebook →](demo.ipynb)** - pre-rendered with outputs, or click the Colab/Binder badges above to run it live.

For the Streamlit app (move the validator, retries, person cost and escape cost):
```bash
pip install -r requirements.txt
streamlit run app.py
```

Reproduce every number: `python evidence.py && python make_chart.py && python build_notebook.py`.

## Learning Connection
Built while studying LLM operations and FinOps for AI workloads.
Applies: unit economics (cost per outcome, not per input), Monte Carlo with an analytic test oracle, and sensitivity
analysis on the two assumptions that flip the decision.

## Impact Note
- **Who benefits:** teams choosing a model tier or a cascade for a production LLM workflow, and the finance partner
  who has to defend the bill.
- **Potential risks:** the default numbers are fictional; a team that copies them instead of measuring its own accuracy
  and escape cost will get a confident wrong answer. This is a decision frame, not a price list.
