import os
import re
import json
import sys
import glob
import urllib.request
from datetime import datetime, timezone, timedelta

VAULT_PATH = os.environ.get("VAULT_PATH", ".")
PROJECTS_DIR = os.environ.get("PROJECTS_DIR", "Projects")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TZ_OFFSET = int(os.environ.get("TZ_OFFSET", "0"))
DRY_RUN = "--dry-run" in sys.argv

LOCAL_TZ = timezone(timedelta(hours=TZ_OFFSET))

COMPLETE_STATUSES = {"completed", "—", "-", ""}

LABEL_SUFFIXES = {
    "PARTIAL": " — v1 done, further versions pending",
}


def discover_projects(vault_path, projects_dir):
    """Auto-discover projects by scanning for _WORKLOG.md files one level deep."""
    pattern = os.path.join(vault_path, projects_dir, "*", "_WORKLOG.md")
    discovered = {}
    for path in sorted(glob.glob(pattern)):
        project_name = os.path.basename(os.path.dirname(path))
        discovered[project_name] = path
    return discovered


def read_file(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return None


def is_complete(status):
    return status.strip().lower() in COMPLETE_STATUSES


def classify_status(status):
    s = status.strip().lower()
    if s == "in progress":
        return "🔴", "IN PROGRESS"
    if s == "on hold":
        return "🟡", "ON HOLD"
    if "completed" in s:
        return "⚠️", "PARTIAL"
    return "⚪", status.strip().upper()


def parse_last_session(content):
    """Return (status, checkpoint, open_tasks) from the LAST SESSION block."""
    content = re.sub(r"<!--.*?-->", "", content, flags=re.DOTALL)

    match = re.search(
        r"## LAST SESSION:.*?\n\n?(.*?)(?=\n---|\Z)",
        content,
        re.DOTALL,
    )
    if not match:
        return None, "", []

    block = match.group(1)

    status_match = re.search(r"\*\*Status:\*\*\s*(.+?)(?:\n|\Z)", block)
    status = status_match.group(1).strip() if status_match else ""

    checkpoint_match = re.search(
        r"\*\*Checkpoint:\*\*\s*(.+?)(?=\n\*\*|\n\n|\Z)",
        block,
        re.DOTALL,
    )
    checkpoint = ""
    if checkpoint_match:
        checkpoint = re.sub(r"\s+", " ", checkpoint_match.group(1)).strip()

    tasks = re.findall(r"^- \[ \] (.+)", block, re.MULTILINE)

    return status, checkpoint, tasks


def build_message(today, groups):
    total_projects = sum(len(v) for v in groups.values())
    total_tasks = sum(len(t) for items in groups.values() for _, _, t, _ in items)

    lines = [f"<b>📋 WORKLOG RECAP — {today}</b>", ""]

    idx = 1
    for label, items in groups.items():
        if not items:
            continue
        emoji = items[0][3]
        suffix = LABEL_SUFFIXES.get(label, "")
        lines.append(f"<b>{emoji} {label} ({len(items)}){suffix}</b>")
        lines.append("")
        for project, checkpoint, tasks, _ in items:
            lines.append(f"{idx}. <b>{project}</b>")
            if checkpoint:
                lines.append(f"   Checkpoint: {checkpoint}")
            for task in tasks:
                lines.append(f"   • {task}")
            lines.append("")
            idx += 1

    lines.append("---")
    lines.append(f"{total_projects} project(s) incomplete · {total_tasks} task(s) outstanding")

    return "\n".join(lines)


def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = json.dumps({
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": "HTML",
    }).encode("utf-8")
    req = urllib.request.Request(
        url, data=payload, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main():
    today = datetime.now(LOCAL_TZ).strftime("%Y-%m-%d")

    projects = discover_projects(VAULT_PATH, PROJECTS_DIR)
    if not projects:
        print(f"No _WORKLOG.md files found under {VAULT_PATH}/{PROJECTS_DIR}/*/", file=sys.stderr)
        sys.exit(0)

    groups = {"IN PROGRESS": [], "ON HOLD": [], "PARTIAL": [], "OTHER": []}

    for project, path in projects.items():
        content = read_file(path)
        if not content:
            print(f"WARN: cannot read {path}", file=sys.stderr)
            continue

        status, checkpoint, tasks = parse_last_session(content)
        if status is None or is_complete(status):
            continue

        emoji, label = classify_status(status)
        bucket = label if label in groups else "OTHER"
        groups[bucket].append((project, checkpoint, tasks, emoji))

    groups = {k: v for k, v in groups.items() if v}

    if not groups:
        print("All projects completed. No message sent.")
        return

    message = build_message(today, groups)

    if DRY_RUN:
        print(message)
        return

    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        print("ERROR: TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID must be set.", file=sys.stderr)
        sys.exit(1)

    result = send_telegram(message)
    if result.get("ok"):
        print(f"Sent successfully at {datetime.now(LOCAL_TZ).isoformat()}")
    else:
        print(f"ERROR sending: {result}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
