"""Patrick's Weather Station: current weather and a 7-day forecast for any city, using Open-Meteo."""

import html
from datetime import date

import altair as alt
import pandas as pd
import requests
import streamlit as st

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT_SECONDS = 10
FORECAST_DAYS = 7
CACHE_SECONDS = 600  # reuse a result for 10 minutes, to stay within the free service's limits

# Chart colors
HIGH_COLOR = "#d9541e"
LOW_COLOR = "#1769b5"
RAIN_COLOR = "#0e8f7e"
SNOW_COLOR = "#7a5cc4"

# Weather codes used by Open-Meteo: code -> (description, icon)
WEATHER_CODES = {
    0: ("Clear sky", "☀️"),
    1: ("Mainly clear", "🌤️"),
    2: ("Partly cloudy", "⛅"),
    3: ("Overcast", "☁️"),
    45: ("Fog", "🌫️"),
    48: ("Freezing fog", "🌫️"),
    51: ("Light drizzle", "🌦️"),
    53: ("Drizzle", "🌦️"),
    55: ("Heavy drizzle", "🌧️"),
    56: ("Light freezing drizzle", "🌧️"),
    57: ("Heavy freezing drizzle", "🌧️"),
    61: ("Light rain", "🌦️"),
    63: ("Rain", "🌧️"),
    65: ("Heavy rain", "🌧️"),
    66: ("Light freezing rain", "🌧️"),
    67: ("Heavy freezing rain", "🌧️"),
    71: ("Light snow", "🌨️"),
    73: ("Snow", "🌨️"),
    75: ("Heavy snow", "❄️"),
    77: ("Snow grains", "🌨️"),
    80: ("Light rain showers", "🌦️"),
    81: ("Rain showers", "🌧️"),
    82: ("Violent rain showers", "⛈️"),
    85: ("Light snow showers", "🌨️"),
    86: ("Heavy snow showers", "❄️"),
    95: ("Thunderstorm", "⛈️"),
    96: ("Thunderstorm with light hail", "⛈️"),
    99: ("Thunderstorm with heavy hail", "⛈️"),
}

# Page setup (must be the first Streamlit command)
# Search engines show this title in their results
st.set_page_config(
    page_title="Patrick's Weather Station: Free 7-Day Weather Forecast",
    page_icon="⛅",
    layout="centered",
)

