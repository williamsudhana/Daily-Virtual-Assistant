# WORKLOG Telegram Digest

A zero-dependency GitHub Actions bot that reads your project `_WORKLOG.md` files and sends a daily Telegram summary of all incomplete projects.

**No server required.** Runs entirely on GitHub Actions. Uses only Python 3 stdlib.

---

## What It Looks Like

```
📋 WORKLOG RECAP — 2026-05-04

🔴 IN PROGRESS (2)

1. ExampleProject
   Checkpoint: API integration complete, wiring up data pipeline next
   • Build data pipeline from API response to database
   • Write integration tests for auth flow

🟡 ON HOLD (1)

2. AnotherProject
   Checkpoint: Blocked on third-party API access approval

---
2 project(s) incomplete · 3 task(s) outstanding
```

If all projects are marked `Completed`, no message is sent — no spam.

---

## Setup

### Step 1 — Fork this repository

Fork this repo to your own GitHub account.

### Step 2 — Create a Telegram Bot

1. Open Telegram and message `@BotFather`
2. Send `/newbot` and follow the prompts
3. Copy the **Bot Token** (format: `1234567890:AAxxxxxxx`)

**Get your Chat ID:**
1. Send any message to your bot
2. Visit `https://api.telegram.org/bot{YOUR_TOKEN}/getUpdates`
3. Find `"chat":{"id": XXXXXXX}` — that number is your Chat ID
4. For a Telegram channel: add the bot as admin; ID format is `-100xxxxxxx`

### Step 3 — Add GitHub Secrets

In your forked repo: **Settings → Secrets and variables → Actions → New repository secret**

| Secret | Value |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Bot token from BotFather |
| `TELEGRAM_CHAT_ID` | Your chat or channel ID |

### Step 4 — Add your projects

Create a folder per project under `Projects/`, each containing a `_WORKLOG.md`:

```
Projects/
  MyWebApp/
    _WORKLOG.md
  SideProject/
    _WORKLOG.md
```

The script auto-discovers all `_WORKLOG.md` files — no config needed.

### Step 5 — Configure the schedule *(optional)*

Edit `.github/workflows/worklog-digest.yml`:
- Change the `cron:` line to your preferred UTC send time
- Change `TZ_OFFSET:` to match your UTC offset (only affects the date label in the message)

Timezone examples are in the workflow file comments.

### Step 6 — Test it

Go to **Actions → WORKLOG Daily Digest → Run workflow** to trigger manually and confirm a message arrives.

---

## WORKLOG File Format

Every `_WORKLOG.md` must contain a `## LAST SESSION:` block:

```markdown
## LAST SESSION: YYYY-MM-DD

**Checkpoint:** One or two sentences describing where you left off.
**Status:** In Progress | On Hold | Completed | Completed (v1)
**Outstanding:**
- [ ] Task 1
- [ ] Task 2
```

See `Projects/ExampleProject/_WORKLOG.md` for a full working example including the copy-paste template.

### Status values and digest appearance

| Status | Digest label | Behavior |
|---|---|---|
| `In Progress` | 🔴 IN PROGRESS | Shown |
| `On Hold` | 🟡 ON HOLD | Shown |
| `Completed (v1)` *(or any variant containing "completed")* | ⚠️ PARTIAL | Shown |
| `Completed` or `—` | — | **Skipped** |

Only the `## LAST SESSION:` block is parsed — older session entries are ignored.

---

## Configuration Reference

All configuration is via environment variables in the workflow file.

| Variable | Default | Description |
|---|---|---|
| `PROJECTS_DIR` | `Projects` | Subfolder containing your project folders |
| `TZ_OFFSET` | `0` | UTC offset (integer) for the date label in the message |
| `TELEGRAM_BOT_TOKEN` | *(required secret)* | Telegram bot token |
| `TELEGRAM_CHAT_ID` | *(required secret)* | Telegram chat or channel ID |

`VAULT_PATH` is set automatically to `${{ github.workspace }}` in CI — no need to change it.

---

## Local Dry Run

Test without sending to Telegram:

```bash
VAULT_PATH=/path/to/this/repo TZ_OFFSET=7 \
  python3 .github/scripts/worklog_digest.py --dry-run
```

Output is printed to stdout instead of sent to Telegram.

---

## Using with an Existing Notes Repo

If you already have a notes/vault repository, you don't need to fork this repo. Just copy two files into your existing repo:

1. `.github/scripts/worklog_digest.py`
2. `.github/workflows/worklog-digest.yml`

Then add the two GitHub Secrets. The script will scan `Projects/*/_WORKLOG.md` relative to the repo root (or set `PROJECTS_DIR` to match your folder structure).

---

## How It Works

1. GitHub Actions triggers on cron schedule (or manual dispatch)
2. Script scans `Projects/*/_WORKLOG.md` via glob — no hardcoded project list
3. For each file, parses the `## LAST SESSION:` block
4. Skips projects with `Completed` or `—` status
5. Groups remaining projects by status, builds an HTML Telegram message
6. Sends via Telegram Bot API — or exits silently if nothing is incomplete
