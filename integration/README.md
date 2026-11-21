# Layanan Integrasi Konteks Kegiatan LocalLoop

Layanan FastAPI terpisah ini menggabungkan metadata kegiatan terpublikasi dari
LocalLoop dengan hasil penilaian lingkungan dari **AERIVA**. Layanan integrasi
dijalankan **di luar STB LocalLoop**; STB hanya menjalankan API inti dan
komponen pendukungnya. Jangan menyimpan kunci AERIVA dalam Expo, Git, log,
atau tangkapan layar.

## Konfigurasi

| Variabel lingkungan | Fungsi |
| --- | --- |
| `LOCALLOOP_API_BASE_URL` | Alamat API LocalLoop; target `https://localloop.stei.fun`. Untuk pengembangan lokal gunakan `http://127.0.0.1:8765`. |
| `AERIVA_BASE_URL` | Alamat API AERIVA; target `https://aeriva.stei.site`. |
| `LOCALLOOP_AERIVA_API_KEY` | Kunci **keluar** yang diterbitkan AERIVA secara privat untuk LocalLoop. |

`LOCALLOOP_PARTNER_AERIVA_API_KEY` merupakan kunci **masuk** yang dipakai AERIVA
saat mengakses katalog LocalLoop, sehingga tidak dapat menggantikan kunci di
atas. Berkas `.env` tidak dimuat otomatis. Untuk pengembangan, alamat upstream
`localhost` dapat menggunakan HTTP; koneksi upstream pada deployment publik
wajib memakai HTTPS.

Dari akar repositori dalam PowerShell:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -e './integration[dev]'
$env:LOCALLOOP_API_BASE_URL = 'http://127.0.0.1:8765'
$env:AERIVA_BASE_URL = 'https://aeriva.stei.site'
# Isi LOCALLOOP_AERIVA_API_KEY hanya setelah menerima kunci asli dari AERIVA.
.\backend\.venv\Scripts\python.exe -m uvicorn localloop_context.main:app --app-dir integration --host 127.0.0.1 --port 8780
```

## Endpoint hanya-baca

- `GET /api/context/events/{event_id}/assessment`
- `GET /api/context/events/{event_id}/recommendations`
- `GET /api/context/health`

Kegiatan terpublikasi dibaca melalui `GET /api/events/{event_id}` dari
LocalLoop. Permintaan ke katalog publik tersebut **tidak** mengirim JWT
pengguna atau data pendaftaran. Ke AERIVA, adapter memakai
`GET /api/v1/environment/assessment` atau
`GET /api/v1/environment/recommendations` dengan `lat`, `lon`, `start`, dan
`end` beserta header `X-API-Key` dari kredensial keluar yang dikonfigurasi.

Respons konteks memiliki `status` (`available`, `insufficient_data`,
`not_applicable`, atau `unavailable`), `reason` untuk kondisi alternatif,
`event_id`, `source`, `cached`, serta `data` (hasil AERIVA yang telah divalidasi
atau `null`). Kegiatan tanpa koordinat, kegiatan online/dalam ruangan, atau
tanpa jadwal menghasilkan `not_applicable`. Kunci AERIVA yang belum tersedia,
gangguan upstream, skema respons tidak valid, atau rate limit menghasilkan
`unavailable`. Periode di luar cakupan prakiraan menghasilkan
`insufficient_data`. Kegiatan yang tidak terbit/tidak ditemukan menghasilkan
HTTP 404.

Respons sukses dari AERIVA di-cache dalam memori **maksimal lima menit**, atau
lebih singkat jika header `Cache-Control` atau `Expires` upstream mengharuskan.
Nilai `generated_at` asli dipertahankan dan hasil cache diberi penanda
`cached`. Data yang tidak tersedia **tidak** diinterpretasikan sebagai kondisi
aman. Kuota 60 request/menit dari rancangan AERIVA belum merupakan bukti bahwa
server produksinya telah menegakkan kebijakan tersebut.

Panggilan ke LocalLoop dan AERIVA berbagi **anggaran total sepuluh detik**.
Kegagalan jaringan dan HTTP 502/503/504 pada GET boleh dicoba ulang maksimal
sekali selama masih dalam anggaran waktu. HTTP 429 tidak dicoba ulang; header
`Retry-After` numerik dikembalikan bersama respons `unavailable` tanpa
menunggu melampaui anggaran permintaan. Tidak ada panggilan ke AERIVA apabila
kunci keluar belum dikonfigurasi.

## Keamanan dan keterbatasan

Layanan ini belum memiliki autentikasi pemanggil atau pembatasan pemakaian di
gateway sendiri. **Jangan publikasikan port 8780 di Internet** sebelum kontrol
akses ditambahkan; pemanggil tanpa batas dapat menghabiskan kuota AERIVA.
Jangan menanam kredensial layanan pada aplikasi Expo.

Kontrak sumber sesuai **spesifikasi AERIVA v1.0.0**, tetapi layanan inti AERIVA
belum diuji secara langsung pada waktu dokumentasi disusun. Pengujian adapter
menggunakan respons jaringan tiruan. Alamat HTTPS merupakan target, bukan bukti
layanan sudah aktif. Uji kunci, data prakiraan, error, dan integrasi
ujung-ke-ujung setelah AERIVA menyediakan layanan.

Adapter ini tidak memesan fasilitas CourtSlot atau membatalkan pendaftaran
secara otomatis. Kontrak implementasi CourtSlot masih perlu dikonfirmasi.
Layanan gabungan **tidak boleh** dideploy di STB bersama LocalLoop Core API.

Untuk berkas teks pengumpulan TST, lihat [`README.txt`](README.txt). Dokumentasi
proyek secara menyeluruh tersedia pada [`README.md`](../README.md) di akar
repositori.
