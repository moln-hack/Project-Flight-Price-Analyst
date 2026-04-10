"""
Streamlit app entry point for the Flight Price Analyst Agent.

Provides a chat interface that connects to the ADK orchestrator agent.
Displays flight analysis results including charts and recommendations.
"""

import asyncio
import glob
import os
import re

import streamlit as st
from dotenv import load_dotenv
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from agents.orchestrator import root_agent

load_dotenv()

APP_NAME = "flight_price_analyst"
CHART_DIR = os.path.join(os.path.dirname(__file__), "data")

AGENT_STAGE_LABELS = {
    "Orchestrator": "Understanding your request...",
    "CollectorAgent": "Collecting flight prices...",
    "AnalystAgent": "Analyzing price data...",
    "HypothesisAgent": "Forming recommendations...",
}

# --- Page config ---
st.set_page_config(page_title="Flight Price Analyst", page_icon="✈️", layout="wide")
st.title("✈️ Flight Price Analyst")
st.caption("Multi-agent system for real-time flight price analysis")

# --- Session state init ---
if "session_id" not in st.session_state:
    st.session_state.session_id = "session_0"
    st.session_state.user_id = "user_0"
    st.session_state.messages = []
    st.session_state.session_service = InMemorySessionService()
    asyncio.run(
        st.session_state.session_service.create_session(
            app_name=APP_NAME,
            user_id=st.session_state.user_id,
            session_id=st.session_state.session_id,
        )
    )
    st.session_state.runner = Runner(
        agent=root_agent,
        app_name=APP_NAME,
        session_service=st.session_state.session_service,
    )


def _clean_response(text: str) -> str:
    """Post-process LLM output for Streamlit display.

    1. Strip leading JSON blobs leaked from upstream agents.
    2. Strip backtick code formatting.
    3. Escape $ signs so Streamlit doesn't render them as LaTeX.
    """
    # Remove leading JSON blobs (e.g. {"status": ...} dumped by upstream agents)
    text = re.sub(r'^(\s*\{[^}]*\}\s*)+', '', text, flags=re.DOTALL)

    # Remove triple-backtick code blocks (```...```)
    text = re.sub(r'```\w*\n?', '', text)
    # Remove inline backtick wrapping (e.g. `90.72` → 90.72)
    text = re.sub(r'`([^`]+)`', r'\1', text)

    # Escape $ so Streamlit won't interpret as LaTeX math delimiters
    text = text.replace('$', '\\$')

    return text


def _get_chart_mtimes() -> dict[str, float]:
    """Return {path: mtime} for all chart HTML files."""
    return {p: os.path.getmtime(p) for p in glob.glob(os.path.join(CHART_DIR, "*.html"))}


async def get_agent_response(user_input: str, status_placeholder) -> dict:
    """Send user message to ADK agent and collect the final response + new charts."""
    content = types.Content(
        role="user",
        parts=[types.Part(text=user_input)],
    )

    charts_before = _get_chart_mtimes()

    # Collect text per-agent; only the last agent's text is the final answer
    last_author = None
    agent_texts = {}  # author -> list of text parts

    async for event in st.session_state.runner.run_async(
        user_id=st.session_state.user_id,
        session_id=st.session_state.session_id,
        new_message=content,
    ):
        author = getattr(event, "author", None)

        # Update progress status on agent transitions
        if author and author != last_author:
            label = AGENT_STAGE_LABELS.get(author, f"Running {author}...")
            status_placeholder.update(label=label)
            last_author = author

        # Collect text parts per agent
        if author and event.content and event.content.parts:
            for part in event.content.parts:
                if hasattr(part, "text") and part.text:
                    agent_texts.setdefault(author, []).append(part.text)

    # Use the last agent's text as the final response
    final_text = ""
    if last_author and last_author in agent_texts:
        final_text = "\n".join(agent_texts[last_author])

    # If Orchestrator responded without triggering the pipeline (e.g. asking clarification),
    # use its text directly
    if not final_text and "Orchestrator" in agent_texts:
        final_text = "\n".join(agent_texts["Orchestrator"])

    charts_after = _get_chart_mtimes()
    new_charts = sorted(
        p for p, mtime in charts_after.items()
        if p not in charts_before or mtime > charts_before[p]
    )

    return {
        "text": _clean_response(final_text) if final_text else "No response received.",
        "charts": new_charts,
    }


# --- Display chat history ---
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        charts = msg.get("charts", [])
        if charts:
            st.markdown("**Visual Analysis:** Price range by airline and average price trends by date.")
        for chart_path in charts:
            if os.path.exists(chart_path):
                with open(chart_path, "r") as f:
                    st.components.v1.html(f.read(), height=480)

# --- Chat input ---
if prompt := st.chat_input("Ask about flight prices (e.g., 'Flights from JFK to NRT next week')"):
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.status("Understanding your request...", expanded=False) as status:
            result = asyncio.run(get_agent_response(prompt, status))
            status.update(label="Analysis complete!", state="complete")
        st.markdown(result["text"])
        if result["charts"]:
            st.markdown("**Visual Analysis:** Price range by airline and average price trends by date.")
        for chart_path in result["charts"]:
            with open(chart_path, "r") as f:
                st.components.v1.html(f.read(), height=480)

    st.session_state.messages.append({
        "role": "assistant",
        "content": result["text"],
        "charts": result["charts"],
    })

# --- Sidebar ---
with st.sidebar:
    st.header("About")
    st.markdown(
        """
        This agent analyzes real-time flight prices using:
        - **Google Flights** via SerpApi (5-day window)

        **How to use:**
        1. Enter origin, destination, and travel date
        2. The agent collects prices across a 5-day window
        3. Performs statistical analysis (price, airline, date)
        4. Provides data-driven purchase recommendations
        """
    )
    st.divider()
    if st.button("Clear Chat"):
        st.session_state.messages = []
        st.rerun()
