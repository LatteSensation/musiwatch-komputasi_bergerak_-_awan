# Changelog

Perubahan penting proyek MusiWatch dicatat di sini.

## [Unreleased]

### Added
- Pipeline GitHub Actions untuk lint, test, build, pemindaian kerentanan, dan staging kind.
- Dependabot untuk pembaruan GitHub Actions dan dependensi Python.
- Manifest PostgreSQL staging dan pembuatan secret sementara.
- Demonstrasi rollback deployment berbasis kind.
- Dokumentasi alur kerja P5, rilis, dan penggunaan dari awal.

### Changed
- Konfigurasi Ruff dibuat eksplisit agar himpunan aturan lint stabil.
- Deployment API menggunakan dua replika dan request resource yang sesuai untuk runner kecil.
- Deployment API memasang JWT key dari Kubernetes Secret.

### Fixed
- Menyediakan tabel pengguna pada database staging melalui skrip init PostgreSQL.
