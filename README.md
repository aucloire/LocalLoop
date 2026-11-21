# LocalLoop

**Platform penemuan kegiatan komunitas dan pengelolaan partisipasi**

**Tugas Besar TST × PWAM**

II3160 Teknologi Sistem Terintegrasi · II3140 Pengembangan Aplikasi Web & Mobile

Institut Teknologi Bandung · Kelas K01

> **Informasi dokumen (22 November 2026):** README ini menjelaskan fitur yang tersedia dalam kode dan cara mengujinya secara lokal. Alamat HTTPS publik merupakan alamat **tujuan deployment**, bukan bukti bahwa layanan sudah online. Integrasi AERIVA sudah dapat diuji menggunakan respons simulasi; konfigurasi Docker tersedia tetapi deployment STB belum terverifikasi. Aplikasi Expo memiliki layar autentikasi dan tampilan awal berbasis API; layar lain dan integrasi CourtSlot masih dikembangkan.

## Daftar isi

1. [Tentang LocalLoop](#tentang-localloop)
2. [Identitas dan pembagian tanggung jawab](#identitas-dan-pembagian-tanggung-jawab)
3. [Pengguna dan fitur](#pengguna-dan-fitur)
4. [Arsitektur sistem](#arsitektur-sistem)
5. [Struktur repositori](#struktur-repositori)
6. [Persyaratan dan instalasi](#persyaratan-dan-instalasi)
7. [Aplikasi mobile (Expo)](#aplikasi-mobile-expo)
8. [Konfigurasi dan keamanan kredensial](#konfigurasi-dan-keamanan-kredensial)
9. [Menjalankan layanan dan menggunakan LocalLoop](#menjalankan-layanan-dan-menggunakan-localloop)
10. [Daftar endpoint API](#daftar-endpoint-api)
11. [Autentikasi, hak akses, dan kode respons](#autentikasi-hak-akses-dan-kode-respons)
12. [Integrasi AERIVA dan CourtSlot](#integrasi-aeriva-dan-courtslot)
13. [Database dan pengujian](#database-dan-pengujian)
14. [Deployment dan alamat layanan](#deployment-dan-alamat-layanan)
15. [Dokumentasi dan berkas pengumpulan](#dokumentasi-dan-berkas-pengumpulan)
16. [Batasan sistem](#batasan-sistem)

## Tentang LocalLoop

LocalLoop membantu masyarakat menemukan kegiatan lokal dan mendaftar sebagai peserta. Penyelenggara dapat membuat serta menerbitkan kegiatan, menentukan kapasitas dan periode pendaftaran, mengelola daftar tunggu, mencatat konfirmasi kehadiran, melakukan *check-in*, dan melihat ringkasan partisipasi. Pertanyaan minat bersifat opsional dan hanya diproses dengan persetujuan peserta; laporan minat ditampilkan dalam bentuk agregat dengan pembatasan privasi.

LocalLoop juga menyediakan katalog kegiatan yang dapat dibaca oleh layanan kelompok lain menggunakan API key. Layanan integrasi terpisah dapat mengambil informasi lingkungan dari **AERIVA** untuk mendampingi keputusan terkait waktu dan lokasi kegiatan. Informasi ini hanya bersifat advis, bukan jaminan keamanan atau perubahan otomatis atas pendaftaran.

Proyek dikembangkan sebagai **Tugas Besar TST × PWAM** dengan komponen API, integrasi antarkelompok, dan aplikasi mobile. Repositori: **[aucloire/LocalLoop](https://github.com/aucloire/LocalLoop)**.

## Identitas dan pembagian tanggung jawab

| Informasi | Keterangan |
| --- | --- |
| Nama proyek | LocalLoop |
| Mata kuliah | II3160 Teknologi Sistem Terintegrasi × II3140 Pengembangan Aplikasi Web & Mobile |
| Institusi / kelas | Institut Teknologi Bandung / K01 |
| Anggota A (backend, API, deployment) | Ellaine Juvina (NIM 18224071) |
| Anggota B (aplikasi mobile, UI, pengujian aplikasi) | Keira Amelie Hanayesha (NIM 18224003) |
| Repositori sumber | https://github.com/aucloire/LocalLoop |
| Kontak teknis mitra | **[Isi kanal atau kontak tim yang disepakati]** |

## Pengguna dan fitur

**Peserta (`participant`)** dapat membuat akun, login, mencari kegiatan terpublikasi, mendaftar, membatalkan pendaftaran, melihat riwayat *My Events*, mengelola penawaran kursi daftar tunggu, memberi konfirmasi kehadiran (`attending`, `not_attending`, atau `unsure`), serta membaca notifikasi miliknya sendiri. Jawaban pertanyaan minat dapat dihapus melalui API.

**Penyelenggara (`organizer`)** dapat membuat dan mengubah draf kegiatan, menerbitkan atau membatalkan kegiatan miliknya, membaca daftar peserta, melakukan *check-in*, mengirim pengingat konfirmasi, dan melihat statistik serta bukti kehadiran teragregasi.

Setiap akun memilih **tepat satu peran** ketika mendaftar. Peran tidak bisa diganti melalui API publik. Penyelenggara hanya berhak mengelola kegiatan yang dimilikinya. Kegiatan berstatus draf atau dibatalkan tidak muncul pada katalog publik.

Fitur backend yang tersedia antara lain:

- Katalog kegiatan dengan pencarian dan filter kategori, format, lokasi, serta waktu.
- Pengelolaan kapasitas, daftar tunggu, penawaran kursi, dan pendaftaran yang konsisten secara transaksional.
- Konfirmasi kehadiran, *check-in*, kotak masuk notifikasi, dan pengingat di dalam aplikasi.
- Profil akun, riwayat peserta, dashboard penyelenggara, dan ringkasan partisipasi.
- Pertanyaan minat opsional, persetujuan pemrosesan jawaban, dan laporan agregat dengan penyembunyian kelompok kecil.
- Katalog mitra hanya-baca yang dilindungi `X-API-Key`.
- Koordinat kegiatan opsional dan layanan integrasi konteks lingkungan AERIVA yang diuji menggunakan *mock*.

**Antarmuka mobile Expo telah memiliki layar Login, Register, dan tampilan awal berbasis data API untuk kedua peran.** Alur fitur peserta dan penyelenggara lainnya masih akan diintegrasikan dengan desain final Figma.

## Arsitektur sistem

### Komponen yang tersedia dalam kode

```text
Klien HTTP / Swagger UI
          |
          v
LocalLoop Core API (FastAPI)
    |             |
    |             +-- API publik untuk AERIVA / CourtSlot (X-API-Key)
    +-- SQLite (akun, kegiatan, partisipasi, notifikasi, laporan)

Layanan integrasi LocalLoop (FastAPI; proses terpisah di luar STB)
    |-- membaca metadata kegiatan publik dari LocalLoop Core API
    +-- mengonsumsi API assessment / recommendations AERIVA
        (pengujian saat ini menggunakan mock HTTP)
```

Backend menggunakan pola modular dengan pemisahan `api/`, `application/`, `domain/`, dan `infrastructure/`. Database SQLite menggunakan migrasi skema berversi, bukan perubahan otomatis terhadap database lama saat aplikasi dimulai.

### Teknologi utama

| Komponen | Teknologi |
| --- | --- |
| API inti | Python 3.11+, FastAPI, Pydantic, SQLAlchemy, SQLite |
| Autentikasi dan keamanan | JWT HS256, Argon2id, pembatasan percobaan autentikasi |
| Layanan integrasi | Python, FastAPI, `httpx` |
| Pengujian dan CI | Pytest, GitHub Actions, OpenAPI |
| Mobile yang direncanakan | React Native / Expo |
| Deployment (konfigurasi tersedia, belum terverifikasi berjalan) | Docker Compose, Nginx, Cloudflare Tunnel, STB Armbian |

### Arsitektur deployment yang direncanakan

```text
Aplikasi Expo / konsumen API
             |
       HTTPS publik
             |
      Cloudflare Tunnel
             |
     Nginx (gateway)             <- kontainer di STB LocalLoop
             |
   LocalLoop Core API            <- kontainer di STB LocalLoop
             |
    Volume SQLite persisten

Layanan integrasi LocalLoop       <- di luar STB
    |-- LocalLoop Core API
    +-- AERIVA Core API

CourtSlot API                     <- integrasi setelah kontrak dikonfirmasi
```

Konfigurasi Docker Compose, gateway Nginx, penyimpanan SQLite persisten, dan kontainer Cloudflare Tunnel tersedia di `infra/` tetapi **belum dinyatakan telah diterapkan atau diuji di STB**. Layar Expo selain autentikasi dan tampilan awal, serta integrasi CourtSlot, belum tersedia. Layanan integrasi AERIVA tetap dijalankan **di luar STB**. Kontainer LocalLoop menggunakan jaringan dan volume tersendiri tanpa membuka port host saat deployment publik.

## Struktur repositori

```text
LocalLoop/
├── .env.example                # Contoh variabel lingkungan; tanpa rahasia
├── .github/workflows/          # Pengujian CI
├── backend/
│   ├── app/api/                # Endpoint HTTP
│   ├── app/application/        # Aturan proses bisnis
│   ├── app/domain/             # Model dan entitas
│   ├── app/infrastructure/     # Database, autentikasi, migrasi
│   ├── app/cli/                # Utilitas migrasi dan pembuatan akun
│   └── tests/                  # Pengujian backend
├── infra/                      # Konfigurasi Docker, Nginx, Tunnel, pencadangan
├── frontend/                    # Aplikasi Expo Router (autentikasi dan tampilan awal)
│   ├── app/                     # Rute layar React Native
│   ├── src/                     # Klien API, sesi aman, komponen UI
│   └── tests/                   # Uji kontrak dan klien HTTP
├── integration/
│   ├── localloop_context/      # Adapter HTTP AERIVA dan endpoint konteks
│   ├── tests/                  # Pengujian dengan mock jaringan
│   └── README.md               # Petunjuk khusus layanan integrasi
├── docs/
│   ├── api/openapi.yaml        # Kontrak OpenAPI statis
│   ├── integrations/           # Panduan API untuk dan dari mitra
│   ├── audience/               # Privasi dan ringkasan audiens
│   └── notifications/          # Perilaku notifikasi
└── README.md
```

Folder `frontend/` memuat fondasi aplikasi mobile; folder `infra/` berisi konfigurasi kontainer, bukan bukti bahwa deployment publik sudah berfungsi.

## Persyaratan dan instalasi

- Python **3.11 atau lebih baru**, `pip`, dan Git; Node.js **22.13 atau lebih baru** untuk aplikasi Expo.
- PowerShell untuk perintah Windows berikut; pengguna Linux/macOS dapat menggunakan perintah Python dan aktivasi *virtual environment* yang setara.
- Port lokal `8765` untuk API inti dan `8780` untuk layanan integrasi, bila kedua layanan dijalankan.
- Docker **tidak diperlukan** untuk pengembangan Python langsung; untuk pengujian kontainer, diperlukan Docker Engine/Desktop dan plugin Compose.

Dari direktori akar repositori di PowerShell:

```powershell
# Ambil kode (lewati baris ini bila repositori sudah ada secara lokal)
git clone https://github.com/aucloire/LocalLoop.git
cd LocalLoop

# Buat lingkungan Python untuk pengembangan
python -m venv backend/.venv

# Pasang backend, integrasi, dan dependensi pengujian
.\backend\.venv\Scripts\python.exe -m pip install -e "./backend[dev]" -e "./integration[dev]"

# Salin contoh konfigurasi; jangan timpa .env yang sudah digunakan
Copy-Item .env.example .env
```

Repositori dapat bersifat privat; pengguna yang ingin melakukan `git clone` memerlukan izin akses GitHub. Jika `.env` sudah ada, **jangan** menjalankan `Copy-Item` yang menimpanya.

## Aplikasi mobile (Expo)

Aplikasi Android/iOS menggunakan **Expo SDK 58, React Native, TypeScript, dan Expo Router**. Desain autentikasi mengikuti halaman *LocalLoop — Final Screens* (A01 Login dan A02 Register) serta komponen pada *LocalLoop — Components*. Pemilihan jenis akun hanya muncul saat registrasi; login menggunakan email dan kata sandi, lalu peran `participant` atau `organizer` diperoleh dari `GET /api/users/me`. Satu akun tidak dapat berganti peran.

**Instalasi dan pengujian lokal** (Node.js 22.13 atau lebih baru):

```powershell
cd frontend
npm install
Copy-Item .env.example .env
# Edit .env dan sesuaikan EXPO_PUBLIC_API_URL dengan alamat API yang benar.
npm run typecheck
npm test
npx expo install --check
npm start
```

Contoh alamat API yang sesuai dengan perangkat pengujian:

- Emulator Android: `EXPO_PUBLIC_API_URL=http://10.0.2.2:8765` jika layanan API berada pada laptop yang menjalankan emulator.
- Ponsel fisik pada Wi-Fi yang sama: `EXPO_PUBLIC_API_URL=http://<IP-LAN-LAPTOP>:8765`, dengan Uvicorn mendengarkan alamat LAN dan firewall hanya mengizinkan jaringan terpercaya. Konfigurasi Docker lokal saat ini mengikat `127.0.0.1`, sehingga **tidak dapat** diakses dari ponsel lain tanpa konfigurasi jaringan tambahan.
- Setelah layanan HTTPS dapat diakses: `EXPO_PUBLIC_API_URL=https://localloop.stei.fun`. Alamat ini merupakan target, bukan jaminan server sudah aktif.

Variabel `EXPO_PUBLIC_*` dapat dibaca dari paket aplikasi. **Jangan pernah** menaruh `LOCALLOOP_JWT_SECRET`, kunci API mitra, token Cloudflare, atau kredensial produksi di direktori frontend. Aplikasi menyimpan JWT sesi pengguna dengan `expo-secure-store`, mengambil profil yang masih aktif dari server, serta menolak akses ke halaman peran lain. JWT memiliki masa berlaku satu jam dan tidak memiliki mekanisme *refresh token*.

Layar peserta dan penyelenggara saat ini menampilkan data API dasar sebagai tempat integrasi tampilan Figma yang belum final: katalog kegiatan terpublikasi pada `/api/events`, serta ringkasan dan acara milik penyelenggara pada `/api/organizer/dashboard` dan `/api/organizer/events`. Alur registrasi kegiatan, pelaporan, navigasi tab, dan integrasi mitra pada aplikasi masih perlu dilengkapi. Keberhasilan uji unit tidak menggantikan uji UI pada perangkat atau emulator.

## Konfigurasi dan keamanan kredensial

Edit `.env` setelah disalin. Contoh nama variabel (nilai kredensial sengaja dikosongkan):

| Variabel | Penggunaan |
| --- | --- |
| `LOCALLOOP_DATABASE_PATH` | Lokasi berkas database SQLite; contoh `backend/data/localloop.sqlite3` |
| `LOCALLOOP_JWT_SECRET` | Kunci rahasia untuk JWT pengguna; minimal 32 byte UTF-8 |
| `LOCALLOOP_PARTNER_AERIVA_API_KEY` | **Kunci masuk**: AERIVA memanggil katalog LocalLoop |
| `LOCALLOOP_PARTNER_COURTSLOT_API_KEY` | **Kunci masuk**: CourtSlot memanggil katalog LocalLoop |
| `LOCALLOOP_API_BASE_URL` | URL sumber katalog untuk layanan integrasi; saat lokal gunakan `http://127.0.0.1:8765` |
| `AERIVA_BASE_URL` | URL AERIVA; target `https://aeriva.stei.site` |
| `LOCALLOOP_AERIVA_API_KEY` | **Kunci keluar** yang diterbitkan AERIVA agar LocalLoop dapat memanggil API AERIVA |

Untuk menghasilkan nilai acak, jalankan perintah berikut **secara terpisah untuk setiap kunci** dan salin hasilnya ke `.env`:

```powershell
.\backend\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

`LOCALLOOP_JWT_SECRET` diperlukan untuk autentikasi pengguna. Dua kunci mitra masuk harus unik dan kuat; jika mitra belum memakai katalog, nilainya boleh dikosongkan sehingga akses mitra tetap tertutup. Jangan mengisi `LOCALLOOP_AERIVA_API_KEY` dengan kunci yang Anda buat untuk AERIVA: kunci keluar **harus diterbitkan oleh AERIVA**.

**Penting:** FastAPI tidak otomatis memuat `.env`. Untuk mengisi variabel proses dari berkas `.env` pada sesi PowerShell saat ini:

```powershell
Get-Content .env | ForEach-Object {
    if ($_ -match '^([A-Z][A-Z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($matches[1], $matches[2], 'Process')
    }
}
```

Jalankan kembali perintah tersebut di terminal baru. Jangan mengunggah `.env`, JWT secret, API key, token tunnel, atau database berisi data nyata. Periksa pengabaian Git dengan `git check-ignore .env`. API key antarkelompok dibagikan secara privat setelah layanan HTTPS dapat diuji, bukan disematkan pada aplikasi Expo.

## Menjalankan layanan dan menggunakan LocalLoop

### Menghidupkan API inti

Dari akar repositori, setelah variabel lingkungan dimuat:

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8765 --reload --reload-dir backend
```

Buka **http://127.0.0.1:8765/docs** untuk Swagger UI, **http://127.0.0.1:8765/openapi.json** untuk kontrak OpenAPI yang dihasilkan dari aplikasi, atau panggil `GET http://127.0.0.1:8765/api/health` (respons `{"status":"ok"}`). Katalog `GET /api/events` awalnya kosong sampai penyelenggara menerbitkan kegiatan.

### Menggunakan akun dan kegiatan melalui API

1. Daftarkan akun dengan `POST /api/auth/register`. Pilih salah satu peran `participant` atau `organizer`; setiap akun hanya memiliki satu peran.
2. Login melalui `POST /api/auth/login` untuk memperoleh `access_token` (berlaku satu jam). Gunakan header `Authorization: Bearer <token>` untuk endpoint privat.
3. Akun `organizer` membuat draf kegiatan melalui `POST /api/events` dan menerbitkannya melalui `POST /api/events/{event_id}/publish`.
4. Akun `participant` membuka `GET /api/events`, lalu mendaftar melalui `POST /api/events/{event_id}/registrations`.
5. Peserta memeriksa `GET /api/registrations/me`, daftar tunggu, konfirmasi kehadiran, dan notifikasi. Penyelenggara memeriksa dashboard, daftar peserta, serta ringkasan dan bukti kehadiran.

Contoh request berikut memakai alamat lokal dan **data ilustrasi**. Gunakan password yang berbeda dan kuat untuk akun nyata.

**Daftar sebagai peserta**

```http
POST /api/auth/register HTTP/1.1
Host: 127.0.0.1:8765
Content-Type: application/json

{"email":"peserta@example.com","password":"GantiPasswordKuat123!","role":"participant","full_name":"Peserta Contoh"}
```

**Login**

```http
POST /api/auth/login HTTP/1.1
Host: 127.0.0.1:8765
Content-Type: application/json

{"email":"peserta@example.com","password":"GantiPasswordKuat123!"}
```

Contoh respons login: `{"access_token":"<TOKEN_JWT>","token_type":"bearer","expires_in":3600}`. Nilai token hanya contoh penanda, bukan token yang dapat digunakan.

**Mencari kegiatan**

```http
GET /api/events?category=Sports&event_format=in_person HTTP/1.1
Host: 127.0.0.1:8765
```

**Mendaftar kegiatan yang telah diterbitkan**

```http
POST /api/events/7/registrations HTTP/1.1
Host: 127.0.0.1:8765
Authorization: Bearer <TOKEN_PESERTA>
Content-Type: application/json

{"join_waitlist":true}
```

**Membaca katalog sebagai mitra**

```http
GET /api/public/events?category=Sports HTTP/1.1
Host: 127.0.0.1:8765
X-API-Key: <KUNCI_MITRA_LOCALLOOP>
```

ID kegiatan `7`, pengguna contoh, dan seluruh token dalam contoh di atas **bukan data produksi**. Gunakan ID dari respons API dan kredensial yang sesuai.

### Menjalankan layanan konteks lingkungan

Layanan ini dijalankan **sebagai proses terpisah di luar STB**. Dengan API inti sudah hidup pada port `8765`, gunakan terminal kedua:

```powershell
$env:LOCALLOOP_API_BASE_URL = "http://127.0.0.1:8765"
$env:AERIVA_BASE_URL = "https://aeriva.stei.site"
# LOCALLOOP_AERIVA_API_KEY hanya diisi setelah menerima kunci asli dari AERIVA
.\backend\.venv\Scripts\python.exe -m uvicorn localloop_context.main:app --app-dir integration --host 127.0.0.1 --port 8780
```

Endpoint lokalnya adalah `GET /api/context/health`, `GET /api/context/events/{event_id}/assessment`, dan `GET /api/context/events/{event_id}/recommendations` pada port `8780`. Jika lokasi atau waktu tidak lengkap, kunci AERIVA tidak tersedia, atau layanan AERIVA tidak dapat dipakai, respons menjelaskan keadaan `not_applicable`, `insufficient_data`, atau `unavailable` tanpa menggagalkan pendaftaran. **Jangan membuka layanan konteks ini secara publik tanpa autentikasi dan kontrol akses tambahan.**

## Daftar endpoint API

Semua path berikut relatif terhadap API inti (`http://127.0.0.1:8765` secara lokal). Daftar lengkap parameter dan respons dapat dilihat di **`/docs`**, **`/openapi.json`**, dan [`docs/api/openapi.yaml`](docs/api/openapi.yaml).

### Kesehatan layanan, katalog, dan akun

| Metode | Endpoint | Keterangan / akses |
| --- | --- | --- |
| `GET` | `/api/health` | Status API; publik |
| `GET` | `/api/events` | Daftar kegiatan terpublikasi; publik |
| `GET` | `/api/events/{event_id}` | Detail kegiatan terpublikasi; publik |
| `POST` | `/api/auth/register` | Daftar akun peserta atau penyelenggara |
| `POST` | `/api/auth/login` | Login dan memperoleh JWT |
| `GET` | `/api/auth/me` | Identitas dari JWT |
| `GET` | `/api/users/me` | Profil akun saat ini |
| `PATCH` | `/api/users/me` | Ubah nama lengkap akun |

### Kegiatan dan penyelenggara

| Metode | Endpoint | Keterangan / akses |
| --- | --- | --- |
| `POST` | `/api/events` | Membuat draf; penyelenggara |
| `PATCH` | `/api/events/{event_id}` | Mengubah draf milik sendiri |
| `POST` | `/api/events/{event_id}/publish` | Menerbitkan kegiatan milik sendiri |
| `POST` | `/api/events/{event_id}/cancel` | Membatalkan kegiatan milik sendiri |
| `GET` | `/api/organizer/events` | Daftar kegiatan milik penyelenggara |
| `GET` | `/api/organizer/events/{event_id}` | Detail kegiatan sendiri, termasuk draf |
| `GET` | `/api/organizer/dashboard` | Ringkasan dashboard sendiri |
| `GET` | `/api/events/{event_id}/participants` | Daftar peserta; hanya pemilik kegiatan |
| `GET` | `/api/events/{event_id}/participation-summary` | Kapasitas dan statistik operasional |
| `POST` | `/api/events/{event_id}/checkins` | Catat *check-in* peserta; hanya pemilik kegiatan |
| `POST` | `/api/events/{event_id}/reconfirmation-reminders` | Kirim pengingat di dalam aplikasi |

### Partisipasi dan notifikasi

| Metode | Endpoint | Keterangan / akses |
| --- | --- | --- |
| `POST` | `/api/events/{event_id}/registrations` | Pendaftaran peserta |
| `DELETE` | `/api/events/{event_id}/registrations/me` | Batalkan pendaftaran sendiri |
| `PATCH` | `/api/events/{event_id}/reconfirmation/me` | Konfirmasi niat hadir |
| `GET` | `/api/waitlist-offers/me` | Penawaran kursi sendiri |
| `POST` | `/api/waitlist-offers/{offer_id}/accept` | Terima penawaran kursi |
| `GET` | `/api/registrations/me` | Riwayat pendaftaran sendiri |
| `GET` | `/api/registrations/me/{registration_id}` | Detail pendaftaran sendiri |
| `GET` | `/api/notifications/me` | Kotak masuk notifikasi sendiri |
| `PATCH` | `/api/notifications/me/{notification_id}/read` | Tandai notifikasi telah dibaca |

### Minat dan pelaporan audiens

| Metode | Endpoint | Keterangan / akses |
| --- | --- | --- |
| `POST` | `/api/events/{event_id}/interest-questions` | Tambah pertanyaan minat pada draf sendiri |
| `GET` | `/api/events/{event_id}/interest-questions` | Pertanyaan pada kegiatan terpublikasi |
| `GET` | `/api/organizer/events/{event_id}/interest-questions` | Pertanyaan pada draf sendiri |
| `DELETE` | `/api/registrations/me/{registration_id}/interest-answers` | Hapus jawaban minat sendiri |
| `GET` | `/api/events/{event_id}/audience-summary` | Ringkasan audiens; pemilik kegiatan |
| `GET` | `/api/events/{event_id}/audience-evidence` | Bukti agregat; pemilik kegiatan |

### Katalog untuk mitra

| Metode | Endpoint | Keterangan / akses |
| --- | --- | --- |
| `GET` | `/api/public/events` | Daftar kegiatan terpublikasi; wajib `X-API-Key` |
| `GET` | `/api/public/events/{event_id}` | Detail kegiatan; wajib `X-API-Key` |

Endpoint daftar mitra mendukung `q`, `category`, `event_format`, `location`, `starts_from`, dan `starts_before`. Semua filter digabung dengan AND; waktu memakai ISO 8601 dengan zona waktu. Respons daftar berbentuk `{"items":[...]}`, sedangkan respons detail berupa satu objek. Field opsional yang tidak ada dapat dihilangkan; informasi akun dan pendaftaran **tidak diekspos**.

## Autentikasi, hak akses, dan kode respons

**JWT** dipakai oleh peserta/penyelenggara melalui `Authorization: Bearer <token>` setelah login. Token ditandatangani dengan `LOCALLOOP_JWT_SECRET`; hak akses memeriksa peran akun aktif dan kepemilikan kegiatan. Password akun disimpan menggunakan hash Argon2id.

**API key** dipakai oleh konsumen server antarkelompok melalui `X-API-Key`. LocalLoop membuat kunci berbeda untuk AERIVA dan CourtSlot. Kunci untuk mengakses AERIVA dari LocalLoop merupakan kredensial yang berbeda dan diterbitkan oleh AERIVA.

| Status HTTP | Penggunaan umum |
| --- | --- |
| `200` / `201` / `204` | Berhasil; `201` untuk pembuatan tertentu, `204` untuk operasi tanpa isi respons |
| `400` | Request/operasi tidak valid pada aturan tertentu |
| `401` | JWT atau API key tidak ada/tidak valid |
| `403` | Peran atau kepemilikan tidak memenuhi syarat |
| `404` | Sumber daya tidak ditemukan atau sengaja disembunyikan dari pemanggil |
| `409` | Konflik aturan bisnis, misalnya penawaran kedaluwarsa |
| `422` | Validasi parameter/body gagal |
| `429` | Batas percobaan autentikasi terlampaui; dapat menyertakan `Retry-After` |
| `503` | Autentikasi/konfigurasi mitra tidak tersedia |

Respons error aplikasi pada banyak endpoint menggunakan bentuk `{"code":"...","message":"..."}`; kesalahan validasi HTTP 422 mengikuti format FastAPI. Contoh katalog mitra: `401 INVALID_API_KEY`, `404 EVENT_NOT_FOUND`, dan `503 PARTNER_AUTH_UNAVAILABLE`.

Untuk mendapatkan akses mitra: hubungi tim LocalLoop melalui kanal komunikasi antarkelompok, minta kunci khusus kelompok, lalu gunakan header `X-API-Key` melalui HTTPS. **Belum ada layanan distribusi kunci otomatis atau alamat HTTPS yang telah diverifikasi online.** Detail kontrak untuk pemakai eksternal: [`docs/integrations/partner-catalog.md`](docs/integrations/partner-catalog.md).

Pembatasan yang **sudah diterapkan** adalah limit pendaftaran/login tertentu berbasis SQLite. Kebijakan lintas mitra 60 request/menit per API key berasal dari rancangan bersama AERIVA dan **belum ditegakkan oleh katalog LocalLoop**. Jangan mengasumsikan kuota tersebut sudah aktif pada server.

## Integrasi AERIVA dan CourtSlot

### AERIVA — informasi lingkungan

Kontrak target AERIVA v1.0.0 menyediakan:

- `GET https://aeriva.stei.site/api/v1/environment/assessment`
- `GET https://aeriva.stei.site/api/v1/environment/recommendations`

Kedua request membutuhkan `lat`, `lon`, `start`, dan `end`; koordinat WGS84 dan waktu berzona. Event LocalLoop dapat menyimpan pasangan `latitude`/`longitude` opsional dan `venue_type` (`indoor`, `outdoor`, `mixed`, `unknown`). Layanan konteks hanya mengirim metadata kegiatan yang diperlukan, bukan identitas peserta, jawaban minat, atau JWT.

Adapter mengikuti anggaran request 10 detik, satu percobaan ulang GET untuk gangguan tertentu, penanganan 429/`Retry-After`, dan cache maksimum 5 menit (atau lebih singkat bila sumber menetapkan kedaluwarsa). Ketidaktersediaan data tidak diterjemahkan menjadi kondisi lingkungan yang aman. **Pengujian HTTP saat ini memakai mock**, karena AERIVA belum menyediakan endpoint produksi dan kunci untuk pengujian ujung-ke-ujung.

### CourtSlot — fasilitas dan ketersediaan

CourtSlot merupakan mitra untuk katalog fasilitas dan informasi ketersediaan agregat. **Adapter CourtSlot belum diimplementasikan**, dan endpoint atau respons aktualnya belum dikonfirmasi langsung oleh tim CourtSlot. Ketersediaan fasilitas bukan bukti reservasi; LocalLoop tidak otomatis memesan fasilitas atau mengubah pendaftaran berdasarkan data lingkungan.

Integrasi yang memakai dua layanan kelompok lain secara nyata pada aplikasi mobile, bukti pemanggilan, dan video demonstrasi harus dilengkapi saat layanan serta aplikasinya tersedia. Lihat [`docs/integrations/consuming-partner-apis.md`](docs/integrations/consuming-partner-apis.md) dan [`integration/README.md`](integration/README.md).

## Database dan pengujian

Database lokal menggunakan **SQLite** dan transaksi untuk melindungi kapasitas, pendaftaran, daftar tunggu, serta perubahan status. Skema terbaru pada kode saat dokumen ini disusun adalah **versi 7**. Database baru dapat dibuat pada startup; database lama **tidak dimigrasikan otomatis**.

Sebelum memigrasikan database yang sudah ada, hentikan server, lakukan pencadangan file yang benar, dan jalankan perintah berikut dari akar repositori:

```powershell
$database = ".\backend\data\localloop.sqlite3"
if (Test-Path $database) {
    Copy-Item $database "$database.backup-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
}
Push-Location backend
.\.venv\Scripts\python.exe -m app.cli.migrate --database data/localloop.sqlite3
.\.venv\Scripts\python.exe -m app.cli.migrate --database data/localloop.sqlite3 --check
Pop-Location
```

Jika menggunakan `LOCALLOOP_DATABASE_PATH` lain, cadangkan dan migrasikan **lokasi tersebut**, bukan database contoh. Jangan mengubah database PocketBase atau aplikasi lain pada STB. Pemeriksaan akhir seharusnya menyatakan `Schema is ready (version 7)`.

Untuk menjalankan pengujian dari akar repositori setelah dependensi terpasang:

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests integration\tests -q
```

Repositori memakai GitHub Actions untuk pengujian backend, migrasi, serta kontrak API. Pengujian integrasi AERIVA menggunakan respons jaringan tiruan; **hasil pengujian otomatis tidak sama dengan bukti deployment publik atau pengujian API mitra secara langsung**.

## Deployment dan alamat layanan

| Komponen | Alamat target / status aktual |
| --- | --- |
| Kode sumber | https://github.com/aucloire/LocalLoop |
| LocalLoop Core API lokal | `http://127.0.0.1:8765` (ketika dijalankan) |
| Swagger UI lokal | `http://127.0.0.1:8765/docs` |
| LocalLoop publik | `https://localloop.stei.fun` — **target, belum terverifikasi online** |
| AERIVA publik | `https://aeriva.stei.site` — **target mitra, belum terverifikasi** |
| CourtSlot publik | `https://courtslot.stei.fun` — **target mitra, belum terverifikasi** |
| Layanan konteks lokal | `http://127.0.0.1:8780` (ketika dijalankan; jangan dipublikasikan tanpa proteksi) |
| API Registry | **[Isi tautan entri LocalLoop setelah terdaftar]** |
| Dokumentasi API | `docs/api/openapi.yaml`, `http://127.0.0.1:8765/openapi.json` setelah server lokal aktif |

Konfigurasi STB berada di `infra/compose.yaml`, `infra/Dockerfile`, dan `infra/nginx.conf`. Masing-masing kontainer diberi batas CPU/memori, kebijakan `restart: unless-stopped`, serta pengaturan akses minimum. SQLite memakai *named volume* `localloop_sqlite-data` (nama aktual bergantung pada proyek Compose). Tidak ada port yang dipublikasikan ke host untuk konfigurasi publik. Cloudflare Tunnel hanya aktif jika profil `public` diaktifkan. **File konfigurasi ini bukan bukti bahwa URL produksi sudah aktif.**

### Menjalankan Docker secara lokal

Dari akar repositori dengan Docker Engine/Desktop dan plugin Compose tersedia, gunakan `.env` privat yang telah berisi `LOCALLOOP_JWT_SECRET` dengan nilai acak minimal 32 byte. Berkas `.env` tidak dimasukkan ke Git. Instalasi Pandoc/WeasyPrint tidak diperlukan untuk Docker.

```powershell
# Validasi konfigurasi (jangan bagikan output yang memuat rahasia)
docker compose --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml config --quiet

# Uji coba lokal; gateway hanya terikat ke 127.0.0.1:8765
docker compose --env-file .env -f infra/compose.yaml -f infra/compose.local.yaml up -d --build
Invoke-RestMethod http://127.0.0.1:8765/api/health
```

Jika port `8765` masih dipakai oleh Uvicorn lokal, hentikan proses tersebut sebelum menjalankan kontainer. Endpoint Swagger lokal tersedia pada `http://127.0.0.1:8765/docs`. Jalankan layanan inti dengan **satu worker** karena SQLite ditujukan untuk beban tulis ringan. Database yang baru dibuat akan diinisialisasi, sedangkan database lama harus dimigrasikan secara eksplisit. Jangan menyalin database PocketBase atau memakai volume aplikasi lain.

### Menjalankan di STB Armbian

Konfigurasi hostname `localloop.stei.fun` dan Cloudflare Tunnel harus dibuat pada akun/Registry yang berwenang. Atur *Public Hostname* pada Cloudflare untuk mengarah ke **`http://gateway:8080`** dalam jaringan Docker LocalLoop, bukan ke port host atau layanan PocketBase. Simpan `TUNNEL_TOKEN` di `.env` STB dan verifikasi bahwa `LOCALLOOP_JWT_SECRET` serta API key partner berbeda, kuat, dan tidak tercatat pada repositori.

```bash
# Jalankan dari direktori akar repo di STB; jangan gunakan compose.local.yaml
uname -m
docker compose version
# Sebelum deployment pertama, pastikan variabel rahasia sudah terisi.
docker compose --env-file .env -f infra/compose.yaml --profile public up -d --build
docker compose --env-file .env -f infra/compose.yaml ps
curl -fsS https://localloop.stei.fun/api/health
```

Alamat HTTPS di atas masih merupakan **target** sampai registrasi domain, tunnel, dan pengujian jaringan luar berhasil. Layanan integrasi dan build Expo **tidak** dikerjakan di STB. Untuk memeriksa sumber daya, gunakan `docker stats` dan `free -h`. Periksa juga penggunaan jaringan dan *rate limit* Cloudflare sebelum membuka API untuk publik; Nginx membatasi lalu lintas per koneksi sumber *tunnel*, bukan per pengguna asli.

### Pencadangan dan migrasi SQLite

Saat kontainer `core` aktif, jalankan skrip berikut melalui shell Linux/STB:

```bash
bash infra/backup.sh
```

Skrip memakai *SQLite online backup API* untuk menghasilkan snapshot yang konsisten di folder `backups/` (diabaikan Git). **Salin hasilnya ke perangkat lain** dan uji proses pemulihan sebelum sistem dipakai. Jangan memakai `docker compose down -v`, karena opsi `-v` akan menghapus *named volume* database.

Jika database yang dipasang berasal dari versi skema lebih lama, hentikan layanan API, buat cadangan terlebih dahulu, lalu migrasikan berkas yang benar melalui kontainer:

```bash
docker compose --env-file .env -f infra/compose.yaml stop core
docker compose --env-file .env -f infra/compose.yaml run --rm --no-deps core python -m app.cli.migrate --database /var/lib/localloop/localloop.sqlite3
docker compose --env-file .env -f infra/compose.yaml run --rm --no-deps core python -m app.cli.migrate --database /var/lib/localloop/localloop.sqlite3 --check
docker compose --env-file .env -f infra/compose.yaml --profile public up -d
```

Pemeriksaan akhir harus menunjukkan skema versi **7**. Jangan memigrasikan database layanan lain. Jangan menjalankan perintah migrasi produksi sebelum memiliki cadangan terverifikasi.

## Dokumentasi dan berkas pengumpulan

Ketentuan Tugas Besar TST × PWAM (materi PDF tugas besar, halaman 20, 21, dan 26) membedakan berkas dokumentasi sebagai berikut:

| Berkas atau bukti | Tujuan |
| --- | --- |
| `README.md` | Halaman depan repositori dan petunjuk penggunaan sumber |
| `README.pdf` | Dokumentasi API inti untuk TST: arsitektur, endpoint, memperoleh akses, dan contoh request |
| `integration/README.txt` | Petunjuk layanan gabungan TST: arsitektur dan cara memakai integrasi; perlu disesuaikan dengan deployment akhirnya |
| `docs/api/openapi.yaml` dan `/docs` | Kontrak teknis API dan Swagger UI |
| URL microservice, API Registry, dan repositori | Tautan yang harus benar-benar aktif/terdaftar saat pengumpulan |
| Repositori Expo, APK, laporan testing, dan video | Bukti pekerjaan mobile dan demonstrasi sistem, disiapkan terpisah |

`README.md` menjadi **satu-satunya sumber isi** untuk `README.pdf`; `integration/README.md` menjadi sumber untuk `integration/README.txt`. Berkas hasil ekspor tidak ditulis ulang secara terpisah. Jika Markdown berubah, hasilkan ulang berkas pengumpulan dengan skrip berikut dari akar repositori (memerlukan Pandoc dan WeasyPrint):

```powershell
.\scripts\ekspor-dokumentasi.ps1
```

Sebagai alternatif untuk `README.pdf`, gunakan fitur ekspor PDF dari penampil Markdown di editor dan pastikan seluruh tabel, kode, serta tautan terbaca. File PDF baru harus diperiksa sebelum dikumpulkan.

Ketentuan penugasan juga meminta penggunaan API dari sedikitnya dua kelompok lain secara nyata di aplikasi, penanganan gangguan, serta bukti pemanggilan. **Jangan mencantumkan screenshot, status online, akun demo, APK, atau video fiktif.**

## Batasan sistem

- Aplikasi Expo sudah mempunyai login, registrasi, dan tampilan awal peserta/penyelenggara; layar lain, berkas APK, dan akun demo siap-pakai belum tersedia.
- File Docker Compose, Nginx, dan konfigurasi Tunnel telah disiapkan, tetapi deployment di STB, URL produksi yang dapat diakses, serta entri Registry belum terverifikasi.
- API AERIVA belum diuji *end-to-end* dengan kredensial dan data nyata; CourtSlot belum memiliki adapter.
- Layanan konteks pada port `8780` belum memiliki autentikasi untuk konsumen; gunakan secara lokal sampai aksesnya dilindungi.
- Notifikasi saat ini hanya di dalam aplikasi; belum ada push, email, SMS, atau pengiriman terjadwal.
- Katalog dan sebagian daftar operasional belum memakai paginasi untuk skala besar.
- Tidak ada pemulihan password atau verifikasi email otomatis pada versi kode ini.

Dokumentasi ini diperbarui mengikuti implementasi nyata. Sebelum pengumpulan, tim perlu melengkapi identitas anggota, kontak, entri Registry, alamat yang telah diuji, bukti integrasi dua mitra, petunjuk aplikasi Expo, dan tautan APK/video yang benar-benar tersedia.
