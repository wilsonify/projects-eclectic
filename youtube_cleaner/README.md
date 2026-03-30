# youtube-cleaner

Clean and retrain your YouTube recommendation profile using browser automation. No Google Cloud account or API keys required.

## Quick Start

```bash
pip install -e .
youtube-cleaner setup
```

That's it. The `setup` command installs the Chromium browser automatically, opens a window for you to log in to YouTube, and saves your session locally.

## Commands

```bash
# Dismiss homepage recommendations
youtube-cleaner clean-feed --max-videos 50

# Delete watch and search history
youtube-cleaner clean-history

# Watch & like curated topics to improve recommendations
youtube-cleaner train-feed --topic "science lecture" --topic "documentary"

# Delete saved browser session
youtube-cleaner reset-session
```

### Optional: Subscription Audit (requires Google API)

```bash
pip install -e '.[api]'
youtube-cleaner audit --csv audit.csv
```

This requires a `credentials.json` from Google Cloud Console with YouTube Data API v3 enabled.

### Flags

| Flag | Description |
|------|-------------|
| `--dry-run` | Preview actions without executing |
| `--yes / -y` | Skip confirmation prompts |
| `--headless` | Run browser in headless mode |
| `--rate-limit` | Delay between actions in seconds (default: 1.5) |
| `--verbose / -v` | Enable debug logging |
| `--config FILE` | YAML config file (default: `youtube-cleaner.yml`) |

## Configuration

Create an optional `youtube-cleaner.yml`:

```yaml
profile:
  channel_handle: "@yourhandle"
  channel_url: "https://www.youtube.com/@yourhandle"

filters:
  max_subscribers: 200000
  inactive_days: 180
  quality_threshold: 0.35
  keywords:
    - prank
    - drama
    - reaction

training_topics:
  - science lecture
  - documentary
  - programming tutorial
```

## Project Structure

```
src/youtube_cleaner/
    __init__.py          # Package version (3.0.0)
    __main__.py          # python -m entrypoint
    constants.py         # Paths, URLs, defaults
    cli/                 # Typer CLI and commands
    browser/             # Playwright session, navigation, automation
    api/                 # YouTube Data API v3 (optional)
    scoring/             # Channel quality scoring
    cache/               # Persistent metadata and video caches
    config/              # YAML configuration loader
    analytics/           # Audit CSV and feed metrics
    models/              # Pydantic data models
    utils/               # Retry, rate limiting, logging, topics
```

## Requirements

- Python 3.11+
- playwright (auto-installed on first `setup`)
- typer, rich, pydantic, pyyaml
