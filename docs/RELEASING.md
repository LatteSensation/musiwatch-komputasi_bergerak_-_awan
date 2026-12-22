# Prosedur Rilis MusiWatch

## Prasyarat rilis

- Semua perubahan sudah ditinjau pada pull request.
- Job lint/test lulus.
- Build image lolos gate Grype untuk kerentanan `critical` yang memiliki perbaikan.
- Job staging lulus: rollout PostgreSQL/API, readiness, dan pemeriksaan HTTP 401 untuk endpoint terlindungi.
- SBOM dan provenance tersedia pada image yang diterbitkan.
- Changelog diperbarui dan worksheet rilis dilengkapi dengan tautan run serta bukti aktual.

## Membuat rilis

1. Pastikan branch rilis berisi perubahan yang telah disetujui dan workflow normal lulus.
2. Perbarui bagian versi dan tanggal pada `CHANGELOG.md`.
3. Buat tag versi pada commit yang benar-benar sudah diverifikasi:

   ```bash
   git fetch origin
   git checkout main
   git pull --ff-only
   git tag -a v0.5.0 -m "MusiWatch v0.5.0"
   git push origin v0.5.0
   ```

4. Simpan tautan run CI, digest image, ringkasan Grype, SBOM, dan provenance di catatan rilis.

Tag tidak boleh dibuat dari commit yang belum lulus staging. Jangan menyalin angka hasil uji dari run lain.

## Kriteria lulus staging

- Deployment `db` dan `musiwatch-api` mencapai kondisi Available.
- `GET /health/ready` menghasilkan HTTP 200 dan status database ready.
- `GET /v1/stations` tanpa token menghasilkan HTTP 401.
- Image menggunakan tag SHA commit yang sama dari build hingga staging.
- Tidak ada kerentanan critical yang sudah memiliki perbaikan pada gate Grype.
- Diagnostik pod dan log tersedia bila salah satu langkah gagal.

## Rollback aplikasi

1. Periksa versi dan riwayat: `kubectl rollout history deployment/musiwatch-api`.
2. Jalankan `kubectl rollout undo deployment/musiwatch-api`.
3. Tunggu `kubectl rollout status deployment/musiwatch-api --timeout=180s`.
4. Verifikasi readiness, endpoint terlindungi, dan versi image yang aktif.
5. Catat waktu mulai, waktu pulih, revision, penyebab, dan tindakan pencegahan.

Untuk latihan terkontrol pada kind lokal, gunakan `./scripts/rollback_demo.sh`. Skrip membangun versi baik dan versi rusak, menguji kegagalan readiness, lalu mengukur waktu pemulihan aktual.

## Kebijakan migrasi database: expand-contract

Perubahan skema harus kompatibel dengan versi aplikasi lama dan baru selama rolling deployment.

1. **Expand:** tambahkan tabel/kolom/indeks baru secara kompatibel; hindari rename atau drop pada tahap ini.
2. Deploy aplikasi yang dapat membaca format lama dan baru, serta mulai menulis format baru bila aman.
3. Migrasikan data secara bertahap dan verifikasi jumlah/validitas data.
4. Setelah semua instance lama tidak digunakan dan rollback ke versi lama tidak lagi diperlukan, lakukan **contract**: hapus kolom/tabel lama pada rilis terpisah.
5. Backup dan uji pemulihan sebelum migrasi destruktif. Rollback aplikasi tidak otomatis membatalkan perubahan database; gunakan migrasi maju yang kompatibel atau pemulihan backup yang telah diuji.

Setiap migrasi harus idempotent, diberi versi, ditinjau, dan memiliki rencana pemulihan tersendiri.
