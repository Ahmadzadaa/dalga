import io
import json
import os
import unittest
from unittest.mock import patch
from dalga import voice


class Resp(io.BytesIO):
    status = 200
    headers = {}
    def __enter__(self): return self
    def __exit__(self, *a): pass


class STT(unittest.TestCase):
    def test_off_without_key(self):
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": ""}):
            self.assertFalse(voice.config()["stt"])
            self.assertIsNone(voice.transcribe(b"x" * 5000, "audio/webm"))

    def test_request_and_cleanup(self):
        sent = {}
        def fake(req, timeout):
            sent["url"], sent["body"], sent["headers"] = req.full_url, req.data, dict(req.headers)
            return Resp(json.dumps({"text": " (musiqi) Həftəlik 2 GB   neçəyədir? "}).encode())
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k-test"}), patch("urllib.request.urlopen", fake):
            self.assertTrue(voice.config()["stt"])
            self.assertEqual(voice.transcribe(b"\x1a" * 5000, "audio/webm;codecs=opus"), "Həftəlik 2 GB neçəyədir?")
        self.assertEqual(sent["url"], voice.STT_API)
        self.assertIn(b'name="language_code"\r\n\r\naz', sent["body"])
        self.assertIn(b'name="model_id"', sent["body"])
        self.assertEqual(sent["headers"]["Xi-api-key"], "k-test")

    def test_rejects_bad_input(self):
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}):
            self.assertIsNone(voice.transcribe(b"x" * 10, "audio/webm"))
            self.assertIsNone(voice.transcribe(b"x" * 5000, "text/html"))
            self.assertIsNone(voice.transcribe(b"x" * (voice.MAX_AUDIO + 1), "audio/webm"))

    def test_service_error_is_none(self):
        def boom(req, timeout): raise OSError("down")
        with patch.dict(os.environ, {"ELEVENLABS_API_KEY": "k"}), patch("urllib.request.urlopen", boom):
            self.assertIsNone(voice.transcribe(b"x" * 5000, "audio/webm"))


if __name__ == "__main__":
    unittest.main()
