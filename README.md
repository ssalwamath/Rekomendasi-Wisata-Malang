# Ke Malang Yuk — Euclidean Distance

Aplikasi rekomendasi pariwisata Kota Malang berbasis Streamlit. Versi ini merupakan aplikasi kedua dan menggunakan **Euclidean Distance** (bukan Weighted Scoring) untuk mengurutkan sepuluh destinasi berdasarkan kedekatan profil destinasi dengan preferensi responden.

## Struktur proyek

```text
Ke-Malang-Yuk-Euclidean/
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── colab_launcher.ipynb
└── data/
    └── destinations.csv
```

## Fitur

- Kuesioner delapan keyword: Alam, Olahraga, Kuliner, Sejarah, Budaya, Fotografi, Hiburan, dan Edukasi.
- Normalisasi jawaban responden skala 1–5 menjadi 0–1.
- Normalisasi karakteristik destinasi skala 0–3 menjadi 0–1.
- Perhitungan Euclidean Distance di ruang berdimensi delapan.
- Pemeringkatan sepuluh destinasi dari jarak terkecil.
- Detail kontribusi setiap dimensi dan perhitungan jarak untuk satu destinasi.
- Peta destinasi, dua titik awal, dan rute berkendara dari OSRM.
- Pilihan titik awal Terminal Arjosari atau Stasiun Malang Kota Baru.

## Metode perhitungan

Untuk jawaban responden `r_i` pada skala 1–5, koordinat preferensi dinormalisasi dengan:

\[
p_i = \frac{r_i-1}{4}
\]

Untuk skor karakteristik destinasi `x_ij` pada skala 0–3, koordinat destinasi dinormalisasi dengan:

\[
d_{ij} = \frac{x_{ij}}{3}
\]

Jarak Euclidean antara preferensi responden `P` dan destinasi `D_j` adalah:

\[
D(P,D_j)=\sqrt{\sum_{i=1}^{8}(p_i-d_{ij})^2}
\]

Peringkat rekomendasi ditentukan dari nilai jarak terkecil ke terbesar. Karena setiap koordinat berada pada rentang 0–1, jarak maksimum dalam delapan dimensi adalah `sqrt(8)`.

Aplikasi juga menampilkan indeks kemiripan untuk membantu pembacaan hasil:

\[
I_j=\left(1-\frac{D(P,D_j)}{\sqrt{8}}\right)\times100\%
\]

Indeks kemiripan ini hanya informasi tambahan. **Pemeringkatan tetap ditentukan oleh jarak Euclidean terkecil**, bukan persentase kemiripan. Indeks ini bukan probabilitas seseorang akan mengunjungi destinasi.

## Jalankan secara lokal

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Upload ke repository GitHub baru

Buat repository terpisah, misalnya `Ke-Malang-Yuk-Euclidean`. Ekstrak ZIP proyek, lalu upload isi folder proyek ke root repository. Pastikan nama file dependensi tepat `requirements.txt` (jangan sampai menjadi `requirements (1).txt`) dan struktur CSV adalah `data/destinations.csv`.

## Deploy ke Streamlit Community Cloud

1. Buka https://share.streamlit.io/ dan login dengan GitHub.
2. Pilih **Create app**.
3. Pilih repository `Ke-Malang-Yuk-Euclidean`, branch `main`, dan main file `app.py`.
4. Klik **Deploy**.

## Jalankan melalui Google Colab

1. Upload `colab_launcher.ipynb` ke Google Colab.
2. Jalankan cell secara berurutan.
3. Masukkan URL repository GitHub yang berisi `app.py` pada root repository.
4. Notebook memasang requirements, menjalankan Streamlit, dan membuat tunnel sementara melalui LocalTunnel.

Link tunnel Colab tidak permanen dan aktif hanya selama sesi/tunnel berjalan.

## Data dan batasan

- Matriks skor keyword 0–3 dan koordinat sepuluh destinasi adalah data awal prototipe. Skor perlu divalidasi sebelum dipakai untuk penelitian atau publikasi.
- Semua delapan dimensi memiliki kontribusi setara dalam Euclidean Distance standar. Skor perlu berada pada skala yang sebanding; karena itu kedua vektor dinormalisasi ke 0–1.
- Jika seluruh jawaban responden bernilai 1, aplikasi tetap menghitung jarak, tetapi hasilnya perlu ditafsirkan hati-hati karena responden menyatakan tidak tertarik pada semua aspek.
- Koordinat destinasi dan titik awal merupakan titik referensi awal, perlu diperiksa kembali pada peta sebelum penggunaan lapangan. Alamat Museum Musik Indonesia khususnya perlu dikonfirmasi sebelum kunjungan.
- Peta menggunakan OpenStreetMap. Rute berkendara menggunakan server demo publik OSRM; server dapat membatasi permintaan atau tidak tersedia. OSRM memberi rute berdasarkan profil routing dan tidak menjamin jarak jalan minimum matematis atau sama dengan Google Maps.
- Euclidean Distance di aplikasi ini mengukur kemiripan preferensi di ruang fitur, **bukan jarak geografis**. Pencarian rute jalan merupakan proses terpisah.

## Memperbarui data destinasi

Edit `data/destinations.csv`:

- `latitude`, `longitude`: koordinat desimal.
- `K1`–`K8`: skor karakteristik destinasi dari 0 sampai 3.
- `name`, `address`, `description`: informasi destinasi.

Jangan mengubah nama kolom `K1`–`K8` tanpa memperbarui `app.py`.
