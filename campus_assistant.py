"""Gemini-powered generative assistant for CampusMate AI.

Shows useful, sanitized API diagnostics in the Streamlit chat so configuration,
permission, model, and network errors can be distinguished.
"""
import json
import os
import re

import streamlit as st


def _get_api_key():
    """Read the Gemini key from Streamlit secrets or the environment."""
    key = None
    try:
        key = st.secrets.get("GEMINI_API_KEY")
    except Exception:
        # Streamlit secrets may be unavailable when running outside Streamlit.
        pass

    key = key or os.getenv("GEMINI_API_KEY")
    return str(key).strip() if key else ""


def _safe_error_text(error, api_key=""):
    """Return a short diagnostic without exposing credentials."""
    message = str(error).strip() or repr(error)

    if api_key:
        message = message.replace(api_key, "[API KEY HIDDEN]")

    # Avoid accidentally displaying common credential-like strings.
    message = re.sub(
        r"AIza[0-9A-Za-z_-]{20,}",
        "[API KEY HIDDEN]",
        message,
    )
    message = " ".join(message.split())
    return message[:700]


def generate_campus_response(question, locations, events, chat_history=None):
    """Generate an answer grounded in the app's current campus data."""
    api_key = _get_api_key()

    if not api_key:
        return (
            "Gemini API key is missing. Add GEMINI_API_KEY to "
            ".streamlit/secrets.toml, save the file, and restart Streamlit."
        )

    try:
        from google import genai
        from google.genai.errors import APIError

        client = genai.Client(api_key=api_key)

        # Keep context compact and grounded in records currently loaded by the app.
        location_context = [
            {
                "name": x.get("name"),
                "category": x.get("category"),
                "latitude": x.get("latitude"),
                "longitude": x.get("longitude"),
            }
            for x in (locations or [])[:450]
        ]
        event_context = [
            {
                "title": x.get("title"),
                "location": x.get("location"),
                "date": x.get("event_date", x.get("date")),
                "time": x.get("event_time", x.get("time")),
                "description": x.get("description", ""),
            }
            for x in (events or [])[:100]
        ]
        recent_history = (chat_history or [])[-8:]

        prompt = f"""
You are CampusMate AI, a friendly generative campus assistant for the IIT Madras-focused
CampusMate student project. Answer clearly and naturally. Use the supplied records as
the source of truth for named campus places and listed events. Never invent campus
facilities, event dates, opening hours, phone numbers, routes or official policies.
If information is missing, say it is not available in CampusMate's current data and
suggest checking with campus authorities. For navigation, direct users to the app's
IIT Madras Real Map or Campus Directory route feature. Do not claim live GPS tracking.
Do not claim the location dataset is an official IIT Madras database.

CAMPUS LOCATION RECORDS (JSON):
{json.dumps(location_context, ensure_ascii=False)}

CURRENT EVENT RECORDS (JSON):
{json.dumps(event_context, ensure_ascii=False)}

RECENT CONVERSATION (JSON):
{json.dumps(recent_history, ensure_ascii=False)}

USER QUESTION:
{question}
"""

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt,
        )
        answer = getattr(response, "text", None)
        return (
            answer.strip()
            if answer and answer.strip()
            else "Gemini returned an empty response. Please try asking in a different way."
        )

    except ImportError:
        return (
            "The Gemini SDK is not available in this Python environment. "
            "Run: python -m pip install --upgrade google-genai"
        )

    except APIError as error:
        # Google's API errors commonly include an HTTP status and useful message.
        status_code = getattr(error, "code", None)
        status_name = getattr(error, "status", None)
        details = _safe_error_text(
            getattr(error, "message", None) or error,
            api_key,
        )

        if status_code == 400:
            hint = "Check the API request and model name."
        elif status_code == 401:
            hint = "The API key was rejected. Check that it is correct and active."
        elif status_code == 403:
            hint = "The key/project may not have permission to use this API."
        elif status_code == 404:
            hint = "The requested Gemini model or API endpoint was not found."
        elif status_code == 429:
            hint = "The API quota or rate limit may have been reached."
        elif status_code and status_code >= 500:
            hint = "Google's AI service may be temporarily unavailable."
        else:
            hint = "Check the API key, API access, model availability, and quota."

        return (
            f"Gemini API error (HTTP {status_code or 'unknown'}"
            f"{', ' + str(status_name) if status_name else ''}). "
            f"{hint}\n\nDetails: {details}"
        )

    except Exception as error:
        details = _safe_error_text(error, api_key)
        error_type = type(error).__name__

        if "timeout" in error_type.lower():
            hint = "The request timed out. Check your internet connection and try again."
        elif "connect" in error_type.lower() or "network" in error_type.lower():
            hint = "Could not reach Google's API. Check your internet connection, VPN, or firewall."
        else:
            hint = "The diagnostic below may identify the configuration or connection problem."

        return f"Gemini connection error ({error_type}). {hint}\n\nDetails: {details}"
