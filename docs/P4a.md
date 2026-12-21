# Praktik 4a — Keamanan

API memakai JWT RS256 dengan validasi signature, issuer, audience, iat, dan exp. Access token berlaku 15 menit. Password pengguna disimpan sebagai bcrypt hash di PostgreSQL. Role petugas, supervisor, dan admin tersedia; petugas dibatasi ke wilayah pada klaim token, sedangkan admin dapat melihat seluruh wilayah.

Push menolak stasiun tidak dikenal dengan status invalid_station dan stasiun di luar wilayah dengan forbidden. officer_id ditetapkan dari klaim sub, bukan body klien. Pull difilter berdasarkan wilayah pengguna. Endpoint measurements juga memeriksa kepemilikan wilayah untuk mencegah BOLA.

TLS diterminasi di Caddy pada port 8443. Port API 8000 tidak dipublikasikan ke host. Endpoint /metrics tidak diteruskan Caddy ke luar. Kunci JWT dan sertifikat harus dibuat lokal dan tidak di-commit.

## Akun lab

api/db/002_users.sql membuat tiga akun uji: petugas.ib, petugas.su, dan admin. Password contoh di SQL hanya untuk lingkungan praktikum lokal; jangan gunakan pada deployment publik. Skrip login membaca LOGIN_USERNAME dan LOGIN_PASSWORD dari environment, bukan menyimpan kredensial di skrip.

## Menjalankan

```bash
cp deploy/.env.example deploy/.env
# edit deploy/.env and set DB_PASSWORD plus GRAFANA_PASSWORD
bash scripts/gen_keys.sh
bash scripts/gen_certs.sh
docker compose --env-file deploy/.env -f deploy/docker-compose.yml up -d --build
bash scripts/apply_users.sh
export LOGIN_USERNAME=petugas.ib
read -r -s -p "Password akun lab: " LOGIN_PASSWORD; echo
export LOGIN_PASSWORD
TOKEN=$(bash scripts/login.sh)
```

Uji TLS dari host dengan curl --cacert "$(mkcert -CAROOT)/rootCA.pem" https://localhost:8443/health/live. Perintah git log --all -- deploy/secrets harus kosong.

## Uji keamanan

```bash
cd api
pip install -r requirements-dev.txt
DATABASE_URL=postgresql://musiwatch:DB_PASSWORD@localhost:5432/musiwatch pytest -q
```

Threat model STRIDE: Spoofing ditangani login dan JWT RS256; Tampering ditangani TLS dan validasi payload; Repudiation mendapat request ID pada log (belum audit log tahan manipulasi); Information disclosure dicegah filter wilayah; Denial of service dibatasi ukuran batch dan query, tetapi rate limiting belum ada; Elevation of privilege dicegah dengan role/region dari klaim JWT, bukan body.

Pemetaan MASVS: AUTH — token singkat dan validasi klaim; NETWORK — TLS; STORAGE — TokenStore.kt mengenkripsi token AES-GCM dengan Android Keystore dan AuthInterceptor.kt menyisipkan bearer token. Branch P3 tidak memiliki Gradle project atau AndroidManifest.xml, jadi komponen Kotlin dan network_security_config.xml sudah disediakan tetapi belum bisa di-wire/build. Pada manifest aplikasi yang ada, tambahkan android:allowBackup="false" dan android:networkSecurityConfig="@xml/network_security_config"; ubah BASE_URL klien ke https://10.0.2.2:8443.

Login username/password langsung adalah simplifikasi lab, bukan pola produksi. Produksi sebaiknya memakai OAuth Authorization Code + PKCE S256 melalui identity provider; jangan memakai ROPC. Refresh-token rotation, revocation, rate limiting login, dan audit log tahan manipulasi belum diterapkan.

Sumber dan bantuan: implementasi disusun dengan bantuan ChatGPT berdasarkan Modul Praktikum FSK4110 Revisi 2.
