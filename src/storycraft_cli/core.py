"""
core — Narrative generation engine for storycraft-cli.

Takes parsed StoryData and formats it into narrative text in various
output styles: brief, detailed, and poetic.
"""

import re
from typing import Optional
from storycraft_cli.readers import StoryData, auto_read


# ──────────────────────────────────────────────
#  Format styles
# ──────────────────────────────────────────────

def format_brief(data: StoryData) -> str:
    """Generate a brief 1-3 line summary of the story."""
    parts = []

    if data.title:
        parts.append(f"# {data.title}")

    if data.source_type:
        parts.append(f"*Source: {data.source_type}*")

    parts.append("")

    if data.events:
        # Pick the most important events
        top = data.events[:3]
        parts.append("**Summary**")
        for e in top:
            parts.append(f"- {e}")

    if data.metrics:
        m_parts = []
        for k, v in data.metrics.items():
            if isinstance(v, (int, float)):
                m_parts.append(f"{k}: {v}")
            elif isinstance(v, list) and len(v) <= 5:
                m_parts.append(f"{k}: {', '.join(str(x) for x in v)}")
        if m_parts:
            parts.append("")
            parts.append("**Metrics**")
            for m in m_parts:
                parts.append(f"- {m}")

    if data.entities:
        parts.append("")
        parts.append(f"**Key actors**: {', '.join(data.entities[:8])}")

    return "\n".join(parts)


def format_detailed(data: StoryData) -> str:
    """Generate a detailed narrative account of the data."""
    parts = []

    parts.append(f"# {data.title}")
    parts.append(f"*Source type: {data.source_type}*")
    parts.append("")

    # ── Context ──
    parts.append("## Context")
    ctx_parts = []
    if data.meta:
        for k, v in data.meta.items():
            if isinstance(v, str) and len(v) < 80:
                ctx_parts.append(f"- **{k.replace('_', ' ').title()}**: {v}")
            elif isinstance(v, (int, float)):
                ctx_parts.append(f"- **{k.replace('_', ' ').title()}**: {v}")
    if ctx_parts:
        parts.extend(ctx_parts)
    else:
        parts.append("*No additional context available.*")
    parts.append("")

    # ── Characters / Entities ──
    if data.entities:
        parts.append("## Characters")
        for ent in data.entities[:15]:
            parts.append(f"- {ent}")
        parts.append("")

    # ── Story / Events ──
    if data.events:
        parts.append("## Narrative")
        for i, event in enumerate(data.events, 1):
            parts.append(f"### {i}. {event[:80]}")
            if len(event) > 80:
                parts.append(f"   {event[80:160]}")
    else:
        parts.append("*No events detected.*")
    parts.append("")

    # ── Metrics Summary ──
    if data.metrics:
        parts.append("## Key Metrics")
        for k, v in data.metrics.items():
            if isinstance(v, list) and len(v) > 5:
                parts.append(f"- **{k.replace('_', ' ').title()}**: {len(v)} items")
            else:
                parts.append(f"- **{k.replace('_', ' ').title()}**: {v}")

    return "\n".join(parts)


def format_poetic(data: StoryData) -> str:
    """Generate a poetic / creative narrative from the data."""
    lines = []

    # Title as a heading
    title = data.title or "An Untold Story"
    lines.append(f"# {title}")
    lines.append("")

    # Opening stanza
    entity_list = data.entities[:5]
    if entity_list:
        entity_phrase = ", ".join(entity_list)
        lines.append(f"In the realm of {data.source_type},")
        lines.append(f"where {entity_phrase} converge,")
    else:
        lines.append(f"In the realm of {data.source_type},")

    # Event stanzas
    if data.events:
        lines.append("a tale unfolds...")
        lines.append("")

        for i, event in enumerate(data.events[:8]):
            # Turn each event into a poetic line
            rendered = _render_poetic_event(event, i)
            lines.append(rendered)

    if len(data.events) > 8:
        lines.append("")
        lines.append(f"... and {len(data.events) - 8} more verses await.")
    lines.append("")

    # Closing
    if data.metrics:
        metric_items = []
        for k, v in data.metrics.items():
            if isinstance(v, (int, float)):
                metric_items.append(f"{k.replace('_', ' ')}: {v}")
        if metric_items:
            lines.append("*Measurements along the way:*")
            for m in metric_items[:5]:
                lines.append(f"  — {m}")

    lines.append("")
    lines.append("*— The End —*")

    return "\n".join(lines)


def _render_poetic_event(event: str, index: int) -> str:
    """Turn a plain event string into a poetic line."""
    # Capitalize first letter
    event = event.strip().capitalize()

    # Patterns for transformation
    patterns = [
        (r'\b(added|Add)\b', "Brought forth"),
        (r'\b(removed|Remove|Deleted|deleted)\b', "Vanquished"),
        (r'\b(changed|Changed|Modified|modified)\b', "Transformed"),
        (r'\b(fixed|Fixed|Repaired|repaired)\b', "Healed"),
        (r'\b(created|Created|Built|built)\b', "Conjured"),
        (r'\b(updated|Updated)\b', "Renewed"),
        (r'\b(merged|Merged)\b', "United"),
        (r'\b(refactored|Refactored)\b', "Reborn as"),
    ]

    for pattern, replacement in patterns:
        event = re.sub(pattern, replacement, event)

    return f"✨ {event}"


# ──────────────────────────────────────────────
#  Main generation entry point
# ──────────────────────────────────────────────

def generate_story(
    text: str,
    filename: str = "",
    fmt: str = "detailed",
    title: Optional[str] = None,
) -> str:
    """Generate a narrative story from input text.

    Args:
        text: The input data as a string.
        filename: Optional filename for format detection.
        fmt: Output format — "brief", "detailed", or "poetic".
        title: Optional override for the story title.

    Returns:
        The narrative story as a formatted string.
    """
    data = auto_read(text, filename)

    if title:
        data.title = title

    if fmt == "brief":
        return format_brief(data)
    elif fmt == "poetic":
        return format_poetic(data)
    else:
        return format_detailed(data)
