import os
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from zoneinfo import ZoneInfo

import requests


SOURCES = [
    {
        "name": "EPAM AutoCode",
        "api_url": "https://autocode.git.epam.com/api/v4",
        "username": "nemristic99",
        "token_env": "EPAM_TOKEN",
    },
    {
        "name": "GitLab",
        "api_url": "https://gitlab.com/api/v4",
        "username": "nristic99",
        "token_env": "GITLAB_TOKEN",
    },
]

TIMEZONE = ZoneInfo("Europe/Belgrade")

OUTPUT_FILE = (
    Path(__file__).resolve().parent.parent
    / "assets"
    / "epam-contributions.svg"
)

COLORS = [
    "#161b22",
    "#0e4429",
    "#006d32",
    "#26a641",
    "#39d353",
]


def fetch_events(start_date, source):
    token = os.environ.get(source["token_env"])

    if not token:
        raise RuntimeError(
            f'{source["token_env"]} is not configured.'
        )

    events = []
    page = 1

    while True:
        response = requests.get(
            f'{source["api_url"]}/users/{source["username"]}/events',
            headers={"PRIVATE-TOKEN": token},
            params={
                "after": (start_date - timedelta(days=2)).isoformat(),
                "per_page": 100,
                "page": page,
            },
            timeout=30,
            allow_redirects=False,
        )

        if response.status_code != 200:
            raise RuntimeError(
                f'{source["name"]} API returned HTTP '
                f'{response.status_code}'
            )

        events.extend(response.json())

        next_page = response.headers.get("X-Next-Page")

        if not next_page:
            next_url = response.links.get("next", {}).get("url", "")

            next_page = parse_qs(
                urlparse(next_url).query
            ).get("page", [None])[0]

        if not next_page:
            break

        page = int(next_page)

    print(f'{source["name"]}: {len(events)} fetched events')

    return events


def aggregate_events(events, start_date, end_date):
    activity = Counter()
    seen_events = set()

    for event in events:
        event_id = event["id"]

        if event_id in seen_events:
            continue

        seen_events.add(event_id)

        event_date = datetime.fromisoformat(
            event["created_at"].replace("Z", "+00:00")
        ).astimezone(TIMEZONE).date()

        if start_date <= event_date <= end_date:
            activity[event_date] += 1

    return activity


def get_color(count):
    if count == 0:
        return COLORS[0]

    if count <= 2:
        return COLORS[1]

    if count <= 5:
        return COLORS[2]

    if count <= 9:
        return COLORS[3]

    return COLORS[4]


def generate_svg(activity, start_date, end_date):
    total_events = sum(activity.values())
    active_days = len(activity)

    grid_start = start_date - timedelta(
        days=start_date.weekday()
    )

    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'width="820" height="220" viewBox="0 0 820 220">',

        '<rect width="820" height="220" rx="10" '
        'fill="#0d1117"/>',

        '<g font-family="Arial, sans-serif" fill="#e6edf3">',

        '<text x="20" y="28" font-size="18" '
        'font-weight="bold">GitLab Development Activity</text>',

        f'<text x="20" y="50" font-size="12">'
        f'{total_events} recorded events | '
        f'{active_days} active days</text>',
    ]

    previous_month = None
    current = start_date

    while current <= end_date:
        offset = (current - grid_start).days

        week = offset // 7
        weekday = offset % 7

        x = 35 + week * 14
        y = 80 + weekday * 14

        count = activity.get(current, 0)
        color = get_color(count)

        if current.month != previous_month:
            svg.append(
                f'<text x="{x}" y="72" font-size="10">'
                f'{current.strftime("%b")}</text>'
            )

            previous_month = current.month

        svg.append(
            f'<rect x="{x}" y="{y}" '
            f'width="11" height="11" rx="2" fill="{color}">'
            f'<title>{current}: {count} events</title>'
            '</rect>'
        )

        current += timedelta(days=1)

    for index, label in enumerate(["Mon", "Wed", "Fri"]):
        svg.append(
            f'<text x="7" y="{89 + index * 28}" '
            f'font-size="9">{label}</text>'
        )

    # Activity intensity legend
    svg.append(
        '<text x="665" y="193" font-size="10">Less</text>'
    )

    for index, color in enumerate(COLORS):
        svg.append(
            f'<rect x="{695 + index * 14}" y="184" '
            f'width="11" height="11" rx="2" fill="{color}"/>'
        )

    svg.append(
        '<text x="770" y="193" font-size="10">More</text>'
    )

    svg.append(
        f'<text x="20" y="200" font-size="10">'
        f'{start_date} — {end_date} | '
        f'Sources: EPAM AutoCode and GitLab'
        '</text>'
    )

    svg.append('</g></svg>')

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    OUTPUT_FILE.write_text(
        "\n".join(svg),
        encoding="utf-8"
    )

    print(f"Total events: {total_events}")
    print(f"Active days: {active_days}")
    print(f"SVG generated: {OUTPUT_FILE}")


def main():
    end_date = datetime.now(TIMEZONE).date()
    start_date = end_date - timedelta(days=364)

    combined_activity = Counter()

    print("=" * 50)
    print("GitLab Development Activity Generator")
    print("=" * 50)

    for source in SOURCES:
        print(f'\nFetching activity from {source["name"]}...')

        events = fetch_events(start_date, source)

        activity = aggregate_events(
            events,
            start_date,
            end_date
        )

        print(
            f'{source["name"]} total events: '
            f'{sum(activity.values())}'
        )

        print(
            f'{source["name"]} active days: '
            f'{len(activity)}'
        )

        combined_activity.update(activity)

    print("\n" + "=" * 50)
    print("Combined activity")
    print("=" * 50)

    generate_svg(
        combined_activity,
        start_date,
        end_date
    )


if __name__ == "__main__":
    main()
