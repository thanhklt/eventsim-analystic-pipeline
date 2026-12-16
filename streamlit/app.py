import tomllib
from datetime import datetime, timezone

import streamlit as st

from dashboard import clock, render
from source import ROOT, demo, window

st.set_page_config(page_title="Streamify • Nhịp nghe nhạc", page_icon="🎧", layout="wide")
css = (ROOT / "style.css").read_text(encoding="utf8")
st.html(f'<style>{css}</style>')
config = ROOT / 'clickhouse.toml'
try:
    cfg = tomllib.loads(config.read_text(encoding='utf8')) if config.exists() else None
    refresh = max(5, int(cfg.get("refresh_seconds", 15))) if cfg is not None else None
except (ValueError, OSError, TypeError):
    st.error("Không đọc được clickhouse.toml. Kiểm tra định dạng TOML và refresh_seconds.")
    st.stop()


@st.cache_resource
def connect(settings):
    import clickhouse_connect
    return clickhouse_connect.get_client(**settings, autogenerate_session_id=False,
                                         connect_timeout=5, send_receive_timeout=15)


@st.cache_data
def sample():
    return demo()


st.html('<div class="sf"><div class="head divider" style="border-top:none;border-bottom:1px solid #29374a"><span style="font-size:29px"><span class="up">▂▅█▆▃</span>　Streamify</span><small>PHÂN TÍCH ÂM NHẠC</small></div></div>')
left, right = st.columns([2,1])
left.title("Nhịp nghe nhạc")
minutes = right.segmented_control("Khoảng thời gian", [5,15,60], default=60,
                                  format_func=lambda n:f"{n} phút") or 60


@st.fragment(run_every=refresh)
def display():
    if cfg is None:
        data, end = sample()
        label = 'EventSim · Dữ liệu mẫu'
    else:
        try:
            settings = {k:cfg[k] for k in ('host','port','username','password','secure','database')}
            data, end = window(connect(settings), cfg, minutes)
        except Exception as exc:
            st.error(f"Không đọc được ClickHouse ({type(exc).__name__}). Kiểm tra kết nối, bảng và ánh xạ cột trong clickhouse.toml. Tự thử lại sau {refresh} giây.")
            return
        label = f'ClickHouse · Làm mới mỗi {refresh} giây'
    now = datetime.now(timezone.utc).strftime('%H:%M:%S')
    st.caption(f'{label}　 •　 Lần đọc gần nhất {now} UTC')
    dashboard = render(data, end, minutes)
    if not dashboard:
        st.info('Chưa có lượt phát trong khoảng đã chọn.')
        return
    start = end-minutes*60000
    date = datetime.fromtimestamp(start/1000, timezone.utc).strftime('%d/%m/%Y')
    st.caption(f'{date}　 /　 {clock(start)} – {clock(end)} UTC　 /　 Tất cả tiểu bang')
    st.html(dashboard)


display()
