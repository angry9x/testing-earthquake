# Dashboard gempa USGS

Aplikasi Streamlit membaca data PostgreSQL Supabase melalui Session Pooler. Filter tanggal memakai UTC dan mencakup kedua tanggal. Grafik menghitung seluruh rentang, sedangkan peta dan tabel menampilkan maksimal 1.000 kejadian terbaru. Cache data berlaku lima menit.

## Deploy dari GitHub

1. Letakkan `app.py` dan `requirements.txt` di root repo GitHub. Sertakan `.gitignore` dan `.streamlit/secrets.example.toml` sebagai contoh. Jangan unggah file Secrets asli.
2. Di [Streamlit Community Cloud](https://share.streamlit.io/), pilih Create app, repo, branch yang berisi kode, dan main file `app.py`.
3. Buka Advanced settings → Secrets. Salin isi `.streamlit/secrets.example.toml` ke sana. Sesuaikan kelima nilai dengan Session Pooler di Supabase Connect. Isi password database langsung di Streamlit. Gunakan format TOML tanpa header bagian. Kredensial Colab tidak otomatis tersalin.
4. Pilih Deploy. Pastikan tabel `public.earthquakes_clean` dan `public.pipeline_audit_log` tersedia. Untuk deployment publik, gunakan role database khusus dengan akses baca dan kebijakan RLS yang mengizinkan SELECT pada kedua tabel. Sesuaikan user dan password pooler untuk role itu.
5. Cocokkan jumlah kejadian dengan periode yang sama di database. Bila kredensial berubah, perbarui Secrets lalu reboot aplikasi.

## Uji lokal

Salin contoh ke `.streamlit/secrets.toml`, isi nilai lokal, lalu jalankan dari root proyek dalam environment Python aktif.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Dashboard menggunakan koneksi PostgreSQL. API key Supabase tidak diperlukan. Jalankan proses ETL secara terpisah di Colab. PySpark dan Java hanya diperlukan untuk ETL.

[Panduan Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management) · [Koneksi Supabase](https://supabase.com/docs/guides/database/connecting-to-postgres)
