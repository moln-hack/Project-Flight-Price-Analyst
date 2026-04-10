# Flight Price Analyst

A multi-agent system that collects real-time flight prices, performs exploratory data analysis, and delivers data-driven purchase recommendations — all through a conversational chat interface.

**Live demo:** https://flight-price-analyst-1023486273790.us-central1.run.app


## How It Works: The Three Steps

### Step 1 — Collect

**File:** `agents/collector.py` · **Tool:** `tools/serpapi_tool.py` → `search_flights_week`

The `CollectorAgent` calls the SerpApi Google Flights API to retrieve real-time one-way flight prices. It searches a **5-day window** centered on the user's requested date (±2 days), making up to 5 separate API calls and merging the results. Each query returns up to 10 offers per day (~50 total), covering airlines, prices, durations, stops, and departure/arrival times.

- Data source: **Google Flights via SerpApi** (live, runtime API — never hard-coded)
- The dataset is too large and too dynamic to load entirely into context
- Raw results are written to a file-based cache (`tools/cache.py`) so downstream agents can read them without re-fetching

### Step 2 — Explore and Analyze (EDA)

**File:** `agents/analyst.py` · **Tools:** `tools/stats_tool.py`

The `AnalystAgent` reads from the cache and calls three deterministic analysis tools in sequence:

| Tool | What it computes |
|---|---|
| `compute_price_statistics` | Overall distribution: mean, median, min, max, std, Q1, Q3 |
| `compare_airlines` | Per-airline avg/min/max prices, sorted cheapest-first |
| `analyze_price_by_date` | Per-date avg prices; identifies cheapest and most expensive dates |

The agent surfaces specific numbers (not a generic summary) and passes a structured JSON result to the next stage. If the user asks about a different route or date, different data is collected and different tools run against it — the EDA is fully dynamic.

### Step 3 — Hypothesize

**File:** `agents/hypothesis.py` · **Tools:** `tools/stats_tool.py`, `tools/visualizer.py`

The `HypothesisAgent` forms a data-grounded recommendation using two additional tools:

- `find_best_flights(user_date)` — identifies the cheapest flight on the user's exact date, and the cheapest alternative date if one is cheaper
- `get_prices_by_airline` — retrieves per-airline price lists for visualization
- `create_price_chart` — generates an interactive Plotly 1×2 dashboard (airline price ranges + date trend line) saved as an HTML artifact and embedded in the chat

The final response cites specific data points: airline names, prices, flight numbers, departure times, and savings amounts. The hypothesis is derived from collected data, not model weights.

---

## Architecture

```
User
 └── Orchestrator (LlmAgent)          — clarifies missing info, dispatches to pipeline
      └── AnalysisPipeline (SequentialAgent)
           ├── CollectorAgent          — fetches data via SerpApi
           ├── AnalystAgent            — computes statistics (3 tool calls)
           └── HypothesisAgent         — forms recommendation + chart (3 tool calls)
```

The multi-agent pattern used is **orchestrator → sequential pipeline**. Each agent has a distinct system prompt and set of responsibilities. State is passed between agents via ADK's `output_key` mechanism and the shared file cache.

---

## Core Requirements

| Requirement | Implementation |
|---|---|
| **Frontend** | Streamlit chat UI — `app.py` |
| **Agent framework** | Google ADK (`google-adk`) |
| **Tool calling** | 6 tools across 3 agents |
| **Non-trivial dataset** | SerpApi Google Flights — live API, ~50 offers per query |
| **Multi-agent pattern** | Orchestrator + SequentialAgent (3 sub-agents) — `agents/orchestrator.py` |
| **Deployed** | Google Cloud Run |
| **README** | This file |

## Grab-Bag

### Structured Output — `agents/analyst.py`, `agents/collector.py`

Each agent's system prompt requires structured JSON output at handoff points. The `CollectorAgent` outputs `{"status", "origin", "destination", "date_range", "total_offers"}` and the `AnalystAgent` outputs `{"status", "price_statistics", "airline_comparison", "date_analysis", "cheapest_airline", "cheapest_date"}`. The `HypothesisAgent` reads these via ADK's `{{collected_data}}` and `{{analysis_results}}` template variables.

### Data Visualization — `tools/visualizer.py` → `create_price_chart`

The Hypothesis agent calls `create_price_chart` with airline prices and date trends to generate an interactive Plotly 1×2 dashboard:
- **Left panel:** Price range by airline (min/max/mean markers)
- **Right panel:** Average price trend line across the 5-day window

The chart is saved as `data/dashboard.html` (persistent artifact) and rendered inline in the Streamlit chat via `st.components.v1.html`.

---

## Running Locally

**Prerequisites:** Python 3.11+, [uv](https://docs.astral.sh/uv/), a SerpApi key, and Google Cloud ADC credentials.

```bash
# 1. Clone and install dependencies
uv sync

# 2. Set environment variables (see table below)
export SERPAPI_API_KEY=your_key_here

# 3. Authenticate with Google Cloud (for Gemini via Vertex AI)
gcloud auth application-default login

# 4. Run the app
uv run streamlit run app.py
```

Open `http://localhost:8501` in your browser.

**Example queries:**
- `Flights from JFK to LAX on May 15`
- `How much does it cost to fly from ATL to ORD around June 1?`

---

## Project Structure

```
.
├── app.py                    # Streamlit frontend
├── agents/
│   ├── orchestrator.py       # Root agent + SequentialAgent pipeline
│   ├── collector.py          # Step 1: data collection
│   ├── analyst.py            # Step 2: EDA
│   └── hypothesis.py         # Step 3: hypothesis + visualization
├── tools/
│   ├── serpapi_tool.py       # Google Flights API client (search_flights_week)
│   ├── stats_tool.py         # Statistical analysis tools (EDA)
│   ├── visualizer.py         # Plotly chart generator
│   └── cache.py              # Shared file cache between agents
├── schemas/
│   └── flight_data.py        # Pydantic structured output schemas
└── data/
    └── dashboard.html        # Generated chart artifact (runtime output)
```

---

## Environment Variables

| Variable | Description |
|---|---|
| `SERPAPI_API_KEY` | SerpApi key for Google Flights access (free tier: 100 searches/month) |
| `GOOGLE_CLOUD_PROJECT` | GCP project ID for Vertex AI / Gemini |
| `GOOGLE_CLOUD_LOCATION` | GCP region (default: `us-central1`) |

## Notes

- The SerpApi free tier allows 100 searches/month. Each query uses up to 5 calls (one per day in the 5-day window).
- Flight data is cached in `/tmp/flight_analyst_cache/` and cleared before each new query to prevent stale results.
- All agents use `gemini-2.0-flash` for speed and cost efficiency.
