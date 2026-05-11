#!/data/data/com.termux/files/usr/bin/bash
# MushafReels — Termux installer
set -e

echo ""
echo "  🌿 MushafReels — تثبيت تلقائي على Termux"
echo "  ----------------------------------------"
echo ""

if ! command -v pkg >/dev/null 2>&1; then
  echo "❌ هذا السكربت مخصص لبيئة Termux (Android)."
  echo "   على لينكس عادي استخدم: python -m venv .venv && .venv/bin/pip install -e ."
  exit 1
fi

echo "→ تحديث حزم Termux..."
pkg update -y
pkg upgrade -y

echo "→ تثبيت الحزم الأساسية..."
pkg install -y python ffmpeg git fontconfig clang make pkg-config libjpeg-turbo libpng

echo "→ إعداد البيئة الافتراضية..."
cd "$(dirname "$0")/.."
python -m venv .venv
. .venv/bin/activate

echo "→ تثبيت اعتمادات Python..."
pip install --upgrade pip
pip install -e .

echo "→ تسجيل خط Amiri في النظام..."
FONTS_SRC="$(pwd)/app/data/fonts"
FONTS_DST="$HOME/.fonts"
mkdir -p "$FONTS_DST"
cp "$FONTS_SRC"/*.ttf "$FONTS_DST/" 2>/dev/null || true
fc-cache -f "$FONTS_DST" || true

echo ""
echo "✅ تم التثبيت بنجاح"
echo "   شغل الأداة الآن بالأمر:   bash scripts/run.sh"
echo "   ثم افتح المتصفح على:       http://127.0.0.1:8765"
echo ""
