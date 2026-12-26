<div align="center">
  <img src="logo.png" alt="Logo SelaKata" width="96" />
  <h1>SelaKata</h1>
  <p><b>Pemeriksa Ejaan, Kata Baku, Huruf Kapital, &amp; Tanda Baca Berbasis EYD V dan AI/NLP</b></p>
</div>

---

**SelaKata** adalah aplikasi web pemeriksa ejaan, kata baku, huruf kapital, dan tanda baca untuk tulisan akademik berbahasa Indonesia berdasarkan pedoman **EYD V**. Aplikasi ini menggabungkan pendekatan **rule-based** dengan model **NLP & Deep Learning** (**TF-IDF + Logistic Regression**, **BiLSTM**, serta eksperimen **IndoBERT**), dan mendukung unggah serta ekspor dokumen `.docx` tanpa merusak tata letak asli.

---

## Akses Online
## Akses Online

SelaKata bisa diakses secara online tanpa instalasi:

**[Buka SelaKata](https://selakata.erlitaal.my.id/)**

---

## Daftar Isi

- [Fitur Utama](#fitur-utama)
- [Arsitektur & Cara Kerja](#arsitektur--cara-kerja)
- [Struktur Proyek](#struktur-proyek)
- [Dataset](#dataset)
- [Penjelasan Notebook](#penjelasan-notebook)
- [Cara Menjalankan Secara Lokal](#cara-menjalankan-secara-lokal)
- [Cara Pemakaian](#cara-pemakaian)
- [Endpoint API Utama](#endpoint-api-utama)
- [Keterbatasan Aturan EYD V & Sistem](#keterbatasan-aturan-eyd-v--sistem)
- [Rencana Pengembangan Lanjutan](#rencana-pengembangan-lanjutan-roadmap)

---

## Fitur Utama

* **Tulis / Tempel Teks** — Periksa paragraf tugas, makalah, atau laporan langsung di browser tanpa perlu login.
* **Unggah Dokumen (`.docx` / `.txt`)** — Ekstraksi teks otomatis dari file Microsoft Word atau teks polos untuk langsung diperiksa.
* **Pemeriksaan Rule-Based EYD V** — Mendeteksi kesalahan kapitalisasi awal kalimat, tanda baca akhir kalimat, spasi berlebih sebelum tanda baca, serta kata tidak baku berdasarkan kamus CSV.
* **Deteksi AI / NLP** — Menandai kalimat yang berpotensi janggal atau perlu dicek ulang beserta skor keyakinan sistem.
* **Terapkan Perbaikan & Ekspor `.docx`** — Terapkan saran perbaikan per baris atau sekaligus, lalu unduh kembali dokumen Word dengan sorotan warna tanpa merusak format/tata letak asli.
* **Sidebar Navigasi Cepat** — Akses cepat ke Dashboard, Tulis/Tempel Teks, Unggah Dokumen, Unduh `.docx`, serta bagian Tentang & Keterbatasan.

---

## Arsitektur & Cara Kerja

1. **Rule-Based EYD V (`main.py` & `kata-baku-tidak-baku.csv`)**
   * Memeriksa huruf kapital di awal kalimat.
   * Memeriksa kelengkapan tanda baca akhir (`.`, `?`, `!`).
   * Mendeteksi spasi berlebih sebelum tanda baca.
   * Mengoreksi kata tidak baku dan pola `di-`/`ke-` yang terdaftar pada kamus CSV.
2. **Machine Learning & Deep Learning**
   * **TF-IDF + Logistic Regression (`ml_model.joblib`)** — Menilai pola kata dan frekuensi untuk mendeteksi kalimat yang berpotensi salah.
   * **Word Embedding + BiLSTM (`bilstm.keras`)** — Membaca urutan konteks kalimat dari dua arah.
   * **IndoBERT (`notebook/`)** — Eksplorasi klasifikasi/deteksi menggunakan model transformer bahasa Indonesia.
3. **Skor & Peran Sistem**
   * Skor dari gabungan model AI/NLP berfungsi sebagai **penanda awal (*early warning*)** untuk pengecekan manual. Keputusan akhir tetap berada di tangan penulis.

---

## Struktur Proyek

```text
selakata/
├── notebook/
│   ├── Erlita_Amelia_(1247050088)_...ipynb   # Notebook eksperimen IndoBERT (UTS)
│   └── selakata training.ipynb               # Notebook pelatihan model LR & BiLSTM
├── .gitignore
├── bilstm.keras                              # Model Deep Learning BiLSTM
├── Dockerfile                                # Konfigurasi container Docker
├── kata-baku-tidak-baku.csv                  # Kamus kata baku & tidak baku
├── landing.html                              # Antarmuka web utama (Landing + Dashboard + Tentang)
├── logo.png                                  # Logo SelaKata
├── main.py                                   # Server backend & endpoint API
├── mascot.png                                # Aset maskot SelaKata
├── meta.json                                 # Metadata model/konfigurasi
├── ml_model.joblib                           # Model Logistic Regression (TF-IDF)
└── requirements.txt                          # Daftar dependensi Python
```

---

## Dataset

File `kata-baku-tidak-baku.csv` diperoleh dari repositori [prodhokter/dataset-kbbi-indonesia](https://github.com/prodhokter/dataset-kbbi-indonesia).

* **Isi:** 1.453 pasangan kata tidak baku dan bentuk bakunya.
* **Kolom:** `salah` dan `benar`, dipisahkan titik koma (`;`), contoh: `praktek;praktik`.
* **Lisensi:** kompilasi repositori berlisensi MIT, Copyright (c) 2025 Ibnul Habib. Hak atas isi KBBI tetap milik pemilik aslinya.

Data latih model LR dan BiLSTM **bukan** dari CSV ini, melainkan data sintetis yang dibuat di dalam notebook pelatihan.

---

## Penjelasan Notebook

### 1. `selakata training.ipynb` (LR & BiLSTM)

Melatih ulang dua model yang dipakai `main.py`.

1. **Kamus & daftar kata tempat** — Ditulis langsung di notebook, untuk membuat contoh kesalahan.
2. **Praproses** — Menambahkan penanda EYD (huruf awal kapital/kecil, tanda baca akhir, spasi sebelum tanda baca), lalu membersihkan teks menjadi huruf kecil.
3. **Pembuatan data** — 30 kalimat rapi buatan manual ditambah 250 kalimat dari templat. Tiap kalimat dibuatkan versi salahnya (kapital, titik, spasi, `di`/`ke` digabung, atau kata tidak baku), total 560 data berlabel `0` (rapi) dan `1` (perlu diperbaiki).
4. **Pembagian data** — 80% latih (448) dan 20% uji (112).
5. **Model 1: TF-IDF + Logistic Regression** — Memakai n-gram kata (1–2) dan karakter (3–5).
6. **Model 2: BiLSTM** — *Embedding* 64 dimensi, BiLSTM 32 unit, panjang input maksimal 40 token, 8 *epoch*.
7. **Ensemble** — Rata-rata probabilitas kedua model, dengan ambang 0,5.
8. **Artefak** — Menyimpan `ml_model.joblib`, `bilstm.keras`, dan `meta.json`.

**Cara menjalankan:** buka di Google Colab, pilih **Runtime → Run all**, lalu salin ketiga file hasilnya ke folder `selakata/`.

### 2. `Erlita_Amelia_(1247050088)_...ipynb` (IndoBERT, UTS CPMK0502)

Eksperimen **CampusEYD Agent**, klasifikasi kalimat `Aman` (0) atau `Perlu Koreksi` (1) dengan `indobenchmark/indobert-base-p1`.

1. **Tokenisasi** — Menunjukkan bahwa `dikampus` terpecah menjadi `dika`, `##mp`, `##us`.
2. **Dataset** — 10 pasang kalimat salah dan benar: 16 data latih, 4 data evaluasi.
3. **Fine-tuning** — 8 *epoch*, *learning rate* `3e-5`, *batch size* 4.
4. **Hasil** — Akurasi evaluasi 1,00 dan *validation loss* akhir sekitar 0,031. Contoh kalimat dengan `utk` diberi peluang salah 0,92, sedangkan versi `untuk` 0,02.

> **Catatan:** akurasi tersebut hanya diukur pada 4 kalimat, sehingga belum menggambarkan performa di dunia nyata. Data LR dan BiLSTM juga sintetis, dengan pola yang mirip antara data latih dan uji.

---

## Cara Menjalankan Secara Lokal

### 1. Menggunakan Python (`venv`)

```bash
git clone https://github.com/pawlchief/selakata.git
cd selakata

python -m venv .venv
```

Aktifkan *virtual environment* sesuai sistem operasi:

```bash
# Windows (PowerShell)
.venv\Scripts\Activate.ps1

# Linux / macOS
source .venv/bin/activate
```

Instal dependensi, lalu jalankan server:

```bash
pip install -r requirements.txt
python main.py
```

Setelah server berjalan, buka browser dan akses alamat lokal yang ditampilkan di terminal (misalnya `http://127.0.0.1:8000` atau `http://localhost:8000`).

### 2. Menggunakan Docker

```bash
docker build -t selakata .
docker run -d -p 8000:8000 --name selakata-app selakata
```

*(Sesuaikan nomor port dengan konfigurasi di `Dockerfile` dan `main.py`.)*

---

## Cara Pemakaian

1. **Buka aplikasi** di browser, lalu masuk ke Dashboard.
2. **Masukkan teks** dengan salah satu cara:
   * Tulis atau tempel teks pada menu **Tulis/Tempel Teks**.
   * Unggah file `.docx` atau `.txt` pada menu **Unggah Dokumen**.
3. **Periksa teks** untuk menjalankan aturan EYD V dan model AI/NLP.
4. **Tinjau hasilnya.** Cek setiap saran perbaikan dan kalimat yang ditandai. Skor AI hanya penanda awal, jadi tetap periksa secara manual.
5. **Terapkan perbaikan** satu per satu atau sekaligus.
6. **Unduh dokumen** `.docx` yang sudah diperbaiki dan diberi sorotan warna.

---

## Endpoint API Utama

| Method | Endpoint | Fungsi |
|--------|----------|--------|
| `POST` | `/api/upload` | Menerima file `.docx` / `.txt` dan mengembalikan teks hasil ekstraksi |
| `POST` | `/api/check` | Memeriksa teks dengan aturan EYD V dan model AI/NLP |
| `POST` | `/api/export-docx` | Menerapkan perbaikan & sorotan pada file `.docx` asli lalu mengirimkannya untuk diunduh |

---

## Keterbatasan Aturan EYD V & Sistem

Saat ini SelaKata difokuskan sebagai **MVP pemeriksa EYD V mekanis dasar** yang aman untuk dokumen `.docx` dan istilah teknis. Beberapa keterbatasan yang masih ada:

### Keterbatasan Cakupan EYD V

1. **Tanda baca di tengah kalimat** — Belum mendeteksi kesalahan penempatan koma (mis. sebelum *sehingga*, *tetapi*, *sedangkan*, maupun setelah kata penghubung antarkalimat), titik dua, titik koma, tanda pisah, dan tanda kutip.
2. **Kata depan (*di-*, *ke-*, *dari-*) secara kontekstual** — Hanya menangkap pola yang ada di kamus CSV (mis. *dikampus* → *di kampus*). Belum bisa membedakan sendiri apakah *di-* pada kata baru merupakan imbuhan pasif atau penunjuk tempat/waktu.
3. **Huruf kapital di tengah kalimat** — Hanya merapikan huruf kapital di awal kalimat. Belum mendeteksi penulisan nama orang, gelar, nama tempat/geografis, instansi, bulan, hari, atau singkatan resmi.
4. **Penulisan huruf miring (*italic*)** — Belum menandai istilah asing, bahasa daerah, atau judul buku/jurnal yang seharusnya dicetak miring sesuai EYD V.
5. **Penulisan angka, bilangan, dan satuan** — Belum memeriksa aturan penulisan angka vs. huruf (mis. bilangan satu/dua kata), tanda titik/koma pada desimal & ribuan, atau spasi pada satuan (mis. `5 cm` vs `5cm`).
6. **Imbuhan, partikel, kata ulang, & bentuk terikat** — Belum mencakup aturan partikel (*-lah*, *-kah*, *pun*), tanda hubung (`-`) pada kata ulang, maupun bentuk terikat (*non-*, *pasca-*, *sub-*, *antar-*).
7. **Kata baku di luar kamus CSV** — Kata tidak baku yang belum terdaftar di `kata-baku-tidak-baku.csv` tidak akan diperbaiki otomatis oleh sistem *rule-based*.

### Keterbatasan Teknis & Dataset

1. **Pengecualian istilah teknis** — Teks yang mengandung *path* folder (mis. `client/`), URL, kode program, atau ekstensi file (`.docx`, `.xlsx`) sengaja dilewati agar tidak dianggap salah eja atau ikut berubah.
2. **Elemen dokumen `.docx` yang belum terbaca** — Pemeriksaan berfokus pada paragraf teks utama. Teks di dalam gambar, *header/footer*, atau kotak teks (*text box*) belum ikut diperiksa.
3. **Karakteristik dataset latih** — Sebagian data latih pada notebook masih menggunakan data sintetis/simulasi untuk melatih variasi kesalahan, sehingga performanya pada dokumen dunia nyata yang sangat panjang atau penuh istilah khusus masih dapat terus ditingkatkan.

---

## Rencana Pengembangan Lanjutan (*Roadmap*)

- [ ] **Perluasan Aturan EYD V** — Menambahkan aturan tanda baca tengah kalimat (terutama penggunaan koma), kapitalisasi entitas (nama orang/tempat/instansi via NER), penulisan angka & satuan, serta bentuk terikat dan kata ulang.
- [ ] **Pembedaan Imbuhan vs. Kata Depan Berbasis Konteks** — Mengintegrasikan POS *tagging* atau model transformer (IndoBERT) yang di-*fine-tune* khusus untuk membedakan `di-` pasif dan `di` preposisi secara otomatis.
- [ ] **Deteksi Istilah Asing (*Italic*)** — Mengenali kata serapan/istilah bahasa Inggris yang belum dibakukan agar dapat diberi saran cetak miring secara otomatis.
- [ ] **Perluasan Kamus KBBI & Dataset Nyata** — Memperkaya `kata-baku-tidak-baku.csv` dan menggabungkannya dengan korpus dokumen akademik asli berbahasa Indonesia (skripsi, makalah, jurnal).
- [ ] **Dukungan Penuh Elemen `.docx`** — Menambahkan pembacaan dan pemeliharaan format untuk *header*, *footer*, tabel, catatan kaki (*footnote*), serta teks di dalam kotak teks.
- [ ] **Integrasi Mode Cek Cepat & Riwayat** — Menambahkan kembali opsi inspeksi mendalam per kalimat (perbandingan skor LR, BiLSTM, dan IndoBERT) serta fitur ekspor laporan ringkasan kesalahan (PDF/CSV).