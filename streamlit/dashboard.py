from collections import Counter
from datetime import datetime, timezone
from html import escape
from math import ceil

MINT, PURPLE = '#57e3bd', '#a297ff'
GROUPS = ('paid', 'free')


def fmt(n):
    return f'{n:,}'.replace(',', '.')


def percent(n):
    return f'{n:.1%}'.replace('.', ',')


def change(n, previous):
    if not previous:
        return 'Mới' if n else '—'
    v = n / previous - 1
    return f'<b class="{"up" if v >= 0 else "down"}">{"+" if v > 0 else ""}{percent(v)}</b>'


def text(v):
    s = str(v or '—')
    for _ in range(2):
        try:
            s = s.encode('latin1').decode('utf8')
        except UnicodeError:
            break
    return escape(s)


def clip(v):
    s = text(v)
    return f'<span class="clip" title="{s}">{s}</span>'


def clock(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).strftime('%H:%M')


def card(title, body, note=''):
    return f'<article><div class="head">{title}<small>{note}</small></div>{body}</article>'


def row(left, right):
    return f'<div class="row">{left}{right}</div>'


def bars(data, color, count):
    peak = max(data.values(), default=1)
    out = ''
    for name, n in data.most_common(count):
        out += f'<div class="bar">{clip(name)}<div class="track"><i style="width:{100*n/peak}%;background:{color}"></i></div><b>{fmt(n)}</b></div>'
    return '<div class="flex">' + out + '</div>'


def plays(row):
    return row[7] if len(row) > 7 else 1


def counts(pairs):
    totals = Counter()
    for key, item in pairs:
        totals[key] += plays(item)
    return totals


