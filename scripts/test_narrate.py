"""Exercise edit/rebuild behavior with short stand-in clips and real MP3 encoding."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf
import narrate as n


class Reader:
    key = "test"
    sample_rate = 48000

    def __init__(self):
        self.config = self
        self.calls = []

    def clip(self, text, key):
        path = n.CACHE / (key + ".flac")
        if not path.exists():
            self.calls.append(text)
            sf.write(path, np.sin(np.arange(24000) / 20) * .2, self.sample_rate)
        return path


class Narration(unittest.TestCase):
    def test_edit(self):
        with TemporaryDirectory() as directory, patch.object(n, "OUT", Path(directory)), \
                patch.object(n, "CACHE", Path(directory)):
            path = n.OUT / "01_test.md"
            reader = Reader()
            path.write_text('# Chapter 1: Title\n\n*Ship.*\n\n***\n\nHe sat.')
            n.build(reader, path)
            self.assertEqual(reader.calls, ["Chapter 1: Title", "Ship.", "He sat."])
            mp3 = path.with_suffix(".mp3")
            original = mp3.stat().st_mtime_ns
            reader.calls.clear()
            n.build(reader, path)
            self.assertEqual(original, mp3.stat().st_mtime_ns)
            path.write_text(path.read_text().replace("sat", "stood"))
            n.build(reader, path, first_pass=True)
            self.assertEqual(reader.calls, [])
            self.assertEqual(original, mp3.stat().st_mtime_ns)
            n.build(reader, path)
            self.assertEqual(reader.calls, ["He stood."])
            cues = json.loads(path.with_suffix(".json").read_text())["cues"]
            self.assertEqual(cues[-1], {"seconds": 3.18, "text": "He stood."})
            self.assertGreater(sf.info(mp3).duration, 3.6)

    def test_pronunciation(self):
        self.assertEqual(n.spoken("Boathooks. Alanyi's boathook."), "Boat hooks. ah LAN yee's boat hook.")
        with TemporaryDirectory() as directory, patch.object(n, "OUT", Path(directory)), \
                patch.object(n, "CACHE", Path(directory)):
            path = n.OUT / "01_test.md"
            path.write_text("# Chapter 1\n\nAlanyi.\n\nA boathook.\n\nHe sat.")
            reader = Reader()
            with patch.object(n, "spoken", lambda text: text):
                n.build(reader, path)
            reader.calls.clear()
            n.build(reader, path)
            self.assertEqual(reader.calls, ["ah LAN yee.", "A boat hook."])
            cues = json.loads(path.with_suffix(".json").read_text())["cues"]
            self.assertEqual([c["text"] for c in cues[1:]], ["Alanyi.", "A boathook.", "He sat."])

    def test_book(self):
        for path in (n.ROOT / "chapters").glob("[0-9]*.md"):
            source = path.read_text(encoding="utf-8-sig")
            chunks = [text for text, _ in n.passages(source)]
            self.assertLessEqual(max(map(len, chunks)), 230)
            words = lambda line: "".join(c for c in line if c.isalnum())
            self.assertEqual(words(source), words("".join(chunks)), path)


if __name__ == "__main__":
    unittest.main()
