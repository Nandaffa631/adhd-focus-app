#!/usr/bin/env bash
# build_linux.sh - build binary Linux buat aplikasi Fokus
#
# PENTING: PyInstaller gak bisa cross-compile. Script ini HARUS dijalankan
# di mesin Linux beneran (atau container/VM Linux). Alternatifnya, biarkan
# GitHub Actions (.github/workflows/build.yml) yang build otomatis.
#
# Cara pakai:
#   chmod +x build_linux.sh
#   ./build_linux.sh
#
# Hasil:
#   download/linux/Fokus                  binary (bisa langsung ./Fokus)
#   download/linux/Fokus-linux-x64.tar.gz paket + install.sh + Fokus.desktop

set -euo pipefail
cd "$(dirname "$0")"

echo "== Cek Python & pip =="
python3 --version

echo "== Install dependencies =="
python3 -m pip install --user -r requirements.txt

echo "== Bikin ikon =="
QT_QPA_PLATFORM=offscreen python3 tools/make_icon.py

echo "== Build pakai PyInstaller =="
python3 -m PyInstaller main.spec --noconfirm --clean

echo "== Kemas =="
OUT=download/linux
PKG=build/pkg
rm -rf "$PKG"
mkdir -p "$OUT" "$PKG"
cp dist/Fokus "$OUT/Fokus"
chmod +x "$OUT/Fokus"

cp dist/Fokus "$PKG/Fokus"
cp assets/icon.png "$PKG/icon.png"
cat > "$PKG/Fokus.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Fokus
Comment=Aplikasi fokus untuk ADHD
Exec=Fokus
Icon=fokus
Terminal=false
Categories=Utility;
EOF
cat > "$PKG/install.sh" <<'EOF'
#!/usr/bin/env bash
# Pasang Fokus untuk user saat ini (tanpa sudo).
set -e
cd "$(dirname "$0")"
mkdir -p ~/.local/bin ~/.local/share/applications ~/.local/share/icons/hicolor/256x256/apps
install -m 755 Fokus ~/.local/bin/Fokus
install -m 644 icon.png ~/.local/share/icons/hicolor/256x256/apps/fokus.png
sed "s|^Exec=.*|Exec=$HOME/.local/bin/Fokus|" Fokus.desktop > ~/.local/share/applications/Fokus.desktop
chmod 644 ~/.local/share/applications/Fokus.desktop
update-desktop-database ~/.local/share/applications 2>/dev/null || true
echo "Terpasang. Cari 'Fokus' di menu aplikasi, atau jalankan: ~/.local/bin/Fokus"
EOF
chmod +x "$PKG/install.sh" "$PKG/Fokus"
tar -C "$PKG" -czf "$OUT/Fokus-linux-x64.tar.gz" Fokus icon.png Fokus.desktop install.sh

echo ""
echo "Selesai:"
ls -lh "$OUT"
