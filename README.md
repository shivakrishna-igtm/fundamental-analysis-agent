# Fundamental Analysis Agent

**One stock ticker in. One equity research brief out.** I built this Python project to investigate how much of an equity analyst's first draft I could automate while keeping the inputs, assumptions and rating decision open to review.

[Run locally](#run-locally) · [Architecture](#architecture) · [Engineering decisions](#engineering-decisions) · [Rating table](#rating-table) · [Evaluation](#evaluation) · [Known limits](#known-limits)

## The business problem

Imagine a research desk reviewing 50 companies before a portfolio meeting. Every analyst can paste a filing into a chat window. The harder part is getting everyone to use comparable periods, the same ratio formulas and a consistent rating policy. A beautifully written answer can still use the wrong denominator.

I started with three questions.

1. How healthy is the business, and what changed over three financial years?
2. How does its market price compare with future cash flows under explicit assumptions and with comparable companies?
3. What evidence could change that view, and which claims still need a human check?

The analyst supplies a ticker. The application prepares a forward-looking research draft using historical statements, market data and recent headlines. Portfolio performance attribution, stock discovery and order execution are outside its scope.

### A sample decision

In one development run the model described a profitable business, the valuation specialist judged the shares significantly overvalued, and the risk specialist returned moderate risk. Those judgments can coexist. The table below the analysis mapped the pair to **SELL**. A change in headline sentiment alone would leave that lookup unchanged.

```text
FUNDAMENTAL ANALYSIS BRIEF
Apple Inc. (AAPL) | Technology | 2026-12-21

INVESTMENT VERDICT
Valuation verdict     SIGNIFICANTLY OVERVALUED
Risk verdict          MODERATE
Applying rating table SELL
Overall rating        SELL
Sentiment             Neutral
Intrinsic value (DCF) USD 109.94
Current price         USD 341.32
Upside/downside       -67.79%
```

This excerpt records the model output from a historical test. Prices, estimates and conclusions have not been independently verified. The full Markdown brief adds an executive summary, financial health, valuation, market sentiment and catalysts, risks, bull/base/bear cases and a conclusion. **Educational use only. No investment advice.**

## Run locally

Use Python 3.12 for the development setup. The CLI accepts one ticker per request and defaults to AAPL. The examples below use macOS or Linux.

```bash
git clone --branch v1/equity-research-brief https://github.com/shivakrishna-igtm/fundamental-analysis-agent.git
cd fundamental-analysis-agent
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create a local `.env` in the repository root. Set these values using your [OpenRouter](https://openrouter.ai/keys) and [Financial Modeling Prep](https://site.financialmodelingprep.com/developer/docs) accounts.

```dotenv
OPENROUTER_API_KEY=replace_with_your_openrouter_key
FMP_KEY=replace_with_your_fmp_key
```

Keep `.env` and `.venv/` out of Git. Check with `git check-ignore .env .venv/bin/python`. The model ID is `openai/gpt-5.1` through OpenRouter. Your account needs model access and credits. FMP must allow the requested statements and ticker. Use public data only. Specialist prompts and retrieved evidence go to the model provider.

```bash
python main.py AAPL
python main.py MSFT > brief.md
```

Each command starts a separate paid analysis. Diagnostics go to stderr so stdout can be redirected to Markdown. The first run downloads [ProsusAI/finbert](https://huggingface.co/ProsusAI/finbert) and needs network access and several hundred MB of storage. Later processes still load the weights into memory. An HF token is optional for this public model. The RSS and yfinance paths require internet access but no additional key here.

**Check the output.** Look for one brief, a company header, a valuation/risk pair matching the table and an execution summary. A normal `end_turn` only describes how the agent stopped. Check the numbers and evidence before relying on the draft.

## Architecture

I separated two questions that are easy to confuse in a multi-agent project. Who decides what work is needed? Which data must exist before that work can run?

### Who delegates

The supervisor receives the first request. Each specialist is exposed through a Strands `@tool` wrapper. The model sees a name, description and arguments. Python owns the implementation. Specialists return findings to the supervisor. A report correction goes through the same supervisor.

```mermaid
flowchart TD
    U["Analyst enters ticker"] --> S["LLM supervisor"]
    S <-->|Delegate and review| F["Financial data"]
    S <-->|Delegate and review| N["News and sentiment"]
    S <-->|Delegate and review| R["Risk"]
    S <-->|Delegate and review| V["Valuation"]
    S -->|Request draft| W["Report writer"]
    W -->|Correction or acknowledgment| S
    W -->|Accepted Markdown| C["Request cache"]
    S -->|Finish| M["CLI"]
    C --> M
```

### Which work can overlap

These arrows show prerequisites for a full brief. A dependency can start on demand even when the supervisor requests Risk first.

```mermaid
flowchart LR
    F["Three statements and ratios"] --> V["DCF and peer comparison"]
    F --> R["Risk assessment"]
    N["Company news"] --> B["FinBERT"]
    B --> R
    F --> W["Review four results"]
    B --> W
    R --> W
    V --> W
    W --> D{"Ready?"}
    D -->|Yes| O["Store brief"]
    D -->|No| S["Supervisor requests correction"]
```

The first pass has an acyclic dependency graph. The review process can revisit an earlier specialist. This is how the project combines a supervisor with a DAG without requiring a cyclic dependency between the specialists themselves.

| Component | Code | Responsible for |
|---|---|---|
| Entry point | [main.py](main.py) | Credentials, model configuration, one request, timeout, usage and output |
| Supervisor | [orchestrator.py](agents/orchestrator.py) | Delegation, dependencies, task reuse, corrective routing |
| Financial data | [Agent](agents/financial_data_agent.py) · [Tools](tools/financial_tools) | Income, balance sheet, cash flows and ratios |
| News | [Agent](agents/news_sentiment_agent.py) · [Tools](tools/news_tools) | Google News RSS, headline classification, evidence summary |
| Risk | [risk_agent.py](agents/risk_agent.py) | Liquidity, leverage, external risks and mitigating factors |
| Valuation | [Agent](agents/valuation_agent.py) · [Tools](tools/valuation_tools) | DCF, market price and peer multiples |
| Report | [report_writer_agent.py](agents/report_writer_agent.py) | Input preparation, rating policy, Pydantic contract and Markdown draft |

## Engineering decisions

### 1. Establish a working baseline

I started by calling one model through OpenRouter. A question about the weather was a useful test. The model answered, but it had no live weather feed. The same issue applies to today's stock price. A working API connection established connectivity. I still needed data sources.

I chose the Strands OpenAI-compatible adapter to connect to OpenRouter. The adapter speaks the API protocol, the base URL selects the gateway, and the model ID selects the model. This kept model configuration in one place. I used a general model for interpretation and a smaller local model for repetitive classification. I did not need a different generative model for every specialist.

The first working pipeline called the specialists one after another in Python. It made debugging straightforward. It also made news wait for statements even though neither requires the other's output. Once each specialist worked alone, I had a baseline for introducing concurrency.

### 2. Decide where judgment belongs

| Decision | Original idea or failure | What I chose and why |
|---|---|---|
| Financial retrieval | Ask for figures in a prompt | Separate FMP tools let Risk request a balance sheet without asking for every statement. The docstring describes the tool and Python supplies the endpoint, parameters and timeout. |
| Arithmetic | Ask the model to compute ratios | Python aligns reporting dates and calculates ratios. The model explains changes. This makes formulas independently testable. |
| Coordination | A fixed sequence knows the next function but cannot interpret a missing rationale | An LLM supervisor chooses specialists and writes corrective feedback. Python encodes known dependencies. A swarm would shift routing toward peer handoffs. I wanted one place to review issues. |
| Evidence | Add a retrieval stack by default | Direct API lookups match the ticker and reporting task. There is no embedding index, vector database or full filing search in this version. |
| Output | Let the supervisor rewrite a finished brief | Save the original Markdown in request state. Send only an acknowledgment on success, or actionable feedback on failure. This avoids a second full draft. |
| Scope | Put every responsibility in the coordinator | Apply the single responsibility principle. The supervisor coordinates, finance tools calculate, the reporting module owns the rating policy and response contract, and the CLI delivers the result. |

The supervisor is a Strands `Agent` instance. I used a factory and nested functions so each request gets its own specialist instances and dictionaries. A closure lets a tool access the shared state without exposing it as an argument the model must invent. A regular helper such as `execute_agent` stays private to Python. Only registered wrappers are available for delegation.

### 3. Make concurrency safe enough to reason about

Suppose statements take five seconds, news ten and valuation four. Waiting for both initial tasks before starting valuation takes 14 seconds. Starting valuation when statements finish brings that part of the workflow down to ten. These numbers illustrate scheduling, not a measured speedup.

```text
Illustration           0s        5s        10s       15s
Financial              ██████████
News                   ████████████████████
Valuation                        ████████
Risk can start                             ↑
```

- `asyncio.create_task` schedules work and keeps a handle to it. Financial, Risk and Valuation can await the same financial task. This is request coalescing.
- `asyncio.gather` waits for the inputs a step actually needs. It returns results in argument order. The report always unpacks financial, news, risk and valuation in that order, regardless of completion order.
- The NewsAgent uses a sequential tool executor. An early trace read zero articles just before retrieval stored ten. A prompt alone left that timing to the model. Sequencing helps, but the model must still request retrieval first.
- A missing default for `force_refresh` and `feedback` broke only Risk and Valuation. Their dependency calls used the shorter function signature. Restoring defaults let them reuse upstream tasks without sending risk-specific feedback to Finance.

Concurrency here means overlapping eligible work. Network waits, CPU inference and synchronous libraries still affect wall time.

### 4. Separate three kinds of reuse

| Layer | Example | What it saves |
|---|---|---|
| Task dictionary | `("financial", "AAPL")` | Duplicate specialist invocations, including simultaneous requests |
| Data dictionary | `income_statement_AAPL`, `key_ratios_AAPL`, `recent_news_AAPL`, `sentiment_AAPL` | Repeated retrieval, calculations and classification within the request |
| Provider prompt cache | `cacheReadInputTokens` | Reprocessing eligible prompt prefixes where supported |

A first ratio lookup can miss even with three cached statements. The statements are inputs and the ratios are a separate result. An earlier key mismatch also made valid statements appear missing. Checking the producer and consumer keys exposed the issue.

I kept the first two caches in memory because the use case is a single research request. Each CLI run starts fresh. A shared Redis cache would require decisions about expiry, revisions, isolation and invalidation across requests.

### 5. Close the feedback loop

A completed task can still contain a bad answer. Reusing it for every supervisor request originally returned the same answer on correction. Now a forced refresh replaces a completed specialist task and supplies the actual issue. An in-flight task is shared until it finishes.

```mermaid
sequenceDiagram
    participant S as Supervisor
    participant W as Report review
    participant V as Valuation
    participant C as Request cache
    S->>W: Review four results
    W-->>S: Missing valuation label
    S->>V: Refresh with specific feedback
    V->>C: Read existing financial inputs
    V-->>S: Revised analysis
    S->>W: Review updated results
    W->>C: Store successful Markdown
    W-->>S: Acknowledge completion
```

This example assumes valid source data. If the provider supplied incomplete statements, retrying reasoning alone will reuse incomplete data. A corrected input may also require a fresh risk assessment or valuation. Automatic cascading invalidation remains open.

The report writer originally returned free text. A check for the substring `correction_required` could accidentally publish “Need more information” as a report. Now the SDK receives a Pydantic class through `structured_output_model`. The reporting module checks which fields belong together.

```json
{
  "status": "correction_required",
  "affected_agent": "valuation_analysis",
  "issue": "The valuation verdict is missing.",
  "report": null
}
```

A successful result needs nonempty Markdown. A correction needs a specialist and an issue. Python also checks the two labels before lookup. The other specialist responses are still prompt-guided JSON, and a plausible but inaccurate paragraph can pass validation.

### 6. Bound the request

I initially considered a global counter for two corrective retries. Two was a design guess. What mattered for this prototype was bounding the total work, including repeated report calls that might never set `force_refresh`.

The CLI requests **25 shared turns** and a **120-second asynchronous timeout**. `invocation_state` carries data, while `tool_context.invocation_context` passes the Strands request budget into the specialists and writer. A turn includes a model call and its requested tools. Four tools requested together do not automatically consume four supervisor turns. Nested agents have their own turns in the shared request.

A turn cap is not an exact HTTP request or cost ceiling. The timeout is cooperative, and model loading happens before it begins. Stop reasons and token usage go to stderr. The CLI falls back to a human-review message if no successful draft was stored.

## Financial methodology

[Financial Modeling Prep](https://site.financialmodelingprep.com/developer/docs) supplies up to three annual income statements, balance sheets and cash flow statements. The [ratio tool](tools/financial_tools/compute_key_ratios.py) matches by date rather than assuming all arrays arrive in the same order. Missing inputs or a zero denominator can produce a null ratio.

| Metric | Calculation | Question |
|---|---|---|
| Gross margin | Gross profit / revenue | How much remains after direct costs? |
| Net margin | Net income / revenue | How much of sales becomes profit? |
| Current ratio | Current assets / current liabilities | How much short-term coverage is available? |
| Debt to equity | Total debt / shareholder equity | How much leverage supports the business? |
| Free cash flow margin | Free cash flow / revenue | How much sales revenue converts to free cash flow? |

The [DCF tool](tools/valuation_tools/run_dcf_model.py) uses the most recent common statement date. It estimates operating cash flow available to capital providers from after-tax operating income, depreciation and amortization, capital spending and the signed working-capital adjustment. It projects five years at 5% growth, discounts at 10%, assumes 2.5% terminal growth and a 25% tax rate. These fixed assumptions are illustrative. The terminal growth rate must stay below the discount rate.

Discounted projections plus discounted terminal value give enterprise value. Adding cash, subtracting debt and dividing by shares gives an estimate per share. The tool rejects nonpositive starting cash flow, missing required market inputs and a statement/quote currency mismatch. The [peer tool](tools/valuation_tools/get_peer_multiples.py) compares trailing P/E with the median of positive peer multiples from yfinance. Peer selection, working-capital sign conventions and a mix of historical statements and current quotes all merit review.

## Rating table

I wanted two analysts with the same pair of verdicts to arrive at the same rating. The valuation specialist considers DCF and peers. Risk makes an evidence-based judgment about exposure and mitigating factors. Python looks up their labels in [calculate_rating](agents/report_writer_agent.py).

| Valuation | Low | Moderate | Elevated | High |
|---|---|---|---|---|
| Significantly undervalued | Strong buy | Buy | Hold | Hold |
| Slightly undervalued | Buy | Buy | Hold | Hold |
| Fairly valued | Hold | Hold | Hold | Hold |
| Slightly overvalued | Hold | Sell | Sell | Strong sell |
| Significantly overvalued | Hold | Sell | Strong sell | Strong sell |

The lookup is deterministic. Selecting the labels and writing the final text still involve model judgment. A bullish news cycle and a sell rating can coexist because sentiment adds context but has no vote in this matrix. This is an educational policy, not a backtested trading strategy.

## News retrieval and target-dependent sentiment

The first FMP news request returned HTTP 402. Parsing the non-JSON response obscured the original error. I kept FMP for statements and tested other news sources separately, avoiding a paid model run for each retrieval experiment.

| Experiment | What happened | Decision |
|---|---|---|
| Yahoo ticker feed | AAPL appeared alongside index and other-company articles | Inspect raw headlines before interpreting the scores |
| Yahoo company search | Ten titles came back as `None` in my parser because the search response placed `title` at the top level | Fix extraction, then evaluate relevance separately |
| Yahoo search after parsing fix | One of ten displayed headlines named Apple. An AAPL metadata tag alone did not show what the story said about Apple | Test a more explicit company query |
| Google News RSS | All ten sampled headlines named Apple or AAPL. Two were multi-stock lists and several others were quote or forecast pages | Keep RSS for this prototype. Treat ticker mentions as a weak relevance signal |

The [retrieval tool](tools/news_tools/search_recent_news.py) gets the company name and sector from a yfinance lookup and saves the metadata for the report header. It queries the US English RSS feed with the company name or ticker and `when:7d`, strips the publisher suffix and keeps the first ten usable titles in feed order. The feed can contain duplicate stories and does not guarantee ten recent, distinct corporate events.

[FinBERT](tools/news_tools/analyze_sentiment.py) runs locally through Transformers and PyTorch. I forced CPU inference after an Apple Metal compatibility error. The maximum-score label is recorded for each headline. The news specialist summarizes those predictions. It sees headlines, not verified article bodies.

**Whose outcome did the headline describe?** One story said a fund suffered because it held too little Apple while Apple rallied on strong demand. FinBERT assigned negative sentiment with a score of 0.8006. That makes sense for the fund, yet the same headline describes strength in Apple. Confidence cannot select the intended subject. The prompt asks for this distinction. Explicit entity-level sentiment scoring remains unimplemented.

## Evaluation

### What changed in actual runs

These are selected single-ticker development traces, not a controlled benchmark. The inputs, model responses and prompts changed between runs. Cache-read tokens are a subset of input tokens.

| AAPL run | Turns | Input | Output | Total | Cached input |
|---|---:|---:|---:|---:|---:|
| First measured full run | 17 | 47,750 | 10,139 | 57,889 | 33,792 |
| RSS integration | 14 | 35,478 | 8,517 | 43,995 | 18,432 |
| First formatted brief | 14 | 37,399 | 7,390 | 44,789 | 21,504 |
| Brief with sector and explicit rating | 14 | 37,269 | 4,715 | 41,984 | 26,112 |

```text
Total tokens per run                 Each block ≈ 2,000 tokens

First measured run    █████████████████████████████  57,889
RSS integration       ██████████████████████         43,995
First brief           ██████████████████████         44,789
Brief with sector     █████████████████████          41,984
```

The last run used about 27.5% fewer tokens than the first. It would take repeated runs on the same frozen inputs to attribute the difference to a particular change. Provider charges also depend on model and cache pricing.

### What a successful run missed

One generated brief quoted $132.2B in net income and $478.8B in revenue but printed a 26.0% net margin. The rounded inputs imply **27.61%**. Schema validation accepted the text. The trace established that a discrepancy existed, but identifying its origin requires comparing the raw statement, ratio tool output, specialist JSON and final wording.

| Quality question | How I would check it |
|---|---|
| Did retrieval find useful stories? | Label the first ten titles for direct company relevance. Precision@10 is the relevant count divided by ten. Include a separate label for generic quote pages. |
| Is the sentiment about the right company? | Label entity and direction separately. Compare per-class precision and recall, especially for negative news. |
| Did the model add a claim? | Trace each claim to a specific title or tool field. A broad market rally alone cannot establish that Apple rallied. |
| Are figures faithful? | Recompute ratios from matched source dates and check units, rounding and currency against each report. |
| Is the system efficient? | Track latency, request turns, tokens, provider costs and retries over the same test cases. |

### Six pending experiments

**Status: planned.** The development runs above raised six questions. I would start with numerical accuracy because it gives the other experiments a common way to judge report quality.

For each comparison, replay the same dated statements, quotes, peer data and headlines across several tickers. Include incomplete inputs. Keep the model version and settings fixed except when comparing models. Repeat each case, alternate run order and publish the number of attempts, including failures. Record the commit, input snapshot, elapsed time, tool calls and cost for each run.

#### 1. Can a wrong number survive a valid report?

The 26.0% margin passed schema validation. Use that example as a regression test. Independently recompute net margin from full-precision income and revenue for the same period, then compare the tool result, specialist output and final report at the displayed precision. Check currency, units and fiscal dates separately. Track mismatches per checked figure and how many reports contain at least one error. The first stage where the value changes tells us where to investigate.

#### 2. Do specialists improve the brief?

Give one agent the same tools, evidence, rating rules and output requirements as the supervised team. Have reviewers score anonymized reports for completeness, numerical accuracy and support for claims. Compare pass rates, elapsed time and cost per passing brief. If the simpler setup matches quality at lower cost, reconsider which tasks need a specialist.

#### 3. Does FinBERT capture sentiment about the target company?

AAPL appeared in the metadata for stories about other companies. First label whether each headline directly concerns the ticker. Then have two reviewers label sentiment toward that company and resolve disagreements. Compare FinBERT and the general LLM on the same relevant headlines. Report retrieval precision separately from per-class precision, recall, inference time and cost. Inspect missed negative stories before choosing a model.

#### 4. How much time does concurrency save?

Replay the same specialist calls sequentially and with independent work overlapping. Keep dependencies intact in both runs. Measure end-to-end median and 95th-percentile latency, time spent waiting on dependencies and failure rate. Report cold model starts separately. Check whether faster runs still pass the same quality checks.

#### 5. What does request-scoped reuse actually save?

Run the same requests with and without reuse of completed tasks, then vary reuse of fetched data and computed ratios separately. Preserve required data handoffs. Count duplicate provider calls, model tokens, billed cost and stale results after a correction. Provider-cached input tokens measure a different mechanism. The observed 27.5% token decline cannot establish application cache savings.

#### 6. How often does the whole workflow succeed?

Test complete inputs, missing statements, empty news, conflicting figures and provider timeouts. Specify the expected outcome for each case before running it. A complete case needs an evidence-backed brief with correct numbers and a rating consistent with the table. A case missing essential evidence needs an explicit request for correction or review. Report correct outcomes divided by all attempts, with successful briefs, appropriate escalations and failures shown separately. Track how often repeated runs of the same case all pass.

### Reproduce a few checks

Run these after installing dependencies. The rating check imports only the report module and makes no model request.

```bash
python - <<'PY'
from agents.report_writer_agent import calculate_rating
assert calculate_rating("SIGNIFICANTLY OVERVALUED", "MODERATE") == "SELL"
assert calculate_rating("SIGNIFICANTLY OVERVALUED", "ELEVATED") == "STRONG SELL"
assert calculate_rating("FAIRLY VALUED", "HIGH") == "HOLD"
assert calculate_rating("UNKNOWN", "LOW") == "UNAVAILABLE"
print("Rating checks passed")
PY
```

For an integration check, run a ticker with available statements and compare the verdicts to the table. During debugging, inspect the retrieved titles, FinBERT labels and specialist summaries separately. Parallel console streams once interleaved two JSON responses. Disabling the default callbacks made the final report readable without changing task results.

## Troubleshooting

| Symptom | First check |
|---|---|
| Missing `FMP_KEY` or 401 | Save `.env`, check the exact variable name and load it before accessing the environment. Never print the key. |
| HTTP 402 or a JSON decode failure | Inspect the HTTP status and endpoint entitlement before parsing. Avoid logging request URLs containing credentials. |
| Missing statements despite successful calls | Check the normalized ticker, cache keys, matching dates and the order of tool calls. |
| No usable sentiment | Distinguish empty retrieval, missing titles, unrelated coverage and a genuinely neutral prediction. |
| Import errors | Activate the project environment and launch `main.py` from the repository root. |
| Report unavailable | Inspect the stop reason, structured response and specialist labels. Missing evidence can persist across reasoning retries. |

## Known limits

- This is a single-ticker research prototype. The data feeds, source freshness and generated recommendations need independent review.
- The 450-word goal, final rating text and preservation of financial figures are prompt instructions. No final numeric reconciliation or hard length check runs yet.
- FinBERT can misidentify the relevant party. Sentiment aggregation remains model judgment. A ticker match alone does not establish a catalyst.
- Price, share count and news can change between requests. There is no point-in-time dataset, historical replay or automatic refresh of all dependent results.
- Live provider failures, partial results and simultaneous correction requests need broader integration testing. The CLI is intended for analyst review before any use of its output.
