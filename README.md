# storycraft-cli

**Transform any input into narrative stories.**

`storycraft` reads git logs, diffs, CSV data, JSON, or plain text and generates
narrative summaries that reveal the *story* behind the data. Three output styles
let you choose between a quick brief, a detailed report, or a poetic vignette.

## Installation

```bash
# Install from source (dev mode)
cd clis/storycraft-cli
pip install -e .

# Or install directly
pip install .
```

## Usage

### Git log → Story

```bash
# From a git repository
storycraft --git-log

# Or pipe it
git log | storycraft
```

Output (detailed format):
```
# Git History: 15 commit(s)
*Source type: git_log*

## Context
- **Commit Count**: 15
- **Authors**: Alice, Bob, Charlie

## Characters
- Alice
- Bob
- Charlie

## Narrative
### 1. Add user authentication module
### 2. Fix timeout bug in API client
### 3. Refactor data pipeline for performance
...

## Key Metrics
- **Commit Count**: 15
- **Authors**: 3 items
```

### Git diff → Story

```bash
git diff | storycraft --format brief
```

### CSV → Story

```bash
cat sales.csv | storycraft --title "Q4 Sales Journey"
```

### JSON → Story

```bash
cat data.json | storycraft --format poetic
```

### Plain text → Story

```bash
cat README.md | storycraft --format detailed
```

## Output Formats

| Format     | Description                              |
|------------|------------------------------------------|
| `brief`    | 1-3 line summary with key metrics        |
| `detailed` | Full narrative with context, characters, events, and metrics |
| `poetic`   | Creative, literary retelling of the data |

## Auto-Detection

`storycraft` automatically detects the input format:

- **Git log** — Detects `commit`, `Author:`, `Date:` patterns
- **Git diff** — Detects `diff --git` or `+++` patterns
- **CSV** — Uses `csv.Sniffer` to detect headers
- **JSON** — Detects `{`/`[` at start and tries JSON parse
- **Plain text** — Falls back to text analysis (sentence splitting, proper noun extraction)

## Example Screenshots

```
┌──────────────────────────────────────────────┐
│  # Q4 Sales Journey                          │
│  *Source type: csv*                          │
│                                              │
│  ## Context                                  │
│  - Headers: Region, Product, Revenue, Units  │
│  - Row Count: 120                            │
│                                              │
│  ## Characters                               │
│  - North America                             │
│  - Europe                                    │
│  - Asia Pacific                              │
│                                              │
│  ## Narrative                                │
│  ### 1. North America, Widget, 45000, 120    │
│  ### 2. Europe, Widget, 38000, 95            │
│  ...                                         │
│                                              │
│  ## Key Metrics                              │
│  - Row Count: 120                            │
└──────────────────────────────────────────────┘
```

## API

```python
from storycraft_cli.core import generate_story

with open("changelog.txt") as f:
    text = f.read()

# Generate a detailed story
story = generate_story(text, filename="changelog.txt", fmt="detailed")
print(story)

# Generate a poetic story
story = generate_story(text, fmt="poetic", title="The Changelog")
print(story)
```

## License

MIT
