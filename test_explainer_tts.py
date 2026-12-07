import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import colab_runner
import explainer


class TestExplainerKokoroIntegration(unittest.TestCase):
    def test_worker_pins_include_tts_kokoro(self):
        ref, scripts = colab_runner.ColabRunner()._explainer_pins()
        self.assertEqual(len(ref), 40)
        self.assertIn("tts_kokoro.py", scripts)
        self.assertEqual(len(scripts["tts_kokoro.py"]), 64)

    def test_run_explainer_direct_passes_tts_and_skips_azure_when_kokoro(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            z = root / "in.zip"
            z.write_bytes(b"zip")
            out = root / "out"
            out.mkdir()
            for fname in ("01-shot.mp4", "01-shot.png", "project-分镜.jpg", "project-验收记录.json", "project-film.json"):
                (out / fname).write_bytes(b"ok")

            runner = colab_runner.ColabRunner()
            with mock.patch.object(runner, "_base_cmd", return_value=["colab"]), \
                 mock.patch.object(runner, "_run"), \
                 mock.patch.object(runner, "_upload_secret") as upload_sec, \
                 mock.patch("colab_runner.subprocess.run", return_value=mock.MagicMock(returncode=0)) as sub_run:
                runner.run_explainer_direct(
                    z,
                    out,
                    azure_key="secret-should-not-send",
                    tts="kokoro",
                    tts_voice="zm_yunxi",
                )

            upload_sec.assert_not_called()
            exec_code = sub_run.call_args.kwargs["input"]
            self.assertIn('"--tts", \'kokoro\'', exec_code)
            self.assertIn('"--tts-voice", \'zm_yunxi\'', exec_code)

    def test_explainer_cli_defaults_to_auto_zm_yunxi(self):
        with tempfile.TemporaryDirectory() as tmp:
            proj = Path(tmp) / "proj"
            proj.mkdir()
            (proj / "film.json").write_text('{"shots": [{"id": "s1", "narration": "你好"}]}', encoding="utf-8")
            with mock.patch.object(explainer.agent, "create_explainer", return_value={"id": "j1", "state": "queued", "prompt": "p", "size": "1x1"}), \
                 mock.patch.object(explainer.agent, "local_root", return_value=Path(tmp)), \
                 mock.patch.object(explainer.agent, "save"), \
                 mock.patch.object(explainer.runner, "run_explainer_direct") as run_direct, \
                 mock.patch.object(sys, "argv", ["explainer.py", str(proj), "--run"]):
                (Path(tmp) / "j1").mkdir()
                (Path(tmp) / "j1" / "input.zip").write_bytes(b"z")
                explainer.main()

            self.assertEqual(run_direct.call_args.kwargs["tts"], "auto")
            self.assertEqual(run_direct.call_args.kwargs["tts_voice"], "zm_yunxi")


if __name__ == "__main__":
    unittest.main()
