"""
readers — Input format readers for storycraft-cli.

Supports reading and parsing:
- Git logs and diffs
- CSV data
- JSON data
- Plain text
- Generic text lines
"""

import csv
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional


# ──────────────────────────────────────────────
#  Data descriptor
# ──────────────────────────────────────────────

class StoryData:
    """Unified data structure produced by all readers.

    Attributes:
        source_type: Human-readable type name (e.g. 'git_log', 'csv', 'json').
        title: Automatically inferred title/headline.
        entities: List of named entities/people/actors found.
        events: List of events/actions in chronological/read order.
        metrics: Key-value pairs of important measurements.
        raw_lines: Original input lines.
        meta: Additional metadata dict.
    """

    def __init__(self, source_type: str = "text"):
        self.source_type = source_type
        self.title = ""
        self.entities: list[str] = []
        self.events: list[str] = []
        self.metrics: dict[str, Any] = {}
        self.raw_lines: list[str] = []
        self.meta: dict[str, Any] = {}

    @property
    def is_empty(self) -> bool:
        return not self.raw_lines and not self.events


# ──────────────────────────────────────────────
#  Git log reader
# ──────────────────────────────────────────────

def parse_git_log(text: str) -> StoryData:
    """Parse a 'git log' output into a StoryData.

    Handles standard git log format with commit, Author, Date, and message.
    """
    data = StoryData("git_log")
    data.raw_lines = text.splitlines()

    current_commit = {}
    commits = []

    for line in data.raw_lines:
        if line.startswith("commit "):
            if current_commit:
                commits.append(current_commit)
            current_commit = {"hash": line[7:].strip(), "message": ""}
        elif line.startswith("Author:"):
            current_commit["author"] = line[8:].strip()
            name = line[8:].split("<")[0].strip()
            if name and name not in data.entities:
                data.entities.append(name)
        elif line.startswith("Date:"):
            current_commit["date"] = line[5:].strip()
        elif line.startswith("    "):
            msg = line.strip()
            if msg:
                if current_commit.get("message"):
                    current_commit["message"] += "\n" + msg
                else:
                    current_commit["message"] = msg

    if current_commit:
        commits.append(current_commit)

    for c in commits:
        msg = c.get("message", "")
        # Use the first line of the commit message as the event
        first_line = msg.split("\n")[0].strip() if msg else "(no message)"
        data.events.append(first_line)

    data.meta["commit_count"] = len(commits)
    data.meta["authors"] = list(
        set(c.get("author", "unknown") for c in commits)
    )

    if commits:
        data.title = f"Git History: {len(commits)} commit(s)"
        # Try to find the latest commit message as title
        latest_msg = commits[0].get("message", "")
        if latest_msg:
            first_line = latest_msg.split("\n")[0].strip()
            if len(first_line) < 80:
                data.title = first_line

    return data


def parse_git_diff(text: str) -> StoryData:
    """Parse a 'git diff' output into a StoryData.

    Extracts files changed, insertions, deletions, and hunks.
    """
    data = StoryData("git_diff")
    data.raw_lines = text.splitlines()

    files_changed: list[str] = []
    total_additions = 0
    total_deletions = 0
    hunks: list[str] = []

    diff_file_re = re.compile(r'^\+\+\+\s+(?:b/)?(.+)$')
    hunk_re = re.compile(r'^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@\s*(.*)$')
    addition_re = re.compile(r'^\+[^+]')
    deletion_re = re.compile(r'^-[^-]')

    current_file = ""
    for line in data.raw_lines:
        m = diff_file_re.match(line)
        if m:
            current_file = m.group(1)
            if current_file not in files_changed:
                files_changed.append(current_file)
        m = hunk_re.match(line)
        if m:
            hunk_desc = m.group(2).strip() or f"line {m.group(1)}"
            hunks.append(f"Changed {current_file}: {hunk_desc}")
            data.events.append(f"Modified {current_file}: {hunk_desc}")
        if addition_re.match(line):
            total_additions += 1
        if deletion_re.match(line):
            total_deletions += 1

    data.meta["files_changed"] = files_changed
    data.meta["additions"] = total_additions
    data.meta["deletions"] = total_deletions
    data.meta["net_changes"] = total_additions - total_deletions
    data.entities = files_changed[:10]

    data.title = f"Diff: {len(files_changed)} file(s) changed"
    return data


# ──────────────────────────────────────────────
#  CSV reader
# ──────────────────────────────────────────────

def parse_csv(text: str) -> StoryData:
    """Parse CSV text into a StoryData."""
    data = StoryData("csv")
    data.raw_lines = text.splitlines()

    reader = csv.reader(io.StringIO(text))
    rows = list(reader)

    if not rows:
        return data

    headers = rows[0]
    data.meta["headers"] = headers
    data.meta["row_count"] = len(rows) - 1
    data.title = f"CSV Data: {len(headers)} columns, {len(rows) - 1} rows"

    # Build events from data rows
    for row in rows[1:11]:  # first 10 rows
        if row:
            summary = ", ".join(
                f"{h}: {v}" for h, v in zip(headers, row) if v.strip()
            )
            data.events.append(summary)

    if len(rows) > 11:
        data.events.append(f"... and {len(rows) - 11} more rows")

    # Extract entities from first column
    data.entities = [r[0].strip() for r in rows[1:] if r and r[0].strip()]
    # De-duplicate preserving order
    seen = set()
    data.entities = [e for e in data.entities if not (e in seen or seen.add(e))]

    return data


# ──────────────────────────────────────────────
#  JSON reader
# ──────────────────────────────────────────────