def chart(rows, start, minutes, grouped=False):
    step = 5 if grouped and minutes == 60 else 1
    size = minutes // step
    bins = [[0, 0] if grouped else [0] for _ in range(size)]
    for item in rows:
        ts, level = item[0], item[4]
        if grouped and level not in GROUPS:
            continue
        bins[(ts-start)//(60000*step)][GROUPS.index(level) if grouped else 0] += plays(item)
    peak = max(map(max, bins))
    unit = 25 if peak > 50 else 5 if peak > 10 else 1
    top = max(1, ceil(peak / (4*unit))) * 4*unit
    out = '<div class="plot">'
    for i in range(5):
        out += f'<span class="tick" style="bottom:{25*i}%">{top*i//4}</span>'
    for i, values in enumerate(bins):
        label = clock(start + i*step*60000)
        hint = f'Paid: {values[0]} • Free: {values[1]}' if grouped else str(values[0])
        out += f'<div class="bin" title="{label} • {hint}">'
        for j, n in enumerate(values):
            color = PURPLE if j or (not grouped and n == peak) else MINT
            out += f'<i style="height:{100*n/top}%;background:{color}"></i>'
        out += '</div>'
    out += '</div><div class="pair mut" style="margin-left:38px">'
    spacing = max(1, ceil(size/6))
    return out + ''.join(f'<small>{clock(start+i*step*60000)}</small>' for i in range(0,size,spacing)) + '</div>'


def geography(rows):
    states = counts((z[6], z) for z in rows if z[6])
    cities = counts((f'{z[5]}, {z[6]}', z) for z in rows if z[5] and z[6])
    layout = [
        'WA ID MT ND MN WI MI - - VT NH ME', 'OR NV WY SD IA IL IN OH PA NY MA -',
        'CA UT CO NE MO KY WV VA MD NJ CT RI', '- AZ NM KS AR TN NC SC DC DE - -',
        '- - - OK LA MS AL GA - - - -', 'AK HI - TX - - - FL - - - -']
    colors = ['#25374e','#2d5365','#287377','#389e92',MINT]
    tiles = '<div class="tiles">'
    for k in ' '.join(layout).split():
        if k == '-':
            tiles += '<span></span>'
            continue
        n = states[k]
        idx = sum(n >= threshold for threshold in (25,50,100,200))
        fg = '#0b111c' if idx >= 3 else 'white'
        tiles += f'<div class="tile" style="background:{colors[idx]};color:{fg}"><b>{k}</b><br>{n}</div>'
    tiles += '</div><div class="pair">' + ''.join(f'<small><span style="color:{c}">■</span> {s}</small>' for c,s in zip(colors,['0–24','25–49','50–99','100–199','≥200'])) + '</div>'
    result = row(card('Lượt phát theo tiểu bang',tiles), card('Thành phố dẫn đầu',bars(cities,PURPLE,8),'LƯỢT PHÁT'))
    table = '<div class="region label"><span>Tiểu bang</span><span>Bài hát</span><span>Nghệ sĩ</span><span>Lượt phát</span></div>'
    for state, _ in states.most_common(5):
        (song, artist), n = counts((z[2:4], z) for z in rows if z[6]==state).most_common(1)[0]
        table += f'<div class="region divider">{clip(state)}{clip(song)}{clip(artist)}<b class="up">{n}</b></div>'
    return result + card('Bài hát dẫn đầu tại các tiểu bang có nhiều lượt phát nhất',table)

def audience(rows, start, minutes, listeners=None):
    stats = []
    for group in GROUPS:
        q = [z for z in rows if z[4]==group]
        users = listeners.get(group, 0) if listeners is not None else len({z[1] for z in q if z[1] is not None})
        total = sum(map(plays, q))
        stats.append([fmt(total),fmt(users),f'{total/users:.2f}'.replace('.',',') if users else '—',
                      fmt(len({z[2:4] for z in q})),fmt(len({z[3] for z in q}))])
    total = sum(map(plays, rows))
    ratio = sum(plays(z) for z in rows if z[4]=='paid')/total
    free = sum(plays(z) for z in rows if z[4]=='free')/total
    block = f'<div class="pair"><b class="up">Paid · {percent(ratio)}</b><b style="color:{PURPLE}">Free · {percent(free)}</b></div>'
    block += f'<div class="track" style="display:flex;margin:16px 0"><i style="width:{ratio*100}%;background:{MINT}"></i><i style="width:{free*100}%;background:{PURPLE}"></i></div>'
    for label, paid, basic in zip(['Lượt phát','Người nghe','Lượt phát / người','Bài hát riêng biệt','Nghệ sĩ riêng biệt'], *stats):
        block += f'<div class="split divider"><span>{label}</span><b>{paid}</b><b>{basic}</b></div>'
    return row(card('Lượt phát mỗi '+('5 phút' if minutes==60 else 'phút'),chart(rows,start,minutes,True),
                    f'<span class="up">● Paid</span>　<span style="color:{PURPLE}">● Free</span>'),
               card('So sánh hai nhóm',block))


def render(data, end, minutes):
    listeners = geo = None
    if isinstance(data, dict):
        listeners, geo, data = data['users'], data['geo'], data['songs']
    start = end - minutes*60000
    rows = [
        tuple(x) for x in data if start <= x[0] < end]
    if not rows:
        return ''
    old = counts((tuple(x[2:4]), x) for x in data if start-minutes*60000 <= x[0] < start)
    songs = counts((x[2:4], x) for x in rows)
    levels = counts((x[4], x) for x in rows)
    total = sum(songs.values())
    kpis = [
        ('Lượt phát',fmt(total),change(total,sum(old.values()))+' so với kỳ trước'),
        ('Người nghe',fmt(listeners.get('all', 0) if listeners is not None else len({x[1] for x in rows if x[1] is not None})),'Tài khoản riêng biệt'),
        ('Bài hát',fmt(len(songs)),'Theo tên bài và nghệ sĩ'),
        ('Tỷ lệ lượt phát Paid',percent(levels['paid']/total),f"{fmt(levels['paid'])} Paid / {fmt(levels['free'])} Free")]
    html = '<div class="sf"><div class="grid">' + ''.join(
        f'<article><b class="mut">{name}</b><div class="big">{value}</div><small>{desc}</small></article>'
        for name,value,desc in kpis) + '</div>'
    rising = sorted((k for k in songs if old[k]>=3 and songs[k]>old[k]),key=lambda k:-songs[k]/old[k])
    body = ''.join(f'<div class="pair divider"><div style="min-width:0"><div class="clip">{text(k[0])}</div><small>{old[k]} → {songs[k]} lượt phát</small></div>{change(songs[k],old[k])}</div>' for k in rising[:3])
    html += row(card('Lượt phát theo phút',chart(rows,start,minutes),clock(start)+' – '+clock(end)),
                card('Tăng mạnh nhất','<small>Tối thiểu 3 lượt trong kỳ trước</small><div class="flex">'+(body or 'Chưa có bài đủ điều kiện')+'</div>'))
    table = '<div class="rank label"><span>#</span><span>Bài hát</span><span>Nghệ sĩ</span><span>Lượt</span><span>Thay đổi</span></div>'
    for i,(key,n) in enumerate(songs.most_common(10),1):
        table += f'<div class="rank"><b class="up">{i:02}</b>{clip(key[0])}{clip(key[1])}<b>{n}</b><span>{change(n,old[key])}</span></div>'
    html += row(card('Top 10 bài hát',table),card('Nghệ sĩ dẫn đầu',bars(counts((z[3], z) for z in rows),MINT,10),'LƯỢT PHÁT'))
    html += '<div class="section">Xu hướng theo khu vực</div>'+geography(rows if geo is None else geo)
    html += '<div class="section">Hành vi nghe nhạc theo gói</div>'+audience(rows,start,minutes,listeners)
    return html + '<small>Mỗi sự kiện listen là một lượt phát. Người đổi gói có thể xuất hiện ở cả hai nhóm. Kỳ trước là khoảng thời gian liền kề có cùng độ dài.</small></div>'
