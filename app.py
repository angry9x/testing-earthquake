from datetime import datetime, time, timedelta, timezone
import pandas as pd
import plotly.express as px
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from streamlit.errors import StreamlitSecretNotFoundError

st.set_page_config(page_title="Gempa USGS", layout="wide")
st.title("Aktivitas seismik global")

@st.cache_resource
def database():
    secrets = st.secrets
    keys = ("SUPABASE_HOST", "SUPABASE_PORT", "SUPABASE_DB", "SUPABASE_USER", "SUPABASE_PASSWORD")
    if any(not secrets.get(key) for key in keys) or secrets["SUPABASE_PASSWORD"] == "GANTI_PASSWORD_DATABASE":
        raise ValueError("Secrets belum lengkap")
    url = URL.create(drivername="postgresql+psycopg2",
        host=secrets["SUPABASE_HOST"], port=int(secrets["SUPABASE_PORT"]),
        database=secrets["SUPABASE_DB"], username=secrets["SUPABASE_USER"],
        password=secrets["SUPABASE_PASSWORD"], query={"sslmode": "require"})
    return create_engine(url, pool_pre_ping=True, pool_size=3, max_overflow=2,
                         connect_args={"connect_timeout": 10}, hide_parameters=True)


def read_data(loader, *args):
    try:
        return loader(*args)
    except (StreamlitSecretNotFoundError, KeyError, ValueError, TypeError):
        st.error("Periksa lima nilai SUPABASE di Streamlit Secrets, termasuk port dan password database.")
    except SQLAlchemyError:
        st.error("Data belum dapat dibaca. Periksa Session Pooler, koneksi, tabel, dan izin SELECT.")
    st.stop()


@st.cache_data(ttl=300)
def date_bounds():
    with database().connect() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        first, last = conn.execute(text("""
            SELECT MIN(event_time), MAX(event_time) FROM public.earthquakes_clean
        """)).one()
    if first is None:
        return None, None
    return first.astimezone(timezone.utc).date(), last.astimezone(timezone.utc).date()

@st.cache_data(ttl=300, max_entries=32)
def load_data(first, last, min_mag, location):
    params = {
        "min_mag": min_mag,
        "start": datetime.combine(first, time.min, timezone.utc),
        "stop": datetime.combine(last + timedelta(days=1), time.min, timezone.utc),
    }
    filters = """FROM public.earthquakes_clean
                 WHERE event_time >= :start AND event_time < :stop
                   AND magnitude >= :min_mag"""
    if location:
        filters += " AND strpos(lower(place), lower(:location)) > 0"
        params["location"] = location
    with database().connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        summaries = []
        for key in ("magnitude_category", "depth_category"):
            query = text(f"""
                SELECT {key}, COUNT(*) AS total_events,
                       AVG(magnitude) AS average_magnitude,
                       MAX(magnitude) AS maximum_magnitude,
                       AVG(depth_km) AS average_depth_km
                {filters} GROUP BY {key}
            """)
            summaries.append(pd.read_sql(query, conn, params=params).round(2))
        events = pd.read_sql(text(f"""
            SELECT event_time AT TIME ZONE 'UTC' AS event_time_utc, place, magnitude,
                   depth_km, latitude, longitude, event_type
            {filters} ORDER BY event_time DESC, id LIMIT 1000
        """), conn, params=params)
        audit = pd.read_sql(text("SELECT * FROM public.pipeline_audit_log ORDER BY run_id DESC LIMIT 10"), conn)
    return audit, *summaries, events

earliest, latest = read_data(date_bounds)
if earliest is None:
    st.info("Belum ada kejadian dengan waktu yang valid.")
    st.stop()
selected = st.sidebar.date_input(
    "Rentang tanggal (UTC)", value=(earliest, latest),
    min_value=earliest, max_value=latest, format="DD/MM/YYYY",
    help="Tanggal awal dan akhir ikut dihitung. Pilih tanggal yang sama dua kali untuk satu hari."
)
min_mag = st.sidebar.slider(
    "Minimum Magnitude", min_value=0.0, max_value=10.0, value=0.0, step=0.1,
    help="Tampilkan kejadian dengan magnitudo sama dengan atau di atas nilai ini."
)
location = st.sidebar.text_input(
    "Search Location", placeholder="Contoh: Indonesia",
    help="Cari sebagian nama lokasi tanpa membedakan huruf besar dan kecil."
).strip()
if len(selected) != 2:
    st.info("Lengkapi tanggal awal dan akhir di sidebar.")
    st.stop()
first, last = selected
audit, magnitudes, depths, events = read_data(load_data, first, last, min_mag, location)
st.caption(f"USGS · {first:%d/%m/%Y} – {last:%d/%m/%Y} UTC")
if events.empty:
    st.info("Tidak ada kejadian yang cocok. Coba perluas tanggal, turunkan batas magnitudo, atau kosongkan lokasi.")
    st.stop()
st.metric("Jumlah kejadian", f"{magnitudes['total_events'].sum():,}")
magnitudes = magnitudes.dropna(subset=["magnitude_category"])
depths = depths.dropna(subset=["depth_category"])

charts = st.columns(2)
for column, frame, key, title, order in [
    (0, magnitudes, "magnitude_category", "Magnitudo", ["Minor", "Light", "Moderate", "Strong"]),
    (1, depths, "depth_category", "Kedalaman", ["Shallow", "Intermediate", "Deep"])
]:
    with charts[column]:
        st.subheader(title)
        if frame.empty:
            st.info("Kategori belum tersedia.")
            continue
        chart = px.bar(frame, x=key, y="total_events", text="total_events",
                       category_orders={key: order}, color_discrete_sequence=["#087E83"],
                       labels={key: title, "total_events": "Jumlah kejadian"})
        st.plotly_chart(chart, width="stretch")
        st.dataframe(frame, hide_index=True)

st.subheader("Kejadian dalam rentang terpilih")
st.caption("Maksimal 1.000 kejadian terbaru dalam rentang terpilih.")
if not events.empty:
    st.map(events, latitude="latitude", longitude="longitude")
    st.dataframe(events, hide_index=True)
with st.expander("Riwayat 10 proses terakhir (semua periode)"):
    st.dataframe(audit, hide_index=True)