def parse_json(text: str) -> StoryData:
    """Parse JSON text into a StoryData.

    Handles both objects and arrays. Flattens nested structures.
    """
    data = StoryData("json")
    data.raw_lines = text.splitlines()

    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as e:
        data.title = "Invalid JSON"
        data.events.append(f"JSON parse error: {e}")
        return data

    data.meta["json_type"] = type(parsed).__name__

    if isinstance(parsed, dict):
        keys = list(parsed.keys())
        data.meta["keys"] = keys
        data.title = f"JSON Object: {len(keys)} keys"
        data.meta["top_keys"] = keys[:15]
        for k in keys[:20]:
            v = parsed[k]
            v_str = str(v)[:60] if not isinstance(v, (dict, list)) else f"({type(v).__name__})"
            data.events.append(f"{k}: {v_str}")
        # Extract string values as entities
        data.entities = [
            str(parsed[k]) for k in keys
            if isinstance(parsed.get(k), str) and len(parsed[k]) < 50
        ][:10]
    elif isinstance(parsed, list):
        data.meta["item_count"] = len(parsed)
        data.title = f"JSON Array: {len(parsed)} items"
        for i, item in enumerate(parsed[:15]):
            item_str = str(item)[:80] if not isinstance(item, (dict, list)) else json.dumps(item)[:80]
            data.events.append(f"[{i}]: {item_str}")
        if len(parsed) > 15:
            data.events.append(f"... and {len(parsed) - 15} more items")
    else:
        data.title = f"JSON {type(parsed).__name__}: {str(parsed)[:60]}"

    return data


# ──────────────────────────────────────────────
#  Plain text reader
# ──────────────────────────────────────────────

def parse_text(text: str) -> StoryData:
    """Parse plain text into a StoryData.

    Extracts sentences, detects entities (proper nouns), and
    identifies what seems like an 'event' (action-oriented sentences).
    """
    data = StoryData("text")
    data.raw_lines = text.splitlines()
    data.title = "Text Analysis"

    # Split into sentences (simple regex)
    sentences = re.split(r'(?<=[.!?])\s+', text)
    sentences = [s.strip() for s in sentences if len(s.strip()) > 10]

    data.meta["sentence_count"] = len(sentences)
    data.meta["line_count"] = len(data.raw_lines)

    # Extract entities: proper nouns (capitalized words not at start of sentence)
    proper_noun_re = re.compile(r'(?<!\A)(?<!\.\s)[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*')
    entities = proper_noun_re.findall(text)
    seen = set()
    data.entities = [e for e in entities if not (e in seen or seen.add(e))][:20]

    # Events: first few sentences or action-oriented ones
    action_re = re.compile(
        r'\b(added|removed|changed|fixed|created|updated|deleted|'
        r'improved|refactored|moved|renamed|merged|split|built|'
        r'implemented|launched|started|finished|completed|closed|'
        r'opened|introduced|resolved|released|deployed)\b',
        re.IGNORECASE,
    )
    action_sentences = [s for s in sentences if action_re.search(s)]
    events = action_sentences or sentences

    for s in events[:15]:
        # Truncate long sentences
        data.events.append(s[:120].rstrip(".") + "." if len(s) > 120 else s)

    if len(events) > 15:
        data.events.append(f"... and {len(events) - 15} more {'action sentences' if action_sentences else 'sentences'}")

    # Try to infer a title from the first sentence or heading
    first = data.raw_lines[0] if data.raw_lines else ""
    if first and len(first) < 80:
        data.title = first.strip("#* \t")
    elif data.events:
        data.title = data.events[0][:60] + ("..." if len(data.events[0]) > 60 else "")

    return data


# ──────────────────────────────────────────────
#  Git log/diff subprocess helpers
# ──────────────────────────────────────────────

def read_git_log_from_repo(repo_path: str, max_count: int = 30) -> Optional[str]:
    """Run `git log` in the given repo and return the output."""
    try:
        result = subprocess.run(
            ["git", "log", f"--max-count={max_count}"],
            capture_output=True,
            text=True,
            cwd=repo_path,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


def read_git_diff_from_repo(repo_path: str, max_files: int = 20) -> Optional[str]:
    """Run `git diff HEAD~{max_files}` in the given repo."""
    try:
        result = subprocess.run(
            ["git", "diff", f"HEAD~{max_files}", "--stat"],
            capture_output=True,
            text=True,
            cwd=repo_path,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        # Try unstaged diff
        result = subprocess.run(
            ["git", "diff", "--stat"],
            capture_output=True,
            text=True,
            cwd=repo_path,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout
        return None
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return None


# ──────────────────────────────────────────────
#  Auto-detect reader
# ──────────────────────────────────────────────

def auto_read(text: str, filename: str = "") -> StoryData:
    """Auto-detect the input format and parse accordingly."""
    ext = Path(filename).suffix.lower() if filename else ""

    if ext == ".csv":
        return parse_csv(text)
    elif ext == ".json":
        return parse_json(text)
    elif "commit" in text[:200] and "Author:" in text[:500] and "Date:" in text[:500]:
        return parse_git_log(text)
    elif text.startswith("diff --git") or "+++" in text[:200]:
        return parse_git_diff(text)
    elif ext in (".txt", ".md", ".rst"):
        return parse_text(text)
    else:
        # Try to detect JSON even without .json extension
        stripped = text.strip()
        if stripped.startswith("{") or stripped.startswith("["):
            try:
                json.loads(stripped)
                return parse_json(text)
            except json.JSONDecodeError:
                pass
        # Try CSV
        try:
            sniffer = csv.Sniffer()
            if sniffer.has_header(text[:1024]):
                return parse_csv(text)
        except Exception:
            pass
        return parse_text(text)
