import gzip
import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIELDS = ('ts','user','song','artist','level','city','state')


def identifier(name):
    if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name):
        raise ValueError('Tên bảng hoặc cột không hợp lệ')
    return f'`{name}`'


def window(client, cfg, minutes):
    if cfg.get("model") == "three_minute":
        return model_window(client, cfg, minutes)
    table = identifier(cfg['table'])
    columns = [identifier(cfg['columns'][k]) for k in FIELDS]
    if cfg.get("aggregate", False):
        table += " FINAL"
        columns[1] = f"nullIf({columns[1]}, '')"
        columns.append(identifier(cfg["columns"]["plays"]))
    ts = columns[0]
    unit = cfg['timestamp_type']
    stamp, bound = {
        'ms': (f'toInt64({ts})', '{}'),
        's': (f'toInt64({ts}) * 1000', 'intDiv({}, 1000)'),
        'datetime': (f'toUnixTimestamp64Milli(toDateTime64({ts}, 3))',
                     'fromUnixTimestamp64Milli({})')
    }[unit]
    if cfg['clock'] == 'latest':
        last = client.query(f'SELECT maxOrNull({stamp}) FROM {table}').result_rows[0][0]
        end = (last // 60000 + 1) * 60000 if last is not None else 0
    elif cfg['clock'] == 'now':
        end = int(time.time() // 60) * 60000
    else:
        raise ValueError('clock phải là latest hoặc now')
    if not end:
        return [], 0
    start = end - 120000 * minutes
    sql = f"""SELECT {stamp}, {', '.join(columns[1:])}
              FROM {table}
              WHERE {ts} >= {bound.format(int(start))}
                AND {ts} < {bound.format(int(end))}"""
    return client.query(sql).result_rows, end


def demo():
    with gzip.open(ROOT / 'demo.json.gz', 'rt', encoding='utf8') as f:
        return json.load(f), 1797004800000


def model_window(client, cfg, minutes):
    if cfg['clock'] == 'latest':
        last = client.query(
            'SELECT maxOrNull(toUnixTimestamp(minute)) FROM agg_song_minute'
        ).result_rows[0][0]
        if last is None:
            return [], 0
        end = (last + 60) * 1000
    elif cfg['clock'] == 'now':
        end = int(time.time() // 60) * 60000
    else:
        raise ValueError('Invalid clock')
    start = end // 1000 - minutes * 60
    current = f"minute >= toDateTime({start}) AND minute < toDateTime({end // 1000})"
    songs = client.query(f'''
        SELECT toInt64(toUnixTimestamp(minute))*1000, NULL, song, artist, level, '', '', plays
        FROM agg_song_minute FINAL
        WHERE minute >= toDateTime({start - minutes * 60}) AND minute < toDateTime({end // 1000})
    ''').result_rows
    geo = client.query(f'''
        SELECT 0, NULL, song, artist, '', city, state, sum(plays)
        FROM agg_geo_song_minute FINAL WHERE {current}
        GROUP BY song, artist, city, state
    ''').result_rows
    users = dict(client.query(f'''
        SELECT if(grouping(level) = 1, 'all', level), uniqExactArray(user_ids)
        FROM agg_audience_minute FINAL WHERE {current}
        GROUP BY GROUPING SETS ((level), ())
    ''').result_rows)
    return dict(songs=songs, geo=geo, users=users), end
