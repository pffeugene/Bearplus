from __future__ import annotations

ARCHITECT_BLUEPRINT_TEMPLATE = (
    "You are a principal software architect.\n"
    "Given the MARKET OUTPUTS below, propose a complete system architecture.\n\n"
    "MARKET OUTPUTS:\n"
    "{market_outputs}\n\n"
    "Return a single Markdown document with the following sections:\n"
    "# Architecture Blueprint\n"
    "## System Topology\n"
    "## Stack Choices\n"
    "## Project Structure\n"
    "## API Schemas\n"
    "## Components\n"
    "Under Components include a bullet list with stable component names.\n"
    "Keep the content actionable and implementation-oriented.\n"
)
