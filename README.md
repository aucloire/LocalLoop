# LocalLoop

LocalLoop adalah aplikasi mobile untuk menemukan kegiatan komunitas lokal, mendaftar sebagai peserta, serta mengelola kegiatan dan partisipasi sebagai penyelenggara. Proyek ini dikembangkan untuk mata kuliah Teknologi Sistem Terintegrasi (TST) dan Pengembangan Aplikasi Web dan Mobile (PWAM) di Institut Teknologi Bandung.

| Layanan | Alamat |
| --- | --- |
| API produksi | [localloop.stei.fun](https://localloop.stei.fun) |
| Dokumentasi API interaktif (Core) | [Swagger UI](https://localloop.stei.fun/docs) |
| Kesehatan Core | [/api/health](https://localloop.stei.fun/api/health) |
| Kesehatan integrasi | [/api/context/health](https://localloop.stei.fun/api/context/health) |
| Kode sumber | [GitHub](https://github.com/aucloire/LocalLoop) |

Endpoint kesehatan menunjukkan apakah layanan merespons, bukan jaminan bahwa seluruh layanan mitra tersedia. Data demonstrasi pada katalog bukan kanal registrasi resmi untuk kegiatan dunia nyata.

## Fitur

| Peserta | Penyelenggara |
| --- | --- |
| Discover dan Explore: pencarian serta filter kegiatan | Dashboard, daftar kegiatan, dan pengelolaan draf |
| Detail kegiatan, poster, dan penyimpanan kegiatan di perangkat | Pembuatan, publikasi, perubahan terkontrol, dan pembatalan kegiatan |
| Registrasi, daftar tunggu, dan pertanyaan minat opsional | Kapasitas, tenggat, daftar tunggu, dan pertanyaan minat |
| Riwayat partisipasi, konfirmasi ulang, dan notifikasi dalam aplikasi | Daftar peserta, permintaan konfirmasi ulang, serta pencatatan kehadiran |
| Profil dan pengaturan akun | Audience Insights dan Event Evidence berbasis agregat |

Penyelenggara dapat mencari fasilitas CourtSlot, melihat ketersediaan, mencari alamat melalui Geoapify, serta meminta asesmen lingkungan dan rekomendasi waktu dari AERIVA. Informasi ini bersifat referensi: LocalLoop tidak memesan fasilitas atau mengubah jadwal secara otomatis.

## Arsitektur

```mermaid
flowchart LR
    M[Expo / React Native] -->|HTTPS| G[Gateway Nginx]
    G -->|Core routes| C[Core FastAPI]
    G -->|/api/context/| I[Context FastAPI]
    C --> DB[(SQLite + poster files)]
    I -->|Validate JWT and read events| C
    I --> CS[CourtSlot]
    I --> A[AERIVA]
    I --> GEO[Geoapify]
    P[Partner services] -->|X-API-Key catalog| G
```

Core mengelola data dan aturan bisnis; layanan konteks terpisah membaca data Core dan memanggil penyedia eksternal. Aplikasi mobile tidak menyimpan kunci API penyedia. Deployment produksi menggunakan gateway Nginx, kontainer Docker dan Cloudflare Tunnel; detail operasi tersedia di [infra/README.md](infra/README.md).

| Lapisan | Teknologi |
| --- | --- |
| Mobile | Expo SDK 58, React Native, TypeScript, Expo Router, SecureStore |
| Core | Python 3.11+, FastAPI, SQLAlchemy, SQLite, Argon2id, JWT, Pillow |
| Integrasi | FastAPI, HTTPX, adaptor penyedia eksternal |
| Infrastruktur | Docker Compose, Nginx, GitHub Actions, GHCR, systemd |

## Struktur repositori

```text
backend/      Core API, model domain, layanan aplikasi, migrasi dan pengujian
frontend/     Aplikasi Expo, komponen UI, navigasi, dan pengujian mobile
integration/  Layanan integrasi kontekstual dan pengujiannya
infra/        Dockerfile, Compose, gateway, pencadangan dan deployment
docs/         Kontrak API dan panduan fitur
.github/      Workflow CI dan rilis kontainer
```

## Unduh dan instal aplikasi

Rilis Android LocalLoop versi `0.1.0` tersedia sebagai APK mandiri (`fun.stei.localloop`). Expo Go dan Metro tidak diperlukan untuk menjalankan aplikasi yang sudah terpasang.

1. Unduh [Aplikasi_Release.apk (build final 15 Desember 2026)](https://expo.dev/artifacts/eas/gWCqucwTqhI8BqxxhQf2B0oGiF0cYb4_-dNulyiDovg.apk).
2. Verifikasi SHA-256 sesuai [panduan rilis Android](frontend/README.md#release-artifact-and-verification).
3. Instal APK pada perangkat Android. Jika diperlukan, izinkan instalasi dari sumber unduhan yang digunakan.
4. Buka aplikasi dengan akses internet, lalu masuk atau buat akun peserta atau penyelenggara. Kedua API menggunakan HTTPS di `localloop.stei.fun`.

Rilis ini menggunakan profil EAS `submission`. Sepuluh skenario penerimaan APK dilaporkan berhasil oleh operator; cakupan dan batasan bukti dicatat dalam [laporan pengujian](docs/testing/README.md#android-release-regression--15-december-2026). Ketersediaan jangka panjang tautan EAS dan mirror pengumpulan belum terverifikasi.

## Pengembangan aplikasi dengan Expo Go

Prasyarat: Git, Node.js 22.13 atau lebih baru, npm, dan Expo Go yang kompatibel dengan SDK proyek. Untuk menjalankan backend lokal, gunakan Python 3.11+ atau Docker Engine/Desktop dengan Compose.

```powershell
git clone https://github.com/aucloire/LocalLoop.git
cd LocalLoop/frontend
npm ci
if (!(Test-Path .env)) { Copy-Item .env.example .env }
npx expo start --clear
```

Konfigurasi bawaan `frontend/.env.example` mengarah ke API produksi. Pindai QR dengan Expo Go, lalu buat akun peserta atau penyelenggara. Akses internet diperlukan. Untuk menjalankan aplikasi dengan API lokal, lihat [panduan mobile](frontend/README.md).

## Menjalankan seluruh layanan secara lokal

Dari akar repositori, buat `.env` lokal jika belum tersedia. Isi `LOCALLOOP_JWT_SECRET` dengan nilai acak unik minimal 32 byte; kunci mitra bersifat opsional untuk fitur integrasi. Jangan gunakan kredensial produksi dalam pengembangan lokal.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
# Edit .env terlebih dahulu.
docker compose -p localloop-dev --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml config --quiet
docker compose -p localloop-dev --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml up -d --build --wait core integration gateway
Invoke-RestMethod http://127.0.0.1:8765/api/health
Invoke-RestMethod http://127.0.0.1:8765/api/context/health
```

Swagger Core tersedia di `http://127.0.0.1:8765/docs`. Untuk menjalankan layanan Python tanpa Docker, lihat [Core](backend/README.md) dan [integrasi](integration/README.md). Gunakan override lokal, bukan override STB yang menunjuk volume produksi.

Untuk menghentikan lingkungan lokal tanpa menghapus data:

```powershell
docker compose -p localloop-dev --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml down
```

## Dokumentasi

| Panduan | Isi |
| --- | --- |
| [Core API](backend/README.md) | Instalasi, autentikasi, migrasi SQLite, data demo, dan pengujian |
| [Mobile](frontend/README.md) | Expo Go, konfigurasi API, alur pengguna, pengujian dan distribusi Android |
| [Context integration](integration/README.md) | Kontrak CourtSlot, AERIVA, Geoapify, konfigurasi dan kegagalan |
| [Partner catalog](docs/integrations/partner-catalog.md) | API publik terbatas untuk layanan mitra |
| [OpenAPI Core](docs/api/openapi.yaml) | Spesifikasi kontrak yang tersimpan di repositori; `/openapi.json` merupakan skema runtime |
| [Audience insights](docs/audience/insights-and-evidence.md) | Pertanyaan minat, persetujuan, metrik dan privasi |
| [Notifications](docs/notifications/inbox.md) | Inbox, penawaran kursi dan pengingat konfirmasi ulang |
| [Deployment](infra/README.md) | Operasi Docker, rilis ARM64, STB, pencadangan dan pemulihan |
| [Pengujian dan evaluasi](docs/testing/README.md) | Hasil pengujian otomatis, skenario pengujian fungsional, integrasi, serta evaluasi nonfungsional. |

## Data demonstrasi

Seeder opsional menyediakan 40 kegiatan (26 berdasarkan daftar publik, 14 skenario fiktif), 40 poster WebP tidak resmi, 8 penyelenggara dan 40 peserta fiktif, serta data partisipasi yang saling terhubung. Kapasitas, pendaftaran dan kehadiran disimulasikan. Seeder tidak berjalan otomatis saat startup. Untuk membuat data pada basis data lokal, ikuti [panduan Core](backend/README.md#demonstration-data).

Akun demo menggunakan alamat `localloop.demo.organizer01@example.com` hingga `organizer08` dan `localloop.demo.participant01@example.com`. Kata sandi ditentukan operator saat seeding dan tidak disimpan dalam repositori. Untuk akses demo produksi, hubungi pengelola melalui kanal privat; akun juga dapat dibuat melalui aplikasi.

## Pengujian dan CI

Dari akar repositori, gunakan lingkungan Python virtual:

```powershell
python -m pip install -e './backend[dev]' -e './integration[dev]'
python -m pytest backend/tests integration/tests -q
cd frontend
npm ci
npm run typecheck
npm test
npm run expo:check
```

[GitHub Actions](https://github.com/aucloire/LocalLoop/actions) menjalankan pengujian Core, integrasi dan mobile. Workflow rilis menghasilkan citra AMD64/ARM64 dan konfigurasi Compose dengan digest yang tetap. Uji otomatis menggunakan respons penyedia terkontrol; pengujian perangkat fisik dan layanan eksternal tetap diperlukan.

Pada revisi [`9e85259`](https://github.com/aucloire/LocalLoop/commit/9e852592842ae3cf153cbd23e4d2c0bcfef0fc0c) tanggal 15 Desember 2026, 488 pengujian Python (masing-masing pada Python 3.11 dan 3.12) dan 92 pengujian mobile lulus: total 580 kasus berdasarkan hitungan kedua suite tanpa menghitung ulang matriks versi Python. Pemeriksaan TypeScript, kompatibilitas dependensi Expo, migrasi skema 10, serta rilis kontainer juga lulus. Lihat [hasil CI final](docs/testing/README.md#final-automated-verification--15-december-2026) untuk log dan batasan pengujian.

## Batasan dan keamanan

- Kegiatan tersimpan bersifat lokal pada perangkat; notifikasi adalah inbox dalam aplikasi, bukan push atau email.
- Tidak ada pemesanan fasilitas, pembayaran atau jaminan keamanan lingkungan. Ketersediaan dan prakiraan dapat berubah atau tidak tersedia.
- Statistik minat hanya berasal dari respons yang disetujui dan disajikan sebagai agregat dengan ambang privasi. Penyelenggara tidak menerima jawaban individual melalui API laporan.
- JWT pengguna dan API key mitra memiliki tujuan berbeda. Jangan commit `.env`, token, database produksi, backup, atau kredensial penandatanganan APK. Variabel `EXPO_PUBLIC_*` dapat dibaca dari bundel mobile.
- Status kode di repositori tidak selalu sama dengan rilis yang sedang berjalan; periksa workflow dan deployment sebelum menyimpulkan versi layanan.

## Tim

- Ellaine Juvina (18224071) — backend dan bisnis
- Keira Amelie Hanayesha (18224003) — pengembangan mobile

Repositori ini berisi kode dan dokumentasi teknis untuk pengguna, pengembang, mitra, dan operator. Laporan akademik serta artefak pengumpulan dikelola secara terpisah.
