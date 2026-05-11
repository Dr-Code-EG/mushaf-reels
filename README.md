# 🌿 MushafReels — صانع الفيديوهات القرآنية

أداة عربية مفتوحة المصدر لإنتاج فيديوهات قرآنية احترافية تلقائياً، تعمل من Termux على الموبايل عبر داشبورد ويب أنيق بألوان فاتحة وتصميم عصري.

## المميزات الأساسية

- 🎙️ **١١٤ سورة** + **٢٥ قارئ** (العفاسي، الحصري، عبد الباسط، السديس، الشاطري وغيرهم).
- ⏱️ **حساب دقيق** لمدة كل آية بصوتها الأصلي عبر `ffprobe`.
- 🖼️ **خلفيات مخصصة**: ارفع صوراً وحدّد نطاق الآيات لكل صورة.
- ✨ **تأثيرات سينمائية**: Ken Burns, Pan, Fade, Crossfade.
- 🅰️ **خط مصحفي احترافي** (Amiri) مع تشكيل صحيح للحركات والأرقام العربية.
- 📐 **مقاسات متعددة**: 9:16 ريلز/تيك توك، 16:9 يوتيوب، 1:1 انستا، 4:5.
- 🎚️ **تحكم كامل** في الجودة (CRF/FPS/Preset) وحجم الخط والظلال.
- 🔄 **WebSocket** لمتابعة تقدم التركيب لحظياً.
- 💾 **قاعدة بيانات محلية** (SQLite) لحفظ المشاريع.

## التثبيت على Termux

```bash
pkg install -y git
git clone https://github.com/Dr-Code-EG/mushaf-reels.git
cd mushaf-reels
bash scripts/install.sh
```

## التشغيل

```bash
bash scripts/run.sh
```

ثم افتح المتصفح على: **http://127.0.0.1:8765**

## التثبيت على لينكس عادي (للتطوير)

```bash
sudo apt-get install -y python3 python3-venv ffmpeg fontconfig
git clone https://github.com/Dr-Code-EG/mushaf-reels.git
cd mushaf-reels
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
mkdir -p ~/.fonts
cp app/data/fonts/*.ttf ~/.fonts/
fc-cache -f ~/.fonts
python -m app.main
```

## المسارات الافتراضية

| المسار | الاستخدام |
| ---- | ---- |
| `~/mushaf-reels/cache/audio/` | ملفات الصوت (تُحمل مرة واحدة) |
| `~/mushaf-reels/cache/text/` | نصوص القرآن (JSON) |
| `~/mushaf-reels/projects/` | ملفات المشاريع والفيديوهات الناتجة |
| `~/mushaf-reels/uploads/` | الصور المرفوعة |
| `~/mushaf-reels/data.db` | قاعدة بيانات SQLite |

يمكن تغيير المسار الجذر بإعطاء قيمة لمتغير البيئة `MUSHAF_REELS_HOME`.

## المصادر

- نصوص الآيات: [alquran.cloud](https://alquran.cloud/api)
- صوتيات الآيات: [everyayah.com](https://everyayah.com)
- خط Amiri: [aliftype/amiri](https://github.com/aliftype/amiri) — رخصة OFL

## الترخيص

MIT — مع الإشارة إلى أن الفيديوهات المنتجة محمولة على القرآن الكريم، فلتكن النية خالصة.
