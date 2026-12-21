# Praktik 4b — Observability dan uji beban

Middleware API menulis log JSON dengan rid, method, path, status, dan duration_ms. Request ID dari header x-request-id dipertahankan dan dikirim kembali pada response. Bila tidak ada, server membuat UUID baru.

Prometheus mengambil /metrics setiap 5 detik. Grafana memakai datasource Prometheus yang diprovision otomatis. Tiga panel RED:
1. Rate per endpoint: sum by (handler) (rate(http_requests_total[1m]))
2. Error ratio: sum(rate(http_requests_total{status="5xx"}[1m])) / sum(rate(http_requests_total[1m]))
3. p95 latency: histogram_quantile(0.95, sum by (le, handler) (rate(http_request_duration_seconds_bucket[1m])))

Prometheus dan Grafana hanya dipublish ke loopback host. API port 8000 tidak dipublikasikan ke host; Caddy membatasi akses luar dan memberi 404 untuk /metrics.

## Dataset dan eksperimen

api/db/seed_300k.sql menambahkan 300.000 pengukuran sintetis. api/db/explain_one_day.sql mencatat query plan; api/db/e2_create_index.sql membuat indeks komposit station/time. Endpoint summary memiliki mode n1 (query per hari) dan groupby (satu query agregasi).

Jalankan E1 tanpa indeks dan mode n1, E2 setelah indeks dibuat, lalu E3 dengan mode groupby. Perintah lengkap ada di scripts/run_experiments.md. Gunakan skenario k6 yang sama pada ketiga run.

## Hasil eksperimen

| Metrik | E1: N+1 tanpa indeks | E2: N+1 + indeks | E3: GROUP BY |
|---|---:|---:|---:|
| Throughput (req/s) | Belum diukur | Belum diukur | Belum diukur |
| p50 (ms) | Belum diukur | Belum diukur | Belum diukur |
| p95 (ms) | Belum diukur | Belum diukur | Belum diukur |
| p99 (ms) | Belum diukur | Belum diukur | Belum diukur |
| Error rate (%) | Belum diukur | Belum diukur | Belum diukur |
| CPU DB | Belum diukur | Belum diukur | Belum diukur |
| Threshold k6 | Belum diukur | Belum diukur | Belum diukur |

Isi angka dari e1.json, e2.json, e3.json dan docker stats. Jangan memakai angka perkiraan.

SLO awal yang diusulkan: availability 99% per rolling 30 hari dan p95 summary kurang dari 800 ms pada beban uji 20 VU. Alert bila error ratio di atas 1% selama 5 menit atau p95 di atas 800 ms selama 5 menit. Target ini perlu disesuaikan setelah baseline nyata tersedia.

Health checks: /health/live hanya memastikan proses API hidup dan tetap 200 saat database mati. /health/ready menjalankan SELECT 1; bila database tidak tersedia endpoint mengembalikan 503.

Sumber dan bantuan: implementasi disusun dengan bantuan ChatGPT berdasarkan Modul Praktikum FSK4110 Revisi 2. Dataset bersifat sintetis; angka performa wajib diambil dari uji lokal.
