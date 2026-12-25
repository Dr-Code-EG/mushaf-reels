"""Unit tests for the pure-logic parts (no network, no ffmpeg)."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.core.ass_builder import AssStyle, build_ass
from app.core.quran_fetcher import clean_ayah_text, validate_reciter_folder
from app.core.timeline_builder import build_timeline


def ayah(n, dur=2.0, translation=""):
    return SimpleNamespace(number=n, text=f"آية {n}", audio_path=Path(f"{n}.mp3"),
                           duration=dur, translation=translation)


class TestCleanText(unittest.TestCase):
    def test_basmala_stripped_outside_fatiha(self):
        t = clean_ayah_text(112, 1, "بِسْمِ ٱللَّهِ ٱلرَّحْمَٰنِ ٱلرَّحِيمِ قُلْ هُوَ ٱللَّهُ أَحَدٌ")
        self.assertEqual(t, "قُلْ هُوَ ٱللَّهُ أَحَدٌ")

    def test_basmala_kept_in_fatiha_and_bom_stripped(self):
        self.assertTrue(clean_ayah_text(1, 1, "﻿بِسْمِ ٱللَّهِ").startswith("بِسْمِ"))

    def test_reciter_validation(self):
        self.assertEqual(validate_reciter_folder("Alafasy_128kbps"), "Alafasy_128kbps")
        with self.assertRaises(ValueError):
            validate_reciter_folder("../etc")


class TestTimeline(unittest.TestCase):
    def test_ranges_tile_without_gaps(self):
        ayahs = [ayah(i) for i in range(1, 6)]  # 10s total
        tl = build_timeline(ayahs, [
            {"path": "a.jpg", "ayah_start": 2, "ayah_end": 3},
            {"path": "b.jpg", "ayah_start": 5, "ayah_end": 5},
        ])
        self.assertEqual(tl.images[0].start, 0.0)
        self.assertEqual(tl.images[-1].end, tl.duration_total)
        self.assertEqual(sum(i.end - i.start for i in tl.images),
                         tl.duration_total)

    def test_translation_carried(self):
        tl = build_timeline([ayah(1, translation="In the name")], [])
        self.assertEqual(tl.ayahs[0].translation, "In the name")


class TestAss(unittest.TestCase):
    def test_watermark_translation_title(self):
        tl = build_timeline([ayah(1, translation="In the name of Allah")], [])
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "s.ass"
            build_ass(out, 1080, 1920, tl.ayahs, AssStyle(),
                      watermark_text="@Chan{nel}", surah_title="سورة الفاتحة")
            text = out.read_text(encoding="utf-8")
        self.assertIn("Style: Watermark", text)
        self.assertIn("@Chan\\{nel\\}", text)
        self.assertIn("In the name of Allah", text)
        self.assertIn("سورة الفاتحة", text)


if __name__ == "__main__":
    unittest.main()
