# Fokus

Aplikasi fokus untuk ADHD. Pilih satu tugas, tekan **Mulai Fokus**, dan layar berubah
jadi suasana tenang layar penuh sampai sesi selesai. Fokus dapat poin, kabur dari sesi
kena penalti, poin bisa ditukar hadiah buatanmu sendiri.

## Download (tanpa Python)

Siap jalan, tinggal unduh dari halaman [Releases](https://github.com/Nandaffa631/adhd-focus-app/releases/latest).

**Windows**
1. Unduh [**Fokus.exe**](https://github.com/Nandaffa631/adhd-focus-app/releases/latest/download/Fokus.exe).
2. Klik dua kali. Karena belum ditandatangani, Windows SmartScreen mungkin muncul: klik **More info**, lalu **Run anyway**.

**Linux** (Ubuntu 22.04+, Linux Mint 21+, atau yang setara)
1. Unduh [**Fokus-linux-x64.tar.gz**](https://github.com/Nandaffa631/adhd-focus-app/releases/latest/download/Fokus-linux-x64.tar.gz).
2. Ekstrak: `tar -xzf Fokus-linux-x64.tar.gz`
3. Jalankan langsung dengan `./Fokus`, atau pasang ke menu aplikasi dengan `./install.sh`.

File di Releases dibuat otomatis oleh GitHub Actions setiap kode berubah.

## Fitur
- Layar fokus ala screensaver dengan 6 suasana: Aurora, Bintang, Napas, Hujan, Ombak, Minimal.
- Jam besar yang melayang pelan, cincin progres, kutipan penyemangat.
- Daftar tugas dengan centang, klik kanan, dan dobel klik untuk mulai fokus.
- Durasi 5 sampai 180 menit (chip cepat 10, 15, 25, 45, 60, 90).
- Poin = menit x pengali. Keluar dari layar fokus atau menyerah memotong poin.
- Hadiah dengan bar progres menuju harga, tukar dengan satu klik.
- Statistik hari ini, streak, dan grafik 7 hari.
- Tema gelap dan terang.
- Menu admin (PIN bawaan `1234`, bisa diganti) untuk atur durasi, pengali, penalti,
  suasana bawaan, tugas, hadiah, dan riwayat.

## Menjalankan
```bash
pip install -r requirements.txt
python main.py
```
Butuh Python 3.9+ dan PyQt5 5.15.

## Build
- Windows: `.\build_windows.ps1` (hasil di `dist\Fokus.exe`, salinan di `download\windows\`)
- Linux: `./build_linux.sh` (harus di mesin Linux, hasil di `download/linux/`)
- Otomatis: `.github/workflows/build.yml` build kedua versi di GitHub, lalu memperbarui
  release `latest`.
- Folder `download/` hasil build lokal tidak ikut di-commit.

## Pintasan di layar fokus
| Tombol | Fungsi |
|---|---|
| Spasi | Jeda / lanjut |
| S atau panah kanan | Ganti suasana |
| F | Tampil/sembunyikan kutipan |
| Esc | Menyerah (dengan konfirmasi) |

Gerakkan mouse untuk memunculkan tombol kontrol. Setelah 3 detik diam, tombol dan
kursor hilang lagi.

## Lokasi data
- Windows: `%APPDATA%\FokusApp\fokus_data.json`
- Linux: `~/.local/share/FokusApp/fokus_data.json`
- macOS: `~/Library/Application Support/FokusApp/fokus_data.json`

File data lama di sebelah exe/script dimigrasi otomatis sekali saja.

## Catatan
Kunci layar ini bukan blokir tingkat OS. Aplikasi mendeteksi kalau kamu pindah jendela,
memotong poin, lalu menarik fokus kembali. Di Linux Wayland, perilaku always-on-top
tergantung compositor.

## Struktur kode
`main.py` (entry), `ui_timer.py` (jendela utama), `focus_screen.py` (layar fokus),
`ui_overview.py` (admin), `data_manager.py` (data), `theme.py` dan `widgets.py` (tampilan).

