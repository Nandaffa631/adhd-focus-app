# Fokus v2

## Ringkasan
- Tampilan dirombak total: tema gelap/terang baru (`theme.py`), widget custom
  (`widgets.py`): progress ring, toast, badge poin, grafik mingguan, konfirmasi in-window.
- **Mulai Fokus** sekarang membuka layar penuh ala screensaver (`focus_screen.py`) dengan
  6 suasana: Aurora, Bintang, Napas, Hujan, Ombak, Minimal. Jam melayang pelan, kutipan
  berganti tiap 45 detik, kontrol dan kursor hilang otomatis setelah 3 detik.
- Tugas sekarang punya centang selesai, klik kanan (mulai fokus / selesai / hapus),
  dan dobel klik untuk langsung fokus.
- Statistik: menit hari ini, jumlah sesi, streak harian, grafik 7 hari.
- Dialog admin (PIN) didesain ulang, tanpa QMessageBox.

## Bug yang diperbaiki
- Penalti palsu -5 poin langsung setelah mulai fokus (masuk fullscreen memicu
  WindowDeactivate). Sekarang ada masa tenggang 2,5 detik.
- `DEFAULT_DATA.copy()` dangkal, jadi reset bisa mengubah konstanta. Sekarang deepcopy.
- Simpan data sekarang atomik (tulis file .tmp lalu replace); file korup disimpan
  sebagai `fokus_data.corrupt-<waktu>.json`, bukan dibuang.
- Atribut High-DPI sekarang diset sebelum `QApplication` dibuat.
- Tidak ada lagi QMessageBox yang bisa memicu re-entrancy saat sesi fokus.

## Perubahan teknis
- File baru: `theme.py`, `widgets.py`, `focus_screen.py`. File dihapus: `themes.py`, `hardlock.py`.
- Data baru: `tasks` berupa `{"text","done"}`, `sessions`, dan setting `dark_mode`,
  `scene`, `show_quotes`. Data v1 dimigrasi otomatis.
- `main.spec`: nama output jadi `Fokus` (`dist/Fokus`). `build_linux.sh` masih menyebut
  `dist/main`, sesuaikan kalau mau build Linux.

---

# Perubahan v1 (update sebelumnya)
## Bug fix (berlaku di Windows & Linux)
- **Fix loop penalti ganda**: pas keluar dari sesi fokus, nampilin dialog peringatan
  sendiri bisa memicu event yang sama lagi → dulu poin bisa kepotong berkali-kali
  sebelum sempat klik OK. Sekarang ada guard (`_handling_deactivate`) jadi cuma
  kepotong sekali.
- **Fix kalkulasi poin yang bisa salah**: dulu kalau kamu ganti pilihan durasi di
  combo box pas sesi fokus lagi jalan, poin di akhir dihitung pakai durasi yang
  baru dipilih, bukan yang beneran dipilih pas mulai. Sekarang durasi dikunci
  (`_locked_minutes`) pas `Mulai Fokus` ditekan, dan semua kontrol yang gak boleh
  diubah (durasi, tambah/pilih tugas, redeem reward, toggle tema, overview mode)
  otomatis di-disable selama sesi fokus jalan, lalu aktif lagi setelah selesai.
- **Nutup celah "keluar gratis"**: dulu nutup aplikasi (tombol X / Alt+F4) pas
  hard-lock aktif = keluar dari fokus tanpa penalti sama sekali. Sekarang ada
  konfirmasi + penalti poin yang sama kayak keluar biasa (sesuai kesepakatan:
  tetap simple, bukan blocking OS-level, cuma konsisten aja).
- Hapus duplikasi kode kecil di `build_ui()` (gak bug, tapi berantakan).

## Dukungan Linux
- **Lokasi data dipindah** dari "sebelah file exe/script" ke folder config
  standar per-OS:
  - Windows: `%APPDATA%\FokusApp\fokus_data.json`
  - Linux: `~/.local/share/FokusApp/fokus_data.json` (atau `$XDG_DATA_HOME`)
  - macOS: `~/Library/Application Support/FokusApp/fokus_data.json` (bonus, gak diminta tapi murah buat ditambahin)
  - Ada **migrasi otomatis**: kalau nemu `fokus_data.json` lama di sebelah
    script/exe, poin & history-nya dipindah ke lokasi baru sekali saja, gak hilang.
- **Font fallback**: `themes.py` sekarang punya daftar font
  (`Segoe UI` → `Ubuntu` → `Noto Sans` → `Cantarell` → sans-serif) biar tampilan
  gak aneh di Linux Mint/Ubuntu/GNOME.
- `main.spec` gak lagi bundle `fokus_data.json` ke dalam exe (udah gak
  kepake — datanya dibikin otomatis di folder config).
- `build_linux.sh` + `requirements.txt` ditambahin buat build binary Linux.

## Yang PERLU kamu tau (batasan, bukan bug)
- **PyInstaller gak bisa cross-compile.** Buat dapetin binary Linux, `build_linux.sh`
  ini harus dijalankan di mesin Linux beneran (laptop Mint kamu misalnya), bukan
  di Windows. Hasilnya nanti `dist/main` (ELF binary), bukan `.exe`.
- **Always-on-top + fullscreen di Linux Wayland** (default di GNOME versi baru)
  kadang gak selalu dihormati compositor — beda kelakuan dibanding X11/KDE.
  Ini keterbatasan level OS/compositor, bukan sesuatu yang bisa dipaksa dari
  sisi Qt app. Kalau nanti pas testing di Mint (Cinnamon, X11-based) seharusnya
  aman.
- Fitur "Cegah Alt+Tab" di flowchart itu sebenarnya bukan benar-benar blocking —
  ini deteksi setelah pindah window + penalti + auto-refocus (dan ini yang kita
  sepakati tetap dipertahankan, sesuai keputusan kamu buat pilih pendekatan simpel).

## Cara jalanin
```bash
pip install -r requirements.txt
python main.py
```

## Cara build
- **Windows**: `pyinstaller main.spec` (seperti biasa)
- **Linux**: `./build_linux.sh` (harus di mesin Linux)


## Distribusi
- Tambah build_windows.ps1, tools/make_icon.py (ikon di assets/), main.spec onefile tanpa UPX dan dengan ikon.
- GitHub Actions (.github/workflows/build.yml) build Windows dan Linux, lalu menaruh hasilnya di release 'latest' (cuma di Releases, gak di-commit ke repo).

