"""
Visualization tool for generating flight price charts.

Generates a Plotly subplot (1x2 grid) saved as HTML for Streamlit display.
"""

import json
import os

# Chart output directory
CHART_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


def create_price_chart(
    airline_prices_json: str,
    dates_json: str,
) -> dict:
    """Create a 1x2 dashboard chart from flight analysis data.

    Args:
        airline_prices_json (str): JSON dict of airline -> price list across all dates.
            Example: {"Spirit": [80, 85, 90], "Delta": [120, 130]}
        dates_json (str): JSON list of objects with "date" and "avg_price".
            Example: [{"date": "2026-05-07", "avg_price": 95.2}, ...]

    Returns:
        dict: Status and path to the generated chart file.
    """
    try:
        from plotly.subplots import make_subplots
        import plotly.graph_objects as go
    except ImportError:
        return {"status": "error", "error": "plotly is not installed"}

    try:
        airline_prices = json.loads(airline_prices_json)
        dates_data = json.loads(dates_json)
    except (json.JSONDecodeError, TypeError) as e:
        return {"status": "error", "error": f"Invalid JSON input: {e}"}

    os.makedirs(CHART_DIR, exist_ok=True)

    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=(
            "Price Range by Airline",
            "Avg Price by Date",
        ),
        horizontal_spacing=0.12,
    )

    colors = ["#4C78A8", "#F58518", "#E45756", "#72B7B2", "#54A24B", "#EECA3B"]

    # (1,1) Airline price range: vertical line (min→max) + mean marker
    for i, (airline, prices) in enumerate(airline_prices.items()):
        p_min = min(prices)
        p_max = max(prices)
        p_mean = sum(prices) / len(prices)
        color = colors[i % len(colors)]

        # Vertical range line (min to max)
        fig.add_trace(
            go.Scatter(
                x=[airline, airline], y=[p_min, p_max],
                mode="lines",
                line=dict(color=color, width=3),
                showlegend=False,
                hoverinfo="skip",
            ),
            row=1, col=1,
        )
        # Min marker (bottom)
        fig.add_trace(
            go.Scatter(
                x=[airline], y=[p_min],
                mode="markers",
                marker=dict(color=color, size=10, symbol="line-ew-open", line=dict(width=2)),
                showlegend=False,
                hovertemplate=f"{airline} Min: ${p_min:.0f}<extra></extra>",
            ),
            row=1, col=1,
        )
        # Max marker (top)
        fig.add_trace(
            go.Scatter(
                x=[airline], y=[p_max],
                mode="markers",
                marker=dict(color=color, size=10, symbol="line-ew-open", line=dict(width=2)),
                showlegend=False,
                hovertemplate=f"{airline} Max: ${p_max:.0f}<extra></extra>",
            ),
            row=1, col=1,
        )
        # Mean marker (diamond)
        fig.add_trace(
            go.Scatter(
                x=[airline], y=[p_mean],
                mode="markers",
                marker=dict(color=color, size=12, symbol="diamond"),
                showlegend=False,
                hovertemplate=f"{airline} Avg: ${p_mean:.0f}<extra></extra>",
            ),
            row=1, col=1,
        )

    fig.update_xaxes(type="category", row=1, col=1)
    fig.update_yaxes(title_text="Price (USD)", row=1, col=1)

    # (1,2) Line chart — dates
    dates = [d["date"] for d in dates_data]
    date_prices = [d["avg_price"] for d in dates_data]
    fig.add_trace(
        go.Scatter(
            x=dates, y=date_prices,
            mode="lines+markers+text",
            line=dict(color="#4C78A8", width=2),
            marker=dict(size=8),
            text=[f"${p:.0f}" for p in date_prices],
            textposition="top center",
        ),
        row=1, col=2,
    )
    fig.update_xaxes(type="category", row=1, col=2)
    fig.update_yaxes(title_text="Avg Price (USD)", row=1, col=2)

    fig.update_layout(
        height=420,
        showlegend=False,
        template="plotly_white",
        margin=dict(t=60, b=40, l=60, r=60),
        # Decorative border
        paper_bgcolor="white",
        shapes=[
            dict(
                type="rect",
                xref="paper", yref="paper",
                x0=0, y0=0, x1=1, y1=1,
                line=dict(color="#4C78A8", width=2),
            )
        ],
    )

    chart_path = os.path.join(CHART_DIR, "dashboard.html")
    fig.write_html(chart_path)

    return {
        "status": "success",
        "chart_path": chart_path,
    }
