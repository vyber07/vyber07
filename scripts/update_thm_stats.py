#!/usr/bin/env python3
"""Update TryHackMe stats in README.md between THM markers.

Fetches the public TryHackMe profile for Vyber07. If the fetch or parse
fails (bot protection, API change), exits 0 without touching README so
the last known numbers stay in place.
"""
import json
import re
import sys
import urllib.request

USERNAME = "Vyber07"
ENDPOINTS = [
    f"https://tryhackme.com/api/v2/public-profile?username={USERNAME}",
    f"https://tryhackme.com/api/user/rank/{USERNAME}",
    f"https://tryhackme.com/api/v2/users/{USERNAME}",
]
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept": "application/json",
}


def fetch():
    # Single endpoint, one retry after a pause: TryHackMe rate-limits
    # shared CI IPs (HTTP 429 seen 2026-12-11), so keep requests minimal.
    import time

    for attempt in range(2):
        try:
            req = urllib.request.Request(ENDPOINTS[0], headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            if isinstance(data, dict) and data:
                return data
        except Exception as exc:  # noqa: BLE001 - keep old numbers on any failure
            print(f"fetch attempt {attempt + 1} failed: {exc}", file=sys.stderr)
            if attempt == 0:
                time.sleep(45)
    return None


def find(data, keys):
    """Recursively search nested dicts/lists for the first matching key."""
    if isinstance(data, dict):
        for key, value in data.items():
            if key.lower() in keys and isinstance(value, (int, float, str)):
                return value
        for value in data.values():
            found = find(value, keys)
            if found is not None:
                return found
    elif isinstance(data, list):
        for item in data:
            found = find(item, keys)
            if found is not None:
                return found
    return None


def main():
    data = fetch()
    if not data:
        print("No data fetched; README unchanged.")
        return 0

    rooms = find(data, {"roomscompleted", "completedrooms", "rooms_completed"})
    badges = find(data, {"badgescount", "badge_count", "badges_count"})
    if badges is None:
        badge_list = find(data, {"badges"})
        if isinstance(badge_list, list):
            badges = len(badge_list)
    streak = find(data, {"higheststreak", "maxstreak", "streak"})
    level = find(data, {"level", "ranktitle", "userrank", "rank"})

    if rooms is None and badges is None:
        print(f"Unexpected API shape, keys: {list(data)[:20]}; README unchanged.")
        return 0

    with open("README.md", encoding="utf-8") as fh:
        readme = fh.read()

    def sub(pattern, repl, text):
        new, count = re.subn(pattern, repl, text)
        return new if count else text

    if rooms is not None:
        readme = sub(r"Rooms%20Completed-\d+", f"Rooms%20Completed-{rooms}", readme)
        readme = sub(r"\*\*\d+ rooms completed\*\*", f"**{rooms} rooms completed**", readme)
    if badges is not None:
        readme = sub(r"Badges-\d+", f"Badges-{badges}", readme)
        readme = sub(r"\*\*\d+ badges earned\*\*", f"**{badges} badges earned**", readme)
    if streak is not None:
        readme = sub(r"Highest streak: \*\*\d+ days\*\*",
                     f"Highest streak: **{streak} days**", readme)
    if isinstance(level, str) and level.strip():
        level_enc = level.strip().replace(" ", "%20")
        readme = sub(r"Level-[^-]+-00ff88", f"Level-{level_enc}-00ff88", readme)

    with open("README.md", "w", encoding="utf-8") as fh:
        fh.write(readme)
    print(f"Updated: rooms={rooms} badges={badges} streak={streak} level={level}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
