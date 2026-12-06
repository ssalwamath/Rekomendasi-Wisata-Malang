from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import folium
import pandas as pd
import requests
import streamlit as st
from streamlit_folium import st_folium


# ============================================================
# CONFIGURATION
# ============================================================
BASE_DIR = Path(__file__).resolve().parent
DATA_CANDIDATES = [BASE_DIR / "data" / "destinations.csv", BASE_DIR / "destinations.csv"]

st.set_page_config(
    page_title="Ke Malang Yuk | Euclidean Distance",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

KEYWORDS = [
    {"code": "K1", "name": "Alam", "question": "Saya menyukai perjalanan ke taman, hutan kota, atau ruang hijau."},
    {"code": "K2", "name": "Olahraga", "question": "Saya tertarik melakukan aktivitas fisik seperti jogging atau berjalan kaki."},
    {"code": "K3", "name": "Kuliner", "question": "Saya senang mengunjungi kawasan yang menawarkan pilihan makanan dan minuman."},
    {"code": "K4", "name": "Sejarah", "question": "Saya tertarik mengunjungi tempat yang memiliki nilai sejarah."},
    {"code": "K5", "name": "Budaya", "question": "Saya tertarik mengenal seni, budaya lokal, dan kehidupan masyarakat setempat."},
    {"code": "K6", "name": "Fotografi", "question": "Saya menyukai destinasi dengan pemandangan dan spot foto yang menarik."},
    {"code": "K7", "name": "Hiburan", "question": "Saya menyukai tempat yang menawarkan rekreasi dan aktivitas menyenangkan."},
    {"code": "K8", "name": "Edukasi", "question": "Saya tertarik mengunjungi tempat yang memberikan pengalaman belajar."},
]
KEY_COLS = [item["code"] for item in KEYWORDS]
KEY_NAMES = {item["code"]: item["name"] for item in KEYWORDS}
N_DIMENSIONS = len(KEY_COLS)
MAX_EUCLIDEAN_DISTANCE = math.sqrt(N_DIMENSIONS)  # Semua komponen vektor berada pada [0, 1].

STARTING_POINTS = {
    "Terminal Arjosari": {
        "latitude": -7.9334016,
        "longitude": 112.6590333,
        "address": "Jl. Raden Intan, Arjosari, Blimbing, Kota Malang, Jawa Timur, Indonesia",
    },
    "Stasiun Malang Kota Baru": {
        "latitude": -7.97750,
        "longitude": 112.63694,
        "address": "Jl. Trunojoyo, Kiduldalem, Klojen, Kota Malang, Jawa Timur, Indonesia",
    },
}

OSRM_URL = "https://router.project-osrm.org/route/v1/driving"


# ============================================================
# DATA
# ============================================================
@st.cache_data
def load_destinations() -> pd.DataFrame:
    data_file = next((path for path in DATA_CANDIDATES if path.exists()), None)
    if data_file is None:
        expected = " atau ".join(str(path.relative_to(BASE_DIR)) for path in DATA_CANDIDATES)
        raise FileNotFoundError(f"destinations.csv tidak ditemukan. Letakkan file pada: {expected}")

    df = pd.read_csv(data_file)
    required = {"id", "name", "address", "description", "latitude", "longitude", *KEY_COLS}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Kolom berikut belum tersedia di destinations.csv: {sorted(missing)}")

    for col in KEY_COLS + ["latitude", "longitude"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    if df[KEY_COLS + ["latitude", "longitude"]].isna().any().any():
        raise ValueError("Terdapat nilai kosong atau bukan angka pada skor keyword/koordinat destinasi.")
    if not df[KEY_COLS].apply(lambda col: col.between(0, 3).all()).all():
        raise ValueError("Skor karakteristik destinasi K1–K8 harus berada pada rentang 0 sampai 3.")
    if not df["latitude"].between(-90, 90).all() or not df["longitude"].between(-180, 180).all():
        raise ValueError("Koordinat latitude/longitude berada di luar rentang yang valid.")

    return df


# ============================================================
# EUCLIDEAN DISTANCE RECOMMENDATION
# ============================================================
def respondent_vector(answers: dict[str, int]) -> dict[str, float]:
    """Normalisasi jawaban Likert 1–5 menjadi koordinat 0–1."""
    return {code: (int(answers[code]) - 1) / 4 for code in KEY_COLS}


def destination_vector(row: pd.Series) -> dict[str, float]:
    """Normalisasi skor destinasi 0–3 menjadi koordinat 0–1."""
    return {code: float(row[code]) / 3 for code in KEY_COLS}


def calculate_recommendations(
    df: pd.DataFrame, answers: dict[str, int]
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Hitung jarak Euclidean antara vektor preferensi dan setiap destinasi."""
    preference = respondent_vector(answers)
    result = df.copy()
    distances: list[float] = []
    similarities: list[float] = []

    for _, row in result.iterrows():
        profile = destination_vector(row)
        squared_differences = [(preference[c] - profile[c]) ** 2 for c in KEY_COLS]
        distance = math.sqrt(sum(squared_differences))
        distances.append(distance)
        # Indeks kemiripan hanya sebagai visualisasi skala 0–100; peringkat tetap berdasarkan jarak.
        similarity = max(0.0, (1 - distance / MAX_EUCLIDEAN_DISTANCE) * 100)
        similarities.append(similarity)

    result["euclidean_distance"] = distances
    result["similarity_percent"] = similarities
    result = result.sort_values(
        by=["euclidean_distance", "name"], ascending=[True, True]
    ).reset_index(drop=True)
    result["rank"] = result.index + 1
    return result, preference


def calculation_detail(row: pd.Series, preference: dict[str, float]) -> pd.DataFrame:
    profile = destination_vector(row)
    records = []
    for code in KEY_COLS:
        diff = preference[code] - profile[code]
        records.append(
            {
                "Keyword": KEY_NAMES[code],
                "Preferensi responden": preference[code],
                "Profil destinasi": profile[code],
                "Selisih": diff,
                "Selisih kuadrat": diff**2,
            }
        )
    return pd.DataFrame(records)


# ============================================================
# ROUTING AND MAPS
# ============================================================
def format_distance(meters: float) -> str:
    return f"{meters / 1000:.2f} km" if meters >= 1000 else f"{meters:.0f} m"


def format_duration(seconds: float) -> str:
    minutes = int(round(seconds / 60))
    hours, mins = divmod(minutes, 60)
    return f"{hours} jam {mins} menit" if hours else f"{mins} menit"


@st.cache_data(ttl=3600, show_spinner=False)
def get_driving_route(start_lat: float, start_lon: float, end_lat: float, end_lon: float) -> dict[str, Any]:
    coords = f"{start_lon},{start_lat};{end_lon},{end_lat}"
    url = f"{OSRM_URL}/{coords}"
    params = {"overview": "full", "geometries": "geojson", "steps": "false"}
    headers = {"User-Agent": "KeMalangYukEuclidean/1.0 (tourism recommendation demo)"}
    response = requests.get(url, params=params, headers=headers, timeout=25)
    response.raise_for_status()
    payload = response.json()
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RuntimeError(payload.get("message", "Rute tidak ditemukan oleh layanan OSRM."))
    route = payload["routes"][0]
    return {
        "distance": float(route["distance"]),
        "duration": float(route["duration"]),
        "geometry": route["geometry"]["coordinates"],
    }


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371.0088
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def make_overview_map(df: pd.DataFrame) -> folium.Map:
    map_obj = folium.Map(location=[-7.965, 112.633], zoom_start=13, tiles="OpenStreetMap", control_scale=True)
    for name, point in STARTING_POINTS.items():
        icon_name = "bus" if "Terminal" in name else "train"
        folium.Marker(
            [point["latitude"], point["longitude"]],
            tooltip=name,
            popup=f"<b>{name}</b><br>{point['address']}",
            icon=folium.Icon(color="blue", icon=icon_name, prefix="fa"),
        ).add_to(map_obj)

    for _, row in df.iterrows():
        popup = (
            f"<b>{row['name']}</b><br>{row['address']}<br>"
            f"<a href='https://www.google.com/maps/search/?api=1&query={row['latitude']},{row['longitude']}' target='_blank'>Buka di Google Maps</a>"
        )
        folium.Marker(
            [row["latitude"], row["longitude"]],
            tooltip=row["name"],
            popup=folium.Popup(popup, max_width=320),
            icon=folium.Icon(color="green", icon="camera", prefix="fa"),
        ).add_to(map_obj)
    return map_obj


def make_route_map(start_name: str, destination: pd.Series, route: dict[str, Any] | None) -> folium.Map:
    start = STARTING_POINTS[start_name]
    end_lat, end_lon = float(destination["latitude"]), float(destination["longitude"])
    map_obj = folium.Map(
        location=[(start["latitude"] + end_lat) / 2, (start["longitude"] + end_lon) / 2],
        zoom_start=13,
        tiles="OpenStreetMap",
        control_scale=True,
    )
    folium.Marker(
        [start["latitude"], start["longitude"]],
        tooltip=f"Titik awal: {start_name}",
        popup=f"<b>{start_name}</b><br>{start['address']}",
        icon=folium.Icon(color="blue", icon="play", prefix="fa"),
    ).add_to(map_obj)
    folium.Marker(
        [end_lat, end_lon],
        tooltip=f"Tujuan: {destination['name']}",
        popup=f"<b>{destination['name']}</b><br>{destination['address']}",
        icon=folium.Icon(color="green", icon="flag", prefix="fa"),
    ).add_to(map_obj)

    if route and route.get("geometry"):
        line = [[lat, lon] for lon, lat in route["geometry"]]
        folium.PolyLine(line, color="#2563eb", weight=5, opacity=0.85, tooltip="Rute berkendara OSRM").add_to(map_obj)
        map_obj.fit_bounds(line)
    else:
        map_obj.fit_bounds([[start["latitude"], start["longitude"]], [end_lat, end_lon]])
    return map_obj


# ============================================================
# UI
# ============================================================
st.markdown(
    """
    <style>
      .block-container {padding-top: 1.5rem; padding-bottom: 2.5rem;}
      .hero {padding: 1.5rem; border-radius: 18px; background: linear-gradient(120deg, #123b55, #236b79); color: #fff; margin-bottom: 1rem;}
      .hero h1 {color: #fff; margin-bottom: .25rem;}
      .hero p {color: #e7f2f4; margin-bottom: 0;}
      div[data-testid="stMetric"] {background: #f3f7f8; border: 1px solid #dce8eb; padding: 12px; border-radius: 12px;}
    </style>
    """,
    unsafe_allow_html=True,
)

try:
    destinations = load_destinations()
except Exception as exc:
    st.error(f"Gagal memuat dataset destinasi: {exc}")
    st.stop()

if "recommendations" not in st.session_state:
    st.session_state.recommendations = None
if "answers" not in st.session_state:
    st.session_state.answers = None
if "preference_vector" not in st.session_state:
    st.session_state.preference_vector = None
if "route_result" not in st.session_state:
    st.session_state.route_result = None
if "nav_page" not in st.session_state:
    st.session_state.nav_page = "Beranda"
if "pending_page" not in st.session_state:
    st.session_state.pending_page = None

# Terapkan perpindahan halaman sebelum widget navigasi dibuat.
if st.session_state.pending_page is not None:
    st.session_state.nav_page = st.session_state.pending_page
    st.session_state.pending_page = None

with st.sidebar:
    st.title("🧭 Ke Malang Yuk")
    st.caption("Rekomendasi wisata dengan Euclidean Distance")
    page = st.radio(
        "Navigasi",
        ["Beranda", "Kuesioner", "Hasil Rekomendasi", "Detail Perhitungan", "Tentang Metode"],
        key="nav_page",
        label_visibility="collapsed",
    )
    st.divider()
    st.caption("Versi kedua • Euclidean Distance • 8 dimensi preferensi")


if page == "Beranda":
    st.markdown(
        """
        <div class="hero">
          <h1>Temukan Wisata Malang yang Paling Sesuai 🧭</h1>
          <p>Isi preferensi wisata, ukur kedekatan profil menggunakan Euclidean Distance, lalu lihat rute dari Terminal Arjosari atau Stasiun Malang Kota Baru.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Destinasi", len(destinations))
    c2.metric("Dimensi keyword", len(KEYWORDS))
    c3.metric("Titik awal", len(STARTING_POINTS))

    st.subheader("Bagaimana sistem bekerja?")
    steps = st.columns(4)
    step_data = [
        ("01", "Isi kuesioner", "Beri nilai minat untuk 8 keyword."),
        ("02", "Bentuk vektor", "Jawaban dan profil destinasi dinormalisasi ke 0–1."),
        ("03", "Hitung jarak", "Euclidean Distance dihitung untuk setiap destinasi."),
        ("04", "Lihat rekomendasi", "Jarak terkecil menjadi rekomendasi teratas."),
    ]
    for col, (number, title, detail) in zip(steps, step_data):
        with col:
            st.markdown(f"### {number}")
            st.markdown(f"**{title}**")
            st.caption(detail)

    st.subheader("10 destinasi dalam prototipe")
    st.dataframe(
        destinations[["name", "address"]].rename(columns={"name": "Destinasi", "address": "Alamat"}),
        hide_index=True,
        use_container_width=True,
    )
    st.info("Mulai dari menu **Kuesioner** pada panel navigasi.")

elif page == "Kuesioner":
    st.title("Kuesioner Preferensi Wisata")
    st.markdown("### Petunjuk Pengisian")

    st.write(
        "Sebelum mengisi kuesioner, silakan perhatikan "
        "skala penilaian berikut. Pilih angka yang paling "
        "sesuai dengan tingkat ketertarikan Anda terhadap "
        "setiap pernyataan."
    )

    st.markdown("""
    | Skor | Tingkat Ketertarikan |
    |:---:|---|
    | **1** | Sangat Tidak Tertarik |
    | **2** | Tidak Tertarik |
    | **3** | Netral |
    | **4** | Tertarik |
    | **5** | Sangat Tertarik |
    """)

    st.caption(
        "Gunakan skala tersebut untuk menjawab seluruh "
        "pertanyaan yang tersedia."
    )

    with st.form("euclidean_preference_form"):
        answers: dict[str, int] = {}
        for item in KEYWORDS:
            answers[item["code"]] = st.slider(
                f"{item['code']} — {item['name']}",
                min_value=1,
                max_value=5,
                value=3,
                step=1,
                help=item["question"],
                key=f"euclidean_slider_{item['code']}",
            )
            st.caption(item["question"])
        submitted = st.form_submit_button("Hitung Rekomendasi", type="primary", use_container_width=True)

    if submitted:
        try:
            recs, preference = calculate_recommendations(destinations, answers)
            st.session_state.recommendations = recs
            st.session_state.answers = answers
            st.session_state.preference_vector = preference
            st.session_state.all_preferences_minimum = all(value == 1 for value in answers.values())
            st.session_state.route_result = None
            st.session_state.pending_page = "Hasil Rekomendasi"
            st.rerun()
        except Exception as exc:
            st.error(f"Perhitungan gagal: {exc}")

elif page == "Hasil Rekomendasi":
    st.title("Hasil Rekomendasi, Peta Wisata, dan Rute Perjalanan")
    recs = st.session_state.recommendations

    if recs is None:
        st.info("Anda belum mengisi kuesioner. Anda tetap dapat melihat peta seluruh destinasi dan mencoba rute perjalanan. Isi kuesioner untuk memperoleh peringkat rekomendasi personal.")
    else:
        if st.session_state.get("all_preferences_minimum", False):
            st.warning("Semua preferensi Anda bernilai 1 (sangat tidak tertarik). Sistem tetap menghitung jarak, tetapi hasil perlu ditafsirkan hati-hati karena belum menunjukkan minat positif terhadap destinasi.")

        st.subheader("1. Hasil rekomendasi")
        top_n = st.slider("Jumlah rekomendasi yang ditampilkan", 3, min(10, len(recs)), 5, key="euclidean_top_n")
        st.caption("Destinasi diurutkan dari jarak Euclidean terkecil. Indeks kemiripan hanya visualisasi tambahan, bukan probabilitas kunjungan.")
        for _, row in recs.head(top_n).iterrows():
            with st.container(border=True):
                left, right = st.columns([4, 1])
                with left:
                    st.subheader(f"#{int(row['rank'])} — {row['name']}")
                    st.write(row["description"])
                    st.caption(row["address"])
                    matched = [KEY_NAMES[c] for c in KEY_COLS if float(row[c]) >= 2]
                    st.write("**Keyword yang memiliki skor destinasi sedang/tinggi:** " + (", ".join(matched) if matched else "Tidak ada pada profil awal"))
                with right:
                    st.metric("Jarak Euclidean", f"{row['euclidean_distance']:.4f}")
                    st.metric("Indeks kemiripan", f"{row['similarity_percent']:.1f}%")

        st.subheader("Perbandingan jarak seluruh destinasi")
        chart_data = recs.set_index("name")[["euclidean_distance"]].rename(columns={"euclidean_distance": "Jarak Euclidean"})
        st.bar_chart(chart_data)
        with st.expander("Lihat tabel peringkat lengkap"):
            table = recs[["rank", "name", "euclidean_distance", "similarity_percent"]].copy()
            table.columns = ["Peringkat", "Destinasi", "Jarak Euclidean", "Indeks kemiripan (%)"]
            st.dataframe(table, hide_index=True, use_container_width=True)

    st.divider()
    st.subheader("2. Peta seluruh destinasi wisata")
    st.write("Marker biru menunjukkan titik awal perjalanan, sedangkan marker hijau menunjukkan destinasi wisata.")
    st_folium(make_overview_map(destinations), height=560, use_container_width=True, returned_objects=[])
    st.caption("Peta menggunakan OpenStreetMap. Koordinat destinasi merupakan titik referensi awal dan perlu diperiksa kembali sebelum kunjungan.")

    st.divider()
    st.subheader("3. Rute perjalanan menuju destinasi")
    if recs is not None:
        route_options = recs["name"].tolist()
        route_default = route_options[0]
        st.caption("Destinasi pada pilihan rute diurutkan berdasarkan rekomendasi Euclidean Distance.")
    else:
        route_options = destinations["name"].tolist()
        route_default = route_options[0]

    route_col1, route_col2 = st.columns(2)
    with route_col1:
        selected_start = st.selectbox("Pilih titik awal perjalanan", list(STARTING_POINTS.keys()), key="combined_route_start")
    with route_col2:
        current_route_choice = st.session_state.get("combined_route_destination")
        route_index = route_options.index(current_route_choice) if current_route_choice in route_options else route_options.index(route_default)
        selected_destination = st.selectbox(
            "Pilih destinasi tujuan",
            route_options,
            index=route_index,
            key="combined_route_destination",
        )

    if st.button("Tampilkan Rute", type="primary", use_container_width=True, key="combined_show_route"):
        destination_row = destinations.loc[destinations["name"] == selected_destination].iloc[0]
        start_point = STARTING_POINTS[selected_start]
        end_lat, end_lon = float(destination_row["latitude"]), float(destination_row["longitude"])
        route_data = None
        route_error = None
        try:
            with st.spinner("Mengambil rute berkendara dari layanan OSRM..."):
                route_data = get_driving_route(start_point["latitude"], start_point["longitude"], end_lat, end_lon)
        except (requests.RequestException, RuntimeError, KeyError, ValueError) as exc:
            route_error = str(exc)
        st.session_state.route_result = {
            "start_name": selected_start,
            "destination_name": selected_destination,
            "route_data": route_data,
            "error": route_error,
        }

    saved_route = st.session_state.route_result
    if saved_route is not None:
        saved_destination = destinations.loc[destinations["name"] == saved_route["destination_name"]].iloc[0]
        saved_start = STARTING_POINTS[saved_route["start_name"]]
        saved_route_data = saved_route["route_data"]
        st.markdown(f"**{saved_route['start_name']} → {saved_route['destination_name']}**")

        if saved_route_data:
            metric1, metric2 = st.columns(2)
            metric1.metric("Jarak rute jalan", format_distance(saved_route_data["distance"]))
            metric2.metric("Estimasi durasi", format_duration(saved_route_data["duration"]))
            st.success("Rute berkendara berhasil ditemukan.")
        else:
            straight_distance = haversine_km(
                saved_start["latitude"], saved_start["longitude"],
                float(saved_destination["latitude"]), float(saved_destination["longitude"]),
            )
            st.warning(
                "Layanan rute jalan sedang tidak dapat diakses. Peta tetap menampilkan titik awal dan tujuan. "
                f"Jarak garis lurus sekitar {straight_distance:.2f} km (bukan jarak jalan). "
                f"Detail: {saved_route['error']}"
            )

        st_folium(
            make_route_map(saved_route["start_name"], saved_destination, saved_route_data),
            height=540,
            use_container_width=True,
            returned_objects=[],
        )
        maps_url = (
            "https://www.google.com/maps/dir/?api=1"
            f"&origin={saved_start['latitude']},{saved_start['longitude']}"
            f"&destination={float(saved_destination['latitude'])},{float(saved_destination['longitude'])}"
            "&travelmode=driving"
        )
        st.link_button("Buka petunjuk arah di Google Maps", maps_url, use_container_width=True)
        st.caption("Catatan: OSRM publik menghasilkan rute berkendara berdasarkan profil routing-nya. Rute dapat berbeda dari Google Maps dan tidak menjamin jarak jalan minimum secara matematis.")

elif page == "Detail Perhitungan":
    st.title("Detail Perhitungan Euclidean Distance")
    recs = st.session_state.recommendations
    preference = st.session_state.preference_vector
    if recs is None or preference is None:
        st.info("Isi kuesioner terlebih dahulu untuk melihat vektor preferensi dan detail perhitungan.")
    else:
        selected_name = st.selectbox("Pilih destinasi untuk diperiksa", recs["name"].tolist())
        selected_row = recs.loc[recs["name"] == selected_name].iloc[0]
        detail = calculation_detail(selected_row, preference)
        st.markdown("**Vektor preferensi responden**")
        st.code("P = (" + ", ".join(f"{preference[c]:.2f}" for c in KEY_COLS) + ")")
        profile = destination_vector(selected_row)
        st.markdown("**Vektor karakteristik destinasi (setelah normalisasi)**")
        st.code("D = (" + ", ".join(f"{profile[c]:.2f}" for c in KEY_COLS) + ")")
        st.dataframe(detail.style.format({
            "Preferensi responden": "{:.3f}",
            "Profil destinasi": "{:.3f}",
            "Selisih": "{:.3f}",
            "Selisih kuadrat": "{:.4f}",
        }), hide_index=True, use_container_width=True)
        sum_squared = float(detail["Selisih kuadrat"].sum())
        distance = math.sqrt(sum_squared)
        st.latex(r"d(P,D)=\sqrt{\sum_{i=1}^{8}(p_i-d_i)^2}")
        st.latex(rf"d(P,D)=\sqrt{{{sum_squared:.6f}}}={distance:.6f}")
        st.metric("Jarak Euclidean hasil perhitungan", f"{distance:.6f}")
        st.caption("Nilai terkecil menunjukkan profil destinasi yang paling dekat dengan vektor preferensi responden.")

elif page == "Tentang Metode":
    st.title("Metode Euclidean Distance")
    st.subheader("1. Representasi vektor preferensi")
    st.write("Setiap responden mempunyai delapan nilai preferensi. Jawaban skala Likert 1–5 dinormalisasi menjadi koordinat 0–1:")
    st.latex(r"p_i=\frac{r_i-1}{4}")

    st.subheader("2. Representasi vektor destinasi")
    st.write("Setiap destinasi diberi skor karakteristik 0–3 pada delapan keyword. Skor tersebut dinormalisasi ke rentang 0–1:")
    st.latex(r"d_i=\frac{x_i}{3}")

    st.subheader("3. Menghitung jarak Euclidean")
    st.write("Kedua vektor dibandingkan dalam ruang berdimensi delapan (R⁸). Jarak terkecil menunjukkan profil destinasi yang paling dekat dengan preferensi responden:")
    st.latex(r"\boxed{d(P,D)=\sqrt{\sum_{i=1}^{8}(p_i-d_i)^2}}")

    st.subheader("4. Sifat metrik")
    st.markdown(
        r"- **Non-negatif:** \(d(P,Q)\geq 0\).\n"
        r"- **Identitas:** \(d(P,Q)=0\) jika dan hanya jika \(P=Q\).\n"
        r"- **Simetri:** \(d(P,Q)=d(Q,P)\).\n"
        r"- **Ketaksamaan segitiga:** \(d(P,R)\leq d(P,Q)+d(Q,R)\)."
    )

    st.subheader("5. Indeks kemiripan untuk tampilan")
    st.write("Aplikasi juga menampilkan indeks kemiripan 0–100 sebagai bantuan interpretasi. Nilai ini bukan probabilitas dan tidak digunakan untuk menentukan peringkat.")
    st.latex(r"I=\left(1-\frac{d(P,D)}{\sqrt{8}}\right)\times 100\%")

    st.subheader("6. Interpretasi dan batasan")
    st.markdown(
        "- Peringkat rekomendasi ditentukan dengan **mengurutkan jarak dari yang terkecil**.\n"
        "- Semua delapan dimensi memiliki kontribusi yang sama dalam Euclidean Distance standar.\n"
        "- Skor karakteristik destinasi pada CSV merupakan penilaian awal prototipe, bukan hasil survei empiris atau penilaian resmi.\n"
        "- Hasil rekomendasi bergantung pada kualitas pertanyaan dan validitas skor destinasi.\n"
        "- Jarak Euclidean di sini mengukur kemiripan preferensi, bukan jarak geografis. Rute perjalanan dihitung terpisah menggunakan OSRM."
    )

    st.subheader("7. Memperbarui dataset")
    st.write("Edit `data/destinations.csv`. Kolom K1–K8 harus berisi skor 0–3, sedangkan latitude dan longitude harus berupa koordinat desimal yang valid.")

st.sidebar.divider()
st.sidebar.caption("Prototipe akademik • Kota Malang • Euclidean Distance")