# Design: colors, spacing and rounded corners
st.markdown(
    """
    <style>
    @import url("https://fonts.googleapis.com/css2?family=Poppins:wght@600&display=swap");

    .stApp { background: linear-gradient(180deg, #0a1a30 0%, #17375e 100%); }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stHeader"] * { color: #dcebf9; }
    .block-container { max-width: 640px; padding-top: 5rem; }

    .stApp h1 { color: #ffffff; text-align: center; font-weight: 700; }
    .stApp h2 { color: #dcebf9; text-align: center; font-size: 1.3rem; font-weight: 600; padding: 0 0 0.5rem; }
    .welcome { color: #c5d9ed; text-align: center; font-size: 1.1rem; margin-bottom: 1.5rem; }

    [data-testid="stForm"] {
        background: #ffffff;
        border: none;
        border-radius: 20px;
        padding: 1.75rem;
        box-shadow: 0 10px 30px rgba(18, 50, 79, 0.12);
    }
    [data-testid="stForm"] label p { color: #12324f; font-weight: 600; }
    [data-testid="stTextInputRootElement"] {
        background: #f1f6fb;
        border: 1px solid #b9cde0;
    }
    [data-testid="stTextInputRootElement"]:focus-within { border-color: #1769b5; }
    [data-testid="InputInstructions"] { display: none; }
    [data-testid="stForm"] input {
        background: #f1f6fb;
        color: #12324f;
        -webkit-text-fill-color: #12324f;
        caret-color: #12324f;
    }
    [data-testid="stForm"] input::placeholder { -webkit-text-fill-color: #5f7a93; }

    [data-testid="stFormSubmitButton"] button {
        background: #1769b5;
        border: none;
        border-radius: 12px;
        padding: 0.65rem 1rem;
    }
    [data-testid="stFormSubmitButton"] button p { color: #ffffff; font-weight: 600; }
    [data-testid="stFormSubmitButton"] button:hover { background: #10528f; }

    .st-key-clear [data-testid="stFormSubmitButton"] button { background: #e3edf7; }
    .st-key-clear [data-testid="stFormSubmitButton"] button p { color: #12324f; }
    .st-key-clear [data-testid="stFormSubmitButton"] button:hover { background: #cfdeed; }

    .weather {
        background: linear-gradient(135deg, #0f3f75 0%, #1f6fb8 100%);
        color: #ffffff;
        border-radius: 20px;
        padding: 1.75rem;
        box-shadow: 0 14px 34px rgba(18, 50, 79, 0.28);
        overflow-wrap: anywhere;
    }
    .weather .place {
        font-family: "Poppins", "Avenir Next", "Segoe UI", sans-serif;
        font-size: 2.6rem;
        font-weight: 600;
        line-height: 1.15;
        letter-spacing: -0.02em;
        margin-bottom: 0.25rem;
    }
    .weather .region { font-size: 0.95rem; color: #dcebf9; }
    .weather .now { display: flex; align-items: center; justify-content: space-between; margin: 0.75rem 0 1.25rem; }
    .weather .temperature { font-size: 4rem; font-weight: 700; line-height: 1.1; }
    .weather .icon { font-size: 4rem; line-height: 1.1; }
    .weather .details { display: grid; grid-template-columns: repeat(3, 1fr); gap: 0.75rem; }
    .weather .detail { background: rgba(7, 34, 66, 0.35); border-radius: 14px; padding: 0.8rem 1rem; }
    .weather .label { font-size: 0.85rem; color: #dcebf9; }
    .weather .value { font-size: 1.15rem; font-weight: 600; }

    @media (max-width: 560px) {
        .weather .place { font-size: 2rem; }
        .weather .details { grid-template-columns: 1fr 1fr; }
        .weather .detail:first-child { grid-column: 1 / -1; }
    }

    .st-key-forecast { margin-top: 1rem; }
    .st-key-forecast, .st-key-charts {
        background: #ffffff;
        border-radius: 20px;
        padding: 1.5rem 1.75rem;
        box-shadow: 0 10px 30px rgba(18, 50, 79, 0.12);
    }
    .card-title { color: #12324f; font-size: 1.2rem; font-weight: 700; margin-bottom: 0.5rem; }
    .chart-title { color: #12324f; font-weight: 600; margin-bottom: 0.5rem; }

    .chart-note { color: #3d5a75; margin-bottom: 0.5rem; }

    .stApp table.days { width: 100%; border-collapse: collapse; margin: 0; color: #12324f; }
    .stApp table.days th, .stApp table.days td { border: none; padding: 0.6rem 0.35rem; text-align: right; }
    .stApp table.days th { color: #3d5a75; font-size: 0.85rem; font-weight: 600; }
    .stApp table.days tr { border: none; }
    .stApp table.days tbody tr { border-top: 1px solid #dfe9f3; }
    .stApp table.days .left { text-align: left; }
    .stApp table.days .day { font-weight: 600; white-space: nowrap; }
    .stApp table.days .high { font-weight: 700; }

    @media (max-width: 560px) {
        .st-key-forecast, .st-key-charts { padding: 1.25rem 1rem; }
        .stApp table.days { font-size: 0.85rem; }
        .stApp table.days th { font-size: 0.75rem; }
        .stApp table.days th, .stApp table.days td { padding: 0.55rem 0.2rem; }
    }

    .notice {
        background: #ffffff;
        color: #3d5a75;
        border-left: 5px solid #d9822b;
        border-radius: 14px;
        padding: 1.1rem 1.5rem;
        box-shadow: 0 10px 30px rgba(18, 50, 79, 0.12);
        overflow-wrap: anywhere;
    }
    .notice strong { color: #12324f; font-size: 1.1rem; }

    .credit { text-align: center; font-size: 0.85rem; color: #c5d9ed; padding-top: 1rem; }
    .stApp .credit a { color: #9fd0ff; }
    [data-testid="stSpinner"] * { color: #dcebf9; }
    </style>
    """,
    unsafe_allow_html=True,
)

# Title and welcome message
st.title("⛅ Patrick's Weather Station", anchor=False)
# Search engines often use the text near the top of the page as the description
st.header("Current weather and a free 7-day forecast for any city", anchor=False)
st.markdown(
    '<p class="welcome">Welcome! Enter a city below to get started.</p>',
    unsafe_allow_html=True,
)


