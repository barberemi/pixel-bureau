"""La vidéo de présentation (python3 -m unittest tests/test_video.py) : ses réglages suivent la visite de la démo. Le tournage
(Chrome, ffmpeg) ne se joue pas ici."""
import os, sys, tempfile, unittest, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import demo, video  # noqa: E402


class VideoTest(unittest.TestCase):
    def test_one_shot_per_step_under_a_minute(self):
        self.assertEqual(len(video.PLANS), len(demo.CLICS))
        self.assertLess(sum(p[0] for p in video.PLANS) + video.CARTON, 60)
        for duree, _, textes in video.PLANS:
            self.assertTrue(all(0 <= s < duree for s, _ in textes))

    def test_the_camera_stays_inside_the_page(self):
        for duree, cles, _ in video.PLANS:
            for k in range(int(duree * 10) + 1):
                x, y, w, h = video.camera(cles, k / 10)
                self.assertTrue(x >= 0 and y >= 0 and x + w <= video.W + 1e-6 and y + h <= video.H + 1e-6, (cles, k))
        self.assertEqual(video.camera([(1, (640, 360, 1280)), (2, (640, 360, 640))], 9), (320, 180, 640, 360))

    def test_the_voice_says_production(self):
        self.assertEqual(video.dit("C'est en prod."), "C'est en production.")
        self.assertEqual(video.dit("tes agents IA ?"), "tes agents I.A. ?")

    def test_the_music_lasts_as_long_as_the_film(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "m.wav")
            video.musique(f, 2, [0.5], hz=8000)
            with wave.open(f) as w:
                self.assertEqual(w.getnframes() / w.getframerate(), 2)
                self.assertTrue(any(w.readframes(8000)))


if __name__ == "__main__":
    unittest.main()
