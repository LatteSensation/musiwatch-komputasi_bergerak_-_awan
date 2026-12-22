# MusiWatch — Komputasi Bergerak dan Awan

Repositori praktikum FSK4110 untuk API MusiWatch, autentikasi JWT, sinkronisasi data offline-first, observability, dan deployment container.

## Persyaratan

- Docker Engine dan Docker Compose v2
- Python 3.12 dan pip (untuk lint/test lokal)
- OpenSSL
- Git
- Untuk TLS lokal: mkcert
- Untuk demonstrasi rollback: kind dan kubectl

## Menjalankan layanan lokal

Jalankan perintah dari root repository.

1. Salin konfigurasi dan ganti password contoh dengan nilai acak yang kuat:

   ```bash
   cp deploy/.env.example deploy/.env
   ```

2. Buat pasangan kunci JWT dan sertifikat lokal:

   ```bash
   ./scripts/gen_keys.sh
   ./scripts/gen_certs.sh
   ```

   Skrip sertifikat membutuhkan `mkcert`. File rahasia di `deploy/secrets/`, `deploy/certs/`, dan `deploy/.env` diabaikan Git; jangan pernah commit file tersebut.

3. Mulai PostgreSQL dan tunggu sampai sehat:

   ```bash
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d db
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml ps
   ```

4. Buat tabel pengguna lab, lalu mulai seluruh layanan:

   ```bash
   ./scripts/apply_users.sh
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d
   ```

5. Periksa log dan status:

   ```bash
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml ps
   docker compose --env-file deploy/.env -f deploy/docker-compose.yml logs --tail=100 api
   ```

API berjalan di belakang Caddy pada `https://localhost:8443`. Endpoint readiness: `/health/ready`; liveness: `/health/live`. Prometheus dan Grafana hanya dipublikasikan ke loopback host sesuai konfigurasi Compose.

## Lint dan test

```bash
python -m pip install -r api/requirements.txt -r api/requirements-dev.txt
ruff check api
pytest -q api/tests
```

Test menggunakan TestClient dan fixture kunci sementara. CI juga menjalankan PostgreSQL nyata serta menerapkan skema sebelum pengujian.

## Pipeline CI/CD

Workflow `.github/workflows/ci-cd.yml` menjalankan lint/test pada push dan pull request. Pada push ke `main` atau `p5`, pipeline membangun image, menjalankan pemindaian Grype, menerbitkan image dengan tag SHA commit beserta SBOM/provenance, lalu menguji image tersebut di cluster kind sementara.

Image dipublikasikan ke GitHub Container Registry dengan nama huruf kecil:

```
ghcr.io/lattesensation/musiwatch-api:<commit-sha>
```

Jangan menggunakan tag `latest` untuk deployment yang perlu direproduksi. Deployment staging menggunakan image yang sama dengan SHA commit, bukan membangun ulang image di dalam cluster.

Untuk menghasilkan run gagal yang disengaja sebagai bukti worksheet, buka Actions → ci-cd → Run workflow, lalu pilih `test` atau `smoke` pada `failure_demo`. Pilihan `none` menjalankan alur normal. Run demo memang dirancang gagal pada gate yang dipilih; jangan gunakan mode tersebut untuk rilis.

## Demonstrasi rollback lokal

Pastikan Docker, kind, kubectl, dan OpenSSL tersedia:

```bash
./scripts/rollback_demo.sh
```

Skrip membuat cluster kind sementara, membangun image baik `v0.5.0` dan image demonstrasi rusak `v0.5.1`, memicu kegagalan readiness, lalu menjalankan `kubectl rollout undo`. Waktu pemulihan dicetak dari pengukuran aktual saat skrip dijalankan. Secara default cluster dihapus setelah selesai. Gunakan `KEEP_CLUSTER=1` untuk mempertahankannya guna inspeksi; pilih `CLUSTER_NAME` lain bila nama default sudah dipakai.

## Dokumen

- [Praktik 4A](docs/P4a.md)
- [Praktik 4B](docs/P4b.md)
- [Lembar kerja Praktik 5](docs/P5.md)
- [Prosedur rilis dan rollback](docs/RELEASING.md)
- [Changelog](CHANGELOG.md)

## Catatan keamanan

Kredensial dan kunci pada konfigurasi lab hanya untuk pengujian lokal. Ganti semua password sebelum penggunaan nyata, simpan secret melalui secret manager, dan jangan masukkan token, private key, file `.env`, atau sertifikat privat ke Git.
