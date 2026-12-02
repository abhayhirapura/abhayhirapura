"""Render profile cards using public GitHub data."""
import json
import os
from collections import Counter
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

OWNER = 'abhayhirapura'
API = 'https://api.github.com'
OUTPUT = Path('generated')


def api(path, payload=None):
    data = json.dumps(payload).encode() if payload else None
    headers = {
        'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
        'Accept': 'application/vnd.github+json',
        'User-Agent': 'abhayhirapura-profile-graphics',
    }
    request = Request(API + path, data=data, headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def text(x, y, value, size=16, color='#e2e8f0', bold=False):
    weight = 700 if bold else 400
    return (f'<text x="{x}" y="{y}" fill="{color}" font-family="system-ui,sans-serif" '
            f'font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>')


def card(file, width, height, title, content):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
           f'<rect x=".5" y=".5" width="{width-1}" height="{height-1}" rx="14" '
           f'fill="#0e1930" stroke="#58628a"/>{text(22, 34, title, 20, "#67e8f9", True)}'
           f'{content}</svg>')
    (OUTPUT / file).write_text(svg, encoding='utf-8')


def public_repositories():
    results = []
    for page in range(1, 100):
        repos = api(f'/users/{OWNER}/repos?type=owner&per_page=100&page={page}')
        results.extend(repo for repo in repos if not repo['fork'] and not repo['private'])
        if len(repos) < 100:
            return results
    raise RuntimeError('Public repository pagination exceeded the supported range')


def overview(repos):
    metrics = [
        ('Public source repositories', len(repos)),
        ('Stars on these repositories', sum(repo['stargazers_count'] for repo in repos)),
        ('Forks of these repositories', sum(repo['forks_count'] for repo in repos)),
    ]
    body = ''.join(text(22, 69 + 34*i, name) + text(299, 69 + 34*i, f'{count:,}', 17, '#c4b5fd', True)
                   for i, (name, count) in enumerate(metrics))
    card('stats.svg', 400, 180, 'GitHub overview', body)


def languages(repos):
    counts = Counter()
    for repo in repos:
        if repo['name'].lower() != OWNER:
            counts.update(api(f"/repos/{repo['full_name']}/languages"))
    total = sum(counts.values())
    body = text(22, 58, 'Share of code bytes in public source repositories', 13, '#aebbd7')
    for i, (name, count) in enumerate(counts.most_common(4)):
        percentage = 100 * count / total
        y = 84 + 24*i
        body += text(22, y, name, 13) + text(326, y, f'{percentage:.1f}%', 13, '#c4b5fd')
        body += f'<rect x="136" y="{y-9}" width="{1.65*percentage:.1f}" height="7" rx="3.5" fill="#67e8f9"/>'
    card('languages.svg', 400, 180, 'Most-used languages', body)


def contribution_graph():
    query = '''query($login: String!) { user(login: $login) { contributionsCollection {
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    } } }'''
    result = api('/graphql', {'query': query, 'variables': {'login': OWNER}})
    if result.get('errors'):
        raise RuntimeError('GitHub GraphQL could not return the contribution calendar')
    weeks = result['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    days = sorted((day for week in weeks for day in week['contributionDays']), key=lambda day: day['date'])[-30:]
    if not days:
        raise RuntimeError('GitHub returned an empty contribution calendar')
    counts = [day['contributionCount'] for day in days]
    peak = max(counts) or 1
    body = text(22, 62, f'{sum(counts):,} contributions · {days[0]["date"]} to {days[-1]["date"]}', 14, '#aebbd7')
    for i, day in enumerate(days):
        count = day['contributionCount']
        height = max(2, 94 * count / peak)
        x = 24 + i * 26
        color = '#a78bfa' if i % 2 else '#67e8f9'
        label = f"{day['date']}: {count} contributions"
        body += (f'<rect x="{x}" y="{174-height:.1f}" width="17" height="{height:.1f}" rx="3" '
                 f'fill="{color}"><title>{label}</title></rect>')
    card('activity.svg', 824, 196, 'GitHub contributions · last 30 days', body)


if __name__ == '__main__':
    OUTPUT.mkdir(exist_ok=True)
    repositories = public_repositories()
    overview(repositories)
    languages(repositories)
    contribution_graph()