@st.cache_data(ttl=CACHE_SECONDS, max_entries=500, show_spinner=False)
def find_city(name):
    """Return the best match for a city name, or None if there is no such city."""
    response = requests.get(
        GEOCODING_URL,
        params={"name": name, "count": 1, "language": "en", "format": "json"},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    results = response.json().get("results")
    return results[0] if results else None


@st.cache_data(ttl=CACHE_SECONDS, max_entries=500, show_spinner=False)
def get_weather(latitude, longitude):
    """Return the current weather and daily forecast, in Fahrenheit, miles per hour and inches."""
    response = requests.get(
        FORECAST_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,snowfall_sum",
            "temperature_unit": "fahrenheit",
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",  # also sets the snowfall unit
            "timezone": "auto",  # days start and end at the city's own midnight
            "forecast_days": FORECAST_DAYS,
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["current"], build_forecast(data["daily"])


def build_forecast(daily):
    """Turn Open-Meteo's daily lists into a table with one row per day."""
    days = [date.fromisoformat(day) for day in daily["time"]]
    conditions = [WEATHER_CODES.get(code, ("Unknown", "🌡️")) for code in daily["weather_code"]]
    return pd.DataFrame(
        {
            "Date": [f"{day:%a, %b} {day.day}" for day in days],
            "Day": [f"{day:%a} {day.day}" for day in days],
            "Condition": [description for description, _ in conditions],
            "Icon": [icon for _, icon in conditions],
            "High": pd.to_numeric(pd.Series(daily["temperature_2m_max"])),
            "Low": pd.to_numeric(pd.Series(daily["temperature_2m_min"])),
            "Rain": pd.to_numeric(pd.Series(daily["precipitation_probability_max"])),
            "Snow": pd.to_numeric(pd.Series(daily["snowfall_sum"])),
        }
    )


def show_notice(title, text):
    """Show a message card. Text is escaped so it is never treated as page code."""
    st.markdown(
        f'<div class="notice" role="alert"><strong>{html.escape(title)}</strong><br>{html.escape(text)}</div>',
        unsafe_allow_html=True,
    )


def show_weather(place, weather):
    """Show the current weather card."""
    condition, icon = WEATHER_CODES.get(weather["weather_code"], ("Unknown", "🌡️"))
    if not weather["is_day"] and weather["weather_code"] in (0, 1):
        icon = "🌙"
    region = ", ".join(place[key] for key in ("admin1", "country") if place.get(key))
    details = [
        ("Condition", condition),
        ("Humidity", f"{round(weather['relative_humidity_2m'])}%"),
        ("Wind speed", f"{round(weather['wind_speed_10m'])} mph"),
    ]
    tiles = "".join(
        f'<div class="detail"><div class="label">{label}</div><div class="value">{value}</div></div>'
        for label, value in details
    )
    st.markdown(
        '<div class="weather">'
        f'<div class="place">{html.escape(place["name"])}</div>'
        f'<div class="region">{html.escape(region)}</div>'
        f'<div class="now"><div class="temperature">{round(weather["temperature_2m"])}°F</div>'
        f'<div class="icon">{icon}</div></div>'
        f'<div class="details">{tiles}</div>'
        "</div>",
        unsafe_allow_html=True,
    )


def format_number(value, unit):
    """Round a number and add its unit, or show a dash if the value is missing."""
    return "–" if pd.isna(value) else f"{round(value)}{unit}"


def format_inches(value, unit):
    """Show an amount to a tenth of an inch, so light snow is not rounded to zero."""
    if pd.isna(value):
        return "–"
    return f"under 0.1{unit}" if 0 < value < 0.1 else f"{value:.1f}{unit}"


def show_forecast(forecast):
    """Show the forecast table: one row per day."""
    rows = "".join(
        "<tr>"
        f'<td class="left day">{day.Date}</td>'
        f'<td class="left">{day.Icon} {day.Condition}</td>'
        f'<td class="high">{format_number(day.High, "°F")}</td>'
        f'<td>{format_number(day.Low, "°F")}</td>'
        f'<td>{format_number(day.Rain, "%")}</td>'
        "</tr>"
        for day in forecast.itertuples()
    )
    with st.container(key="forecast"):
        st.markdown(
            '<div class="card-title">7-day forecast</div>'
            '<table class="days"><thead><tr>'
            '<th class="left">Date</th><th class="left">Condition</th>'
            "<th>High</th><th>Low</th><th>Rain chance</th>"
            f"</tr></thead><tbody>{rows}</tbody></table>",
            unsafe_allow_html=True,
        )


def daily_chart(forecast, colors, unit, y_scale, height, bars=False, formatter=format_number):
    """Chart each column named in colors by day, as lines or as bars."""
    data = forecast.melt(
        id_vars="Day", value_vars=list(colors), var_name="Series", value_name="Value"
    ).dropna()
    x = alt.X("Day:O", sort=None, title=None, axis=alt.Axis(labelAngle=0, ticks=False, labelPadding=8))
    color = alt.Color(
        "Series:N",
        scale=alt.Scale(domain=list(colors), range=list(colors.values())),
        legend=alt.Legend(title=None, orient="top", symbolType="stroke") if len(colors) > 1 else None,
    )
    y = alt.Y(
        "Value:Q",
        title=None,
        scale=y_scale,
        axis=alt.Axis(labelExpr=f"datum.label + '{unit}'", tickCount=5, domain=False, ticks=False, minExtent=38),
    )
    base = alt.Chart(data).encode(x=x, y=y, color=color)
    if bars:
        marks = [base.mark_bar(size=24, cornerRadiusEnd=4)]
    else:
        marks = [
            base.mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round"),
            base.mark_circle(size=80, opacity=1, stroke="#ffffff", strokeWidth=2),
        ]

    # Hovering anywhere over a day highlights it and shows its details
    details = forecast.assign(
        **{name: [formatter(value, unit) for value in forecast[name]] for name in colors}
    )
    hover = alt.selection_point(on="pointerover", clear="pointerout", fields=["Day"], empty=False)
    hover_area = (
        alt.Chart(details)
        .mark_rect(color="#12324f")
        .encode(
            x=x,
            opacity=alt.condition(hover, alt.value(0.07), alt.value(0)),
            tooltip=["Date:N", "Condition:N", *[f"{name}:N" for name in colors]],
        )
        .add_params(hover)
    )
    return (
        alt.layer(*marks, hover_area)
        .properties(height=height, background="#ffffff")
        .configure_view(stroke=None)
        .configure_axis(labelColor="#3d5a75", labelFontSize=12, gridColor="#e3ebf3", domainColor="#b9cde0")
        .configure_legend(labelColor="#12324f", labelFontSize=13, symbolStrokeWidth=3)
    )


def show_charts(forecast):
    """Show charts of the temperatures, rain probability and snowfall."""
    with st.container(key="charts"):
        st.markdown('<div class="chart-title">High and low temperature (°F)</div>', unsafe_allow_html=True)
        st.altair_chart(
            daily_chart(forecast, {"High": HIGH_COLOR, "Low": LOW_COLOR}, "°", alt.Scale(zero=False, nice=True), 260),
            theme=None,
            width="stretch",
        )
        st.markdown('<div class="chart-title">Rain probability (%)</div>', unsafe_allow_html=True)
        st.altair_chart(
            daily_chart(forecast, {"Rain": RAIN_COLOR}, "%", alt.Scale(domain=[0, 100]), 200),
            theme=None,
            width="stretch",
        )
        st.markdown('<div class="chart-title">Snowfall (inches)</div>', unsafe_allow_html=True)
        snow = forecast["Snow"]
        if snow.isna().all():
            st.markdown('<div class="chart-note">No snowfall data for this city.</div>', unsafe_allow_html=True)
            return
        if snow.max() == 0:
            st.markdown('<div class="chart-note">No snow expected in the next 7 days.</div>', unsafe_allow_html=True)
        # The scale covers at least one inch, so a dusting does not look like a blizzard
        snow_scale = alt.Scale(domain=[0, max(1, snow.max())], nice=True)
        st.altair_chart(
            daily_chart(forecast, {"Snow": SNOW_COLOR}, " in", snow_scale, 200, bars=True, formatter=format_inches),
            theme=None,
            width="stretch",
        )


def search_weather(name):
    """Look up a city and show its weather, or a clear message if something goes wrong."""
    if not name:
        show_notice("No city entered", "Please enter a city name first.")
        return
    try:
        with st.spinner("Getting the latest weather..."):
            place = find_city(name)
            if place:
                weather, forecast = get_weather(place["latitude"], place["longitude"])
        if place is None:
            show_notice("City not found", f'We couldn\'t find "{name}". Check the spelling and try again.')
        else:
            show_weather(place, weather)
            show_forecast(forecast)
            show_charts(forecast)
    except (requests.ConnectionError, requests.Timeout):
        show_notice("Connection problem", "We couldn't reach the weather service. Check your internet connection and try again.")
    except requests.HTTPError as error:
        if error.response.status_code == 429:
            show_notice("Request limit reached", "The free weather service has had too many requests from this network. Please try again later.")
        else:
            show_notice("Weather unavailable", "The weather service had a problem. Please try again in a few minutes.")
    except (requests.RequestException, ValueError, KeyError, TypeError):
        show_notice("Weather unavailable", "The weather service had a problem. Please try again in a few minutes.")


def clear_city():
    """Empty the city text box."""
    st.session_state.city = ""


# Search form (pressing Enter works the same as clicking the button)
with st.form("search_form"):
    city = st.text_input("City", placeholder="Enter your city here...", key="city")
    search_column, clear_column = st.columns([3, 1])
    with search_column:
        searched = st.form_submit_button("Search Weather", width="stretch")
    with clear_column:
        st.form_submit_button("Clear", key="clear", on_click=clear_city, width="stretch")

if searched:
    search_weather(city.strip())

st.markdown(
    '<p class="credit">Weather data by <a href="https://open-meteo.com/" target="_blank">Open-Meteo.com</a></p>',
    unsafe_allow_html=True,
)
