# IDX Swing Screener — GitHub Pages Prototype v0.1.0

**Prototype website interaktif untuk penelitian swing trading saham BEI, berbasiskan BAB 1–8 dan Development Step 1.**

> ⚠️ **SELURUH DATA PADA VERSI INI SINTETIS.** Semua harga DEMO_A–DEMO_E, nilai "IHSG", return, indikator, dan hasil screener **bukan data BEI yang sebenarnya**, **bukan rekomendasi transaksi**, dan **tidak terhubung ke broker atau data real-time**. DEMO_A sengaja dibuat mengikuti skenario breakout untuk menguji fungsi filter. Data demo tidak mengikuti fraksi harga dan kalender resmi BEI. Jangan gunakan untuk trading.

## A. Apa yang sudah ada?

- **Market Dashboard:** grafik IHSG sintetis, market breadth EMA20/EMA50, dan ringkasan 5 ticker sintetis.
- **Stock Screener:** filter RVOL, ADTV, RSI, distance EMA20, breakout, RS20 vs IHSG; status PASS/FAIL dan penjelasan masing-masing filter.
- **Stock Detail:** grafik Close, EMA20, EMA50 untuk 30/60/90 sesi.
- **Trade Risk Calculator:** ATR stop, target R, lot 100 lembar, budget risiko, fee, slippage, net reward/risk, dan peringatan jika <1,5R.
- **Python generator:** memvalidasi CSV Step 1, menghitung indikator, lalu menghasilkan `data/site_data.json`.
- **Unit tests:** pengujian validator Step 1, RSI dan ATR Wilder, serta JSON hasil ekspor.

**Belum ada:** integrasi data BEI asli, corporate-action adjustment, kalender trading resmi, backtesting portofolio, order book, serta aplikasi trading otomatis.

## B. Cara mengunggah ke GitHub Pages

1. Buat repository baru di GitHub, misalnya **`idx-swing-screener`**.
2. Ekstrak paket ZIP yang diterima. Unggah **seluruh isi folder** `IDX_Swing_Screener_GitHub_Pages` ke **root** repository. Penting: `index.html` harus berada langsung di root repository, bukan tersembunyi di dalam folder tingkat kedua.
3. Commit semua file (termasuk `data/site_data.json`, folder `js/` dan `assets/`).
4. Buka **Settings → Pages → Build and deployment**.
5. Di **Source**, pilih **Deploy from a branch**.
6. Pilih branch **`main`** dan folder **`/(root)`**, kemudian **Save**.
7. Setelah publikasi selesai, buka alamat **`https://USERNAME.github.io/idx-swing-screener/`** (ganti USERNAME dan nama repository sesuai milik Anda).

Instruksi resmi: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site

GitHub Pages menyediakan hosting static untuk HTML, CSS, JavaScript. **Python tidak dijalankan di server GitHub Pages**. Hasil Python diproses sebelumnya dan disimpan menjadi JSON dalam repository.

## C. Menjalankan di laptop tanpa GitHub

Jalankan dari folder proyek:

```bash
python -m http.server 8000
```

Kemudian buka `http://localhost:8000/`.

> Jangan hanya membuka `index.html` melalui `file://` karena browser dapat memblokir permintaan `fetch()` untuk JSON lokal.

## D. Menjalankan / memperbarui Python Data Engine

Instal dependensi:

```bash
python -m pip install -r requirements.txt
```

Regenerasi JSON sintetis:

```bash
python python/prepare_site_data.py
```

Perintah tersebut membaca data demo awal:

- `python/prices_demo.csv`
- `python/ihsg_demo.csv`

Validator `idxscreener.validation` dari proyek Development Step 1 digunakan kembali. Generator menghitung **EMA20/50, slope, distance EMA20, RSI14 (Wilder), ROC5/20, RVOL20, ADTV20, ATR14 (Wilder), breakout 20D, CLR, RS Spread20 vs benchmark** dan menulis `data/site_data.json`.

Untuk mengunggah hasil baru ke GitHub Pages, **commit `data/site_data.json`** ke repository. Website akan menggunakan file JSON yang telah diterbitkan.

### Menjalankan tes

```bash
python -m pytest -q
```

Tes dasar memastikan data sintetis tervalidasi, rumus RSI/ATR kasus sederhana tepat, DEMO_A lolos default filter, dan JSON ekspor valid.

## E. Struktur proyek

```text
idx-swing-screener/
├── index.html              # Halaman website (Github Pages)
├── assets/style.css        # Desain responsive
├── js/app.js               # Filter, grafik SVG, risiko di browser
├── data/site_data.json     # Output hasil perhitungan Python
├── python/
│   ├── prepare_site_data.py
│   ├── prices_demo.csv
│   ├── ihsg_demo.csv
│   └── idxscreener/       # Validator dan modul dari Step 1
├── tests/                  # Tes Python
├── pytest.ini
├── requirements.txt
└── .nojekyll
```

## F. Definisi rumus yang diimplementasikan

- `EMA20`, `EMA50`: `ewm(span=n, adjust=False, min_periods=n)`; menggunakan close pertama sebagai seed. Lakukan warm-up lebih panjang saat menggunakan data nyata.
- `RSI14`: average gain/loss pertama dari 14 perubahan harga, diikuti Wilder smoothing; 0 loss dan 0 gain menghasilkan RSI 50.
- `ATR14`: 14 True Range pertama sebagai seed, diikuti Wilder smoothing.
- `RVOL20(t) = Volume(t) / mean(Volume(t-20),...,Volume(t-1))`.
- `ADTV20(t)`: nilai transaksi rupiah rata-rata 20 sesi sebelumnya.
- `Resistance20(t)`: maksimum high 20 sesi sebelumnya (tidak memasukkan high hari t).
- `RS Spread20`: return harga saham 20 bar − return indeks benchmark 20 bar, dalam poin persentase.
- `CLR = (Close-Low)/(High-Low)`.
- Sinyal termasuk indikator hari t **baru tersedia setelah close hari t**. Website ini belum mensimulasikan entry/exit sebenarnya.

## G. Menggunakan data BEI aktual di masa depan

Data nyata **jangan langsung menggantikan nama atau angka demo tanpa memodifikasi pipeline**. Minimal dibutuhkan:

1. Sumber sah/berlisensi untuk OHLCV, trading value, IHSG, dan status perdagangan.
2. Kalender perdagangan BEI serta cakupan historis emiten yang benar.
3. Penyesuaian corporate action dan basis harga yang konsisten.
4. Validasi point-in-time dan versi laporan keuangan jika fundamental ditambahkan.
5. Pemodelan slippage, spread, suspensi, fraksi harga, ARB/ARA, dan kecukupan likuiditas sebelum backtesting.
6. Pengecekan hak **redistribusi data** karena GitHub Pages dapat bersifat publik.

Untuk riset sebenarnya, backtester harus menggunakan historical universe termasuk emiten yang telah delisting, dan mencegah look-ahead/survivorship bias.

## H. Rencana berikutnya

- **Step 2:** integrasi input data BEI yang valid + pengujian ulang indikator.
- **Step 3:** backtesting BRK_V1A/V1B/V1C dengan eksekusi portofolio.
- **Step 4:** unggah snapshot data EOD otomatis setelah legalitas sumber data dan kualitas pipeline diperiksa.

Status proyek: **prototype statis telah dibuat dan diuji dengan data simulasi; belum dipublikasikan di akun GitHub Anda.**
