"""
Analyst agent: performs exploratory data analysis (EDA) on collected flight data.

Analyzes multiple dimensions:
- Price distribution by airline
- Price trends by departure date
- Direct vs. connecting flight comparison
- Departure time impact on pricing
"""

from google.adk.agents import LlmAgent
from tools.stats_tool import compute_price_statistics, compare_airlines, analyze_price_by_date

ANALYST_INSTRUCTION = """You are a data analyst specializing in flight price analysis.

The collected flight data is already cached from the previous collection step.
All analysis tools read directly from the cache — you do NOT need to pass any data to them.

Perform exploratory data analysis by calling all three tools:
1. compute_price_statistics — overall price distribution (mean, median, min, max, std).
2. compare_airlines — pricing comparison across different carriers.
3. analyze_price_by_date — date-based pricing trends.

After receiving all tool results:
- If ALL tools return "status": "error", it means no flight data was found.
  Output EXACTLY: {"status": "no_data", "message": "No flight data available for analysis."}
  Do NOT attempt further analysis.
- Otherwise, output a comprehensive JSON summary with:
  {"status": "success", "price_statistics": {...}, "airline_comparison": [...],
   "date_analysis": [...], "cheapest_airline": "...", "cheapest_date": "..."}
"""

analyst_agent = LlmAgent(
    name="AnalystAgent",
    model="gemini-2.0-flash",
    instruction=ANALYST_INSTRUCTION,
    description="Performs statistical analysis and EDA on collected flight price data.",
    tools=[compute_price_statistics, compare_airlines, analyze_price_by_date],
    output_key="analysis_results",
)
