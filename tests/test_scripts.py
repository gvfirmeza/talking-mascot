"""uv run --with numpy --with pillow --with scipy python -m unittest discover tests"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "talking-mascot" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import numpy as np  # noqa: E402

import build  # noqa: E402
import mouth  # noqa: E402
import variants  # noqa: E402
import voice  # noqa: E402


def words(text):
    return [{"text": w, "start": float(i), "end": i + 0.8} for i, w in enumerate(text.split())]


class WordTimes(unittest.TestCase):
    def test_one_group_per_word(self):
        # "ab cd": one frame of silence, 2 + 2 phonemes around a space, one more of silence
        times = voice.word_times(["Oi,", "gente"], "ab cd", [1, 2, 2, 1, 3, 3, 1], 13.0)
        self.assertEqual(times, [(1.0, 5.0), (6.0, 12.0)])

    def test_number_read_as_two_words_stays_in_order(self):
        times = voice.word_times(["tem", "42", "anos"], "abc de f gh ijk", [1] * 17, 17.0)
        self.assertEqual(len(times), 3)
        flat = [t for pair in times for t in pair]
        self.assertEqual(flat, sorted(flat))

    def test_lone_dash_takes_no_time(self):
        times = voice.word_times(["a", "-", "b"], "a b", [1, 1, 1, 1, 1], 5.0)
        self.assertEqual(times[1][0], times[1][1])

    def test_elevenlabs_alignment(self):
        text = "Oi, tu"
        n = len(text)
        got = voice.character_times(text, {
            "characters": list(text), "character_start_times_seconds": [i / 10 for i in range(n)],
            "character_end_times_seconds": [(i + 1) / 10 for i in range(n)]})
        self.assertEqual(got, [(0.0, 0.3), (0.4, 0.6)])


class Cues(unittest.TestCase):
    said = words("Você recorta, você grava a voz")

    def test_ignores_case_accents_and_punctuation(self):
        self.assertEqual(build.find_cue("VOCE", self.said, 0, ""), 0)
        self.assertEqual(build.find_cue("recorta", self.said, 0, ""), 1)

    def test_nth_phrase_and_seconds(self):
        self.assertEqual(build.find_cue("você#2", self.said, 0, ""), 2)
        self.assertEqual(build.find_cue("grava a voz", self.said, 0, ""), 3)
        self.assertEqual(build.find_cue("1.5s", self.said, 10, ""), 11.5)

    def test_unknown_word_stops_the_build(self):
        with self.assertRaises(SystemExit):
            build.find_cue("nunca", self.said, 0, "")


class Variants(unittest.TestCase):
    script = {
        "lang": ["en", "pt"], "format": ["vertical", "wide"], "theme": {"bg": "#fff"}, "voice": {"speed": 1.1},
        "segments": [{"text": {"en": "Hello!", "pt": "Oi!"}, "pose": "hello",
                      "visual": {"type": "video", "src": {"vertical": "a.mp4", "default": {"en": "b.mp4", "pt": "c.mp4"}}}}],
    }

    def test_each_version_reads_its_own_values(self):
        pt = variants.resolve(self.script, "pt", "wide")
        self.assertEqual(pt["segments"][0]["text"], "Oi!")
        self.assertEqual(pt["segments"][0]["visual"]["src"], "c.mp4")
        self.assertEqual((pt["theme"], pt["voice"]), ({"bg": "#fff"}, {"speed": 1.1}))
        self.assertEqual(variants.resolve(self.script, "en")["segments"][0]["visual"]["src"], "a.mp4")

    def test_a_script_from_v1_is_left_alone(self):
        old = {"title": "x", "lang": "en", "segments": [{"text": "Hi", "say": "Hi"}]}
        self.assertEqual(variants.resolve(old, "en"), {**old, "format": "vertical"})
        self.assertEqual(variants.video_name("v", old, "en", "vertical"), "v.mp4")

    def test_names_tell_the_versions_apart(self):
        names = {variants.video_name("v", self.script, l, f) for l in ("en", "pt") for f in variants.FORMATS}
        self.assertEqual(len(names), 6)
        self.assertIn("v.pt.wide.mp4", names)

    def test_missing_translation_unknown_language_and_format_stop(self):
        gap = {**self.script, "segments": [{"text": {"en": "Hello!"}}]}
        for call in (lambda: variants.resolve(gap, "pt"), lambda: variants.languages(self.script, "fr"),
                     lambda: variants.formats(self.script, "round")):
            with self.assertRaises(SystemExit):
                call()

    def test_a_voice_has_to_speak_the_language(self):
        base = {"lang": ["en", "pt"], "segments": [{"text": "Oi"}]}
        with self.assertRaises(SystemExit):
            voice.plan({**base, "voice": {"id": "af_heart"}}, "pt")
        voice.plan({**base, "voice": {"en": {"id": "af_heart"}, "pt": {"id": "pm_alex"}}}, "pt")
        voice.plan({**base, "voice": {"id": "bf_emma"}}, "en")


class Pages(unittest.TestCase):
    def split(self, text):
        return [" ".join(w["text"] for w in p) for p in build.split_pages(words(text))]

    def test_one_sentence_per_page(self):
        self.assertEqual(self.split("Fala, dev! Olha isso aqui."), ["Fala, dev!", "Olha isso aqui."])

    def test_long_sentence_splits_at_a_comma_and_keeps_every_word(self):
        text = "one two three four five six seven eight nine, ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen"
        pages = self.split(text)
        self.assertTrue(pages[0].endswith("nine,"))
        self.assertEqual(" ".join(pages), text)


class Theme(unittest.TestCase):
    def test_accent_becomes_readable(self):
        for colour, card in (("#FFE600", "#FFFFFF"), ("#1a1a80", "#101418"), ("#f55", "#fff")):
            self.assertGreaterEqual(build.contrast(build.readable(colour, card), card), 4.5)


class Slicing(unittest.TestCase):
    def cut(self, image, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            image.save(f"{tmp}/sheet.png")
            subprocess.run([sys.executable, SCRIPTS / "slice_sheet.py", f"{tmp}/sheet.png", f"{tmp}/out", *flags], check=True, capture_output=True)
            manifest = json.loads(Path(f"{tmp}/out/poses.json").read_text())["poses"]
            return manifest, [Image.open(f"{tmp}/out/{p['file']}").copy() for p in manifest]

    def sheet(self, background):
        im = Image.new("RGB", (900, 600), background)
        d = ImageDraw.Draw(im)
        for x, y in ((40, 60), (340, 90), (660, 40), (60, 340), (350, 330), (640, 350)):  # uneven on purpose
            d.ellipse((x, y, x + 170, y + 200), fill="#2060d0")
        d.ellipse((600, 60, 630, 90), fill="#ffaa00")  # a loose effect beside the third pose
        d.ellipse((90, 100, 150, 160), fill=background)  # a gap inside the first
        return im

    def test_uneven_sheet_in_reading_order_on_any_flat_colour(self):
        for background in ("#ffffff", "#00ff00"):
            poses, images = self.cut(self.sheet(background))
            self.assertEqual(len(poses), 6)
            self.assertGreater(poses[2]["size"][0], poses[0]["size"][0] + 20)  # took its effect along
            for im in images:
                self.assertEqual(im.getpixel((0, 0))[3], 0)
                self.assertEqual(im.getpixel((im.width // 2, im.height - 30))[:3], (0x20, 0x60, 0xD0))

    def test_holes_are_kept_until_asked(self):
        gap = (84, 74)
        self.assertEqual(self.cut(self.sheet("#ffffff"))[1][0].getpixel(gap)[3], 255)
        self.assertEqual(self.cut(self.sheet("#ffffff"), "--cut-holes", "1")[1][0].getpixel(gap)[3], 0)


class Mouth(unittest.TestCase):
    box = [25, 45, 75, 80]

    def face(self, opened=True):
        im = Image.new("RGBA", (300, 300), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse((20, 20, 280, 280), fill="#f08060", outline="#a03030", width=6)
        if opened:
            d.chord((95, 90, 205, 220), 0, 180, fill="#7a1830", outline="#201010", width=5)
        else:
            d.arc((95, 90, 205, 200), 20, 160, fill="#201010", width=5)
        return np.asarray(im).astype(float) / 255

    def test_it_shuts_and_leaves_the_rest_alone(self):
        face = self.face()
        mask, off_skin = mouth.find_mouth(face, self.box)
        shape = mouth.lips(face, mask, off_skin)
        dark = [(mouth.lab(mouth.pull_up(face, shape, o)[..., :3])[60:240, 60:240, 0] < 30).sum() for o in (0.05, 0.5, 1)]
        self.assertLess(dark[0], dark[2] * 0.45)
        self.assertLess(dark[0], dark[1])
        self.assertLess(dark[1], dark[2])
        shut = mouth.pull_up(face, shape, 0.05)
        self.assertTrue(np.allclose(shut[:145], face[:145]))
        self.assertTrue(np.allclose(shut[270:], face[270:]))  # the outline of the face stays put

    def test_a_box_that_cuts_the_mouth_or_has_none_is_refused(self):
        for image, box in ((self.face(), [25, 45, 75, 65]), (self.face(opened=False), self.box), (self.face(), [0, 0, 5, 5])):
            with self.assertRaises(mouth.Unusable):
                mouth.find_mouth(image, box)

    def test_it_is_optional(self):
        papo = SCRIPTS.parent / "assets" / "papo"
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(papo, f"{tmp}/papo")
            subprocess.run([sys.executable, SCRIPTS / "mouth.py", f"{tmp}/papo", "--remove", "hello"], check=True, capture_output=True)
            poses = {p["id"]: p for p in json.loads(Path(f"{tmp}/papo/poses.json").read_text())["poses"]}
            self.assertNotIn("mouth", poses["hello"])
            self.assertTrue(all(Path(f"{tmp}/papo/{f}").exists() for p in poses.values() for f in [p["file"], *p.get("mouth", [])]))
            self.assertFalse(list(Path(f"{tmp}/papo").glob("hello.mouth*")))


if __name__ == "__main__":
    unittest.main()
