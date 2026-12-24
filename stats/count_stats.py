#!/usr/bin/env python3
"""Daily snapshot of BBNEXDO电眼 hidden counters. One JSON line per day in
stats/stats_daily.jsonl: that day's new players/games/visits + cumulative.

Counters live in MantleDB namespaces hardcoded in the game code:
  visits:  bbnexdo-dianyan-visits-3f8a1c                  visits/s{0..19} count sum
  players: bbnexdo-dianyan-players1-7b42e9-{0..127}      players/u- entries (body.first)
  games:   bbnexdo-dianyan-games1-5d91a7-s{0..255}       g- entries (body.t, body.m, body.lv)

零点口径: GitHub Actions 常把 23:59 的任务延迟到次日凌晨才跑,所以
players/games 按条目自己的时间戳切分:*_today 只数目标日当天
(Asia/Shanghai),*_total 只数时间戳 <= 目标日 24:00 的条目。
visits 只存了总数、没有逐次时间戳,延迟跑时 visits_today/visits_total
记 null,另记 visits_total_at_run,不拿凌晨的数冒充零点的数。
"""
import concurrent.futures
import datetime
import json
import os
import sys
import time
import urllib.request

UA = {'User-Agent': 'Mozilla/5.0'}
TZ = datetime.timezone(datetime.timedelta(hours=8))


def fetch(ns, tries=3):
    for i in range(tries):
        req = urllib.request.Request(f'https://mantledb.sh/v2/export/{ns}', headers=UA)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r).get('entries', {})
        except Exception as e:
            print(f'fetch {ns} try {i + 1} failed: {e}', file=sys.stderr)
            time.sleep(0.6 * (i + 1))
    return None


def entry_date(body):
    if not isinstance(body, dict):
        return None
    ts = body.get('t')
    if isinstance(ts, (int, float)) and ts > 0:
        return datetime.datetime.fromtimestamp(ts / 1000, TZ).strftime('%Y-%m-%d')
    first = body.get('first')
    if first:
        try:
            dt = datetime.datetime.fromisoformat(str(first).replace('Z', '+00:00'))
            return dt.astimezone(TZ).strftime('%Y-%m-%d')
        except Exception:
            return str(first)[:10]
    return None


def count_asof(namespaces, prefix, target_date):
    """(total, failed_shards, today_count) as of target_date 24:00."""
    total, failed, today_count = 0, 0, 0
    with concurrent.futures.ThreadPoolExecutor(16) as ex:
        for entries in ex.map(fetch, namespaces):
            if entries is None:
                failed += 1
                continue
            for path, body in entries.items():
                if not path.split('/')[-1].startswith(prefix):
                    continue
                d = entry_date(body)
                if d is not None and d > target_date:
                    continue
                total += 1
                if d == target_date:
                    today_count += 1
    return total, failed, today_count


def main():
    now = datetime.datetime.now(TZ)
    target = now - datetime.timedelta(days=1) if now.hour < 12 else now
    today = target.date().isoformat()
    players, pf, players_today = count_asof(
        [f'bbnexdo-dianyan-players1-7b42e9-{i}' for i in range(128)], 'u-', today)
    games, gf, games_today = count_asof(
        [f'bbnexdo-dianyan-games1-5d91a7-s{i}' for i in range(256)], 'g-', today)
    ventries = fetch('bbnexdo-dianyan-visits-3f8a1c')
    vf = 0 if ventries is not None else 1
    visits_at_run = sum(v.get('count', 0) for v in (ventries or {}).values()
                        if isinstance(v, dict))
    failed = pf + gf + vf
    print(f'players={players} games={games} visits_at_run={visits_at_run} '
          f'failed_shards={failed}')
    path = 'stats/stats_daily.jsonl'
    rows = []
    if os.path.exists(path):
        rows = [json.loads(l) for l in open(path).read().strip().splitlines()
                if l.strip()]
    rows = [r for r in rows if r.get('date') != today]
    prev = rows[-1] if rows else {'players_total': 0, 'games_total': 0,
                                   'visits_total': 0}
    if failed > 38 or (failed and (players < prev['players_total']
                                    or games < prev['games_total'])):
        print(f'ERROR: {failed} shard reads failed, snapshot not written',
              file=sys.stderr)
        sys.exit(1)
    prev_visits = prev.get('visits_total')
    if prev_visits is None:
        prev_visits = prev.get('visits_total_at_run')
    if now.date().isoformat() == today and prev_visits is not None and not vf:
        visits_today = max(0, visits_at_run - prev_visits)
        visits_total = visits_at_run
    else:
        visits_today = None
        visits_total = None
    row = {'date': today, 'players_today': players_today,
           'games_today': games_today, 'visits_today': visits_today,
           'players_total': players, 'games_total': games,
           'visits_total': visits_total,
           'visits_total_at_run': visits_at_run,
           'failed_shards': failed}
    rows.append(row)
    rows.sort(key=lambda r: r.get('date', ''))
    os.makedirs('stats', exist_ok=True)
    open(path, 'w').write('\n'.join(json.dumps(r, ensure_ascii=False)
                                    for r in rows) + '\n')
    print(row)


if __name__ == '__main__':
    main()
