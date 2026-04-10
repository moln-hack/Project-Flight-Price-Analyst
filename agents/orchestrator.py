"""
Orchestrator agent: the root agent that coordinates the entire flight analysis workflow.

Architecture:
- Orchestrator (LlmAgent): Handles user interaction, clarifies missing info
- AnalysisPipeline (SequentialAgent): Runs Collector → Analyst → Hypothesis in order

The Orchestrator delegates to the pipeline once all required info is gathered.
"""

from datetime import date

from google.adk.agents import LlmAgent, SequentialAgent
from agents.collector import collector_agent
from agents.analyst import analyst_agent
from agents.hypothesis import hypothesis_agent

TODAY = date.today().isoformat()

# Sequential pipeline: Collector → Analyst → Hypothesis
analysis_pipeline = SequentialAgent(
    name="AnalysisPipeline",
    description="Runs the full flight analysis pipeline: collect data, analyze, and form hypothesis.",
    sub_agents=[collector_agent, analyst_agent, hypothesis_agent],
)

ORCHESTRATOR_INSTRUCTION = f"""You are a flight price analysis assistant. Your job is to help users
find and analyze flight prices across multiple dimensions.

Today's date is {TODAY}.

When a user asks about flight prices, gather the following before delegating:
- Origin city/airport (IATA code like JFK, LAX, etc.)
- Destination city/airport
- Travel date(s) — convert to YYYY-MM-DD format. If the user omits the year, use {TODAY[:4]}.
  If the resulting date is in the past, use {int(TODAY[:4]) + 1}. NEVER ask the user for the year.

If origin or destination is missing, ask the user.
Convert city names to IATA codes (e.g. New York → JFK, Atlanta → ATL, Los Angeles → LAX).

Once you have all required information, delegate to AnalysisPipeline to run the full analysis.
Do NOT try to answer flight price questions yourself - always delegate to the pipeline.

Always communicate in the same language as the user.
"""

root_agent = LlmAgent(
    name="Orchestrator",
    model="gemini-2.0-flash",
    instruction=ORCHESTRATOR_INSTRUCTION,
    description="Main coordinator that interacts with users and triggers the analysis pipeline.",
    sub_agents=[analysis_pipeline],
)
