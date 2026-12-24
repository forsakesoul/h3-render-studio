"""Optional google-colab-cli orchestrator for H3 Studio.

Starts, monitors, and stops headless Colab GPU (H3) and CPU high-RAM (explainer)
workers without opening a browser notebook. Heavy assets (40 GB H3 weights,
ComfyUI dependencies, Chrome/motion-use runtime) remain strictly in Colab +
Google Drive. Never transmits Drive refresh_token or client_secret to the VM,
and never passes secrets via `colab exec --env` (which writes history.jsonl).
"""
import os
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from collections import deque
from pathlib import Path

from promo import Refused

HERE = Path(__file__).resolve().parent
SESSIONS = {"h3": "h3-studio-gpu", "explainer": "h3-studio-explainer"}
VALID_GPUS = ("T4", "L4", "G4", "A100", "H100")
UPLOAD_FILES = ("drive_cache.py", "workflow.py", "worker.py", "template.json")
MAX_LOG_LINES = 160


def find_colab_binary():
    found = shutil.which("colab")
    if found:
        return found
    candidate = Path.home() / ".local/bin/colab"
    return str(candidate) if candidate.is_file() else None


def cli_config_path():
    return Path.home() / ".config/colab-h3/colab-cli-sessions.json"


def _session_present(sessions_text, name):
    for line in (sessions_text or "").splitlines():
        parts = line.split()
        if parts and parts[0].strip("[]") == name:
            return True
        cells = [c.strip().strip("[]") for c in line.replace("│", "|").split("|") if c.strip()]
        if cells and cells[0] == name:
            return True
    return False


class ColabRunner:
    def __init__(self):
        self._lock = threading.Lock()
        self._runs = {}
        self._procs = {}

    def available(self):
        return find_colab_binary() is not None

    def _base_cmd(self):
        binary = find_colab_binary()
        if not binary:
            raise Refused("未安装 google-colab-cli，请先运行 uv tool install google-colab-cli")
        cfg = cli_config_path()
        cfg.parent.mkdir(parents=True, exist_ok=True)
        return [binary, "--config", str(cfg)]

    def _run(self, args, *, check=True, input_text=None, timeout=120):
        cmd = self._base_cmd() + list(args)
        res = subprocess.run(cmd, input=input_text, capture_output=True, text=True, timeout=timeout)
        if check and res.returncode != 0:
            detail = (res.stderr or res.stdout or "").strip()
            raise RuntimeError(f"colab {' '.join(args[:2])} failed ({res.returncode}): {detail[-400:]}")
        return res

    def _upload_secret(self, session, value, remote_path):
        fd, tmp = tempfile.mkstemp(prefix=".h3-studio-sec-", suffix=".tmp")
        tmp_path = Path(tmp)
        try:
            os.chmod(tmp_path, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(value)
            self._run(["upload", "-s", session, str(tmp_path), remote_path], timeout=120)
        finally:
            try:
                tmp_path.unlink()
            except FileNotFoundError:
                pass

    def _append_log(self, kind, line):
        with self._lock:
            run = self._runs.get(kind)
            if run is not None:
                run["lines"].append(line.rstrip("\r\n"))

    def status(self, *, query_remote=True):
        avail = self.available()
        sessions_text = ""
        usage_text = ""
        error = ""
        if avail and query_remote:
            try:
                sessions_text = self._run(["sessions"], check=False, timeout=20).stdout.strip()
                usage_text = self._run(["usage"], check=False, timeout=20).stdout.strip()
            except Exception as exc:
                error = str(exc)[:180]
        with self._lock:
            runs = {
                k: {
                    "kind": k,
                    "session": v["session"],
                    "state": v["state"],
                    "hardware": v["hardware"],
                    "auto_stop": v["auto_stop"],
                    "started": v["started"],
                    "finished": v["finished"],
                    "error": v["error"],
                    "lines": list(v["lines"]),
                }
                for k, v in self._runs.items()
            }
        return {
            "available": avail,
            "sessions": sessions_text,
            "usage": usage_text,
            "error": error,
            "runs": runs,
        }

    def start(
        self,
        kind,
        *,
        queue_id,
        cache_id,
        access_token_fn,
        scope="github",
        gpu="T4",
        high_mem=None,
        auto_stop=True,
        idle_timeout=25,
        azure_key="",
    ):
        if kind not in SESSIONS:
            raise Refused("未知的渲染类型")
        if kind == "h3" and gpu not in VALID_GPUS:
            raise Refused("不支持的 GPU 规格")
        if not self.available():
            raise Refused("未安装 google-colab-cli，请先运行 uv tool install google-colab-cli")

        session = SESSIONS[kind]
        use_high_mem = (kind == "explainer") if high_mem is None else bool(high_mem)
        hardware = f"GPU {gpu}" + (" · High RAM" if use_high_mem else "") if kind == "h3" else ("CPU · High RAM" if use_high_mem else "CPU")

        with self._lock:
            existing = self._runs.get(kind)
            if existing and existing["state"] in ("starting", "running"):
                raise Refused("该类型的 Colab 工作节点已在运行")
            # Mint the Drive access token up front so Keychain / config errors surface synchronously.
            token = access_token_fn()
            run = {
                "session": session,
                "state": "starting",
                "hardware": hardware,
                "auto_stop": bool(auto_stop),
                "started": int(time.time()),
                "finished": 0,
                "error": "",
                "lines": deque(maxlen=MAX_LOG_LINES),
            }
            self._runs[kind] = run

        worker_thread = threading.Thread(
            target=self._run_worker_thread,
            args=(kind, session, token, queue_id, cache_id, scope, gpu, use_high_mem, bool(auto_stop), int(idle_timeout), azure_key),
            daemon=True,
        )
        worker_thread.start()
        return self.status(query_remote=False)

    def _run_worker_thread(self, kind, session, token, queue_id, cache_id, scope, gpu, high_mem, auto_stop, idle_timeout, azure_key):
        run_id = uuid.uuid4().hex[:10]
        remote_dir = "/content/h3-studio-runner"
        remote_token = f"/content/.h3-studio-drive-{run_id}"
        remote_azure = f"/content/.h3-studio-az-{run_id}" if (kind == "explainer" and azure_key) else None
        try:
            self._append_log(kind, f"[studio] 检查 Colab 会话 {session}…")
            sess_out = self._run(["sessions"], check=False, timeout=30).stdout
            if _session_present(sess_out, session):
                self._append_log(kind, f"[studio] 复用已存活的 Colab 会话 {session}（保留云端热缓存）")
            else:
                new_args = ["new", "-s", session]
                if kind == "h3":
                    new_args.extend(["--gpu", gpu])
                if high_mem:
                    new_args.append("--high-mem")
                self._append_log(kind, f"[studio] 正在申请 Colab 运行时（{' '.join(new_args)}）…")
                self._run(new_args, timeout=180)

            self._run(
                ["exec", "-s", session, "--timeout", "60"],
                input_text=f"from pathlib import Path\nPath({remote_dir!r}).mkdir(parents=True, exist_ok=True)\n",
                timeout=90,
            )
            for fname in UPLOAD_FILES:
                self._run(["upload", "-s", session, str(HERE / fname), f"{remote_dir}/{fname}"], timeout=120)
            self._upload_secret(session, token, remote_token)
            if remote_azure:
                self._upload_secret(session, azure_key, remote_azure)

            with self._lock:
                self._runs[kind]["state"] = "running"

            bootstrap = f"""
import sys
from pathlib import Path

runner_dir = Path({remote_dir!r})
if str(runner_dir) not in sys.path:
    sys.path.insert(0, str(runner_dir))

VIDEO_TEMPLATE = (runner_dir / "template.json").read_text(encoding="utf-8")
ns = {{"VIDEO_TEMPLATE": VIDEO_TEMPLATE}}
exec((runner_dir / "workflow.py").read_text(encoding="utf-8"), ns)
exec((runner_dir / "worker.py").read_text(encoding="utf-8"), ns)
ns["render_waiting"](
    {queue_id!r},
    {scope!r},
    kind={kind!r},
    idle_timeout={idle_timeout!r},
    cache_id={cache_id!r},
    token_file={remote_token!r},
    azure_key_file={remote_azure!r},
)
"""
            cmd = self._base_cmd() + ["exec", "-s", session, "--timeout", "0"]
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
            )
            with self._lock:
                self._procs[kind] = proc
            assert proc.stdin is not None and proc.stdout is not None
            proc.stdin.write(bootstrap)
            proc.stdin.close()
            for line in proc.stdout:
                self._append_log(kind, line)
            code = proc.wait()
            with self._lock:
                self._procs.pop(kind, None)
                run = self._runs[kind]
                if run["state"] == "stopping":
                    run["state"] = "idle"
                elif code == 0:
                    run["state"] = "done"
                else:
                    run["state"] = "failed"
                    run["error"] = f"Colab 执行退出码 {code}"
                run["finished"] = int(time.time())
        except Exception as exc:
            self._append_log(kind, f"[studio] 错误：{exc}")
            with self._lock:
                self._procs.pop(kind, None)
                run = self._runs[kind]
                run["state"] = "failed"
                run["error"] = str(exc)[:180]
                run["finished"] = int(time.time())
        finally:
            if auto_stop:
                self._append_log(kind, f"[studio] 自动释放 Colab 会话 {session}…")
                try:
                    self._run(["stop", "-s", session], check=False, timeout=60)
                except Exception as exc:
                    self._append_log(kind, f"[studio] 释放会话异常：{exc}")

    def stop(self, kind):
        if kind not in SESSIONS:
            raise Refused("未知的渲染类型")
        session = SESSIONS[kind]
        with self._lock:
            proc = self._procs.pop(kind, None)
            run = self._runs.get(kind)
            if run:
                run["state"] = "stopping"
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        if self.available():
            self._run(["stop", "-s", session], check=False, timeout=60)
        with self._lock:
            run = self._runs.get(kind)
            if run:
                run["state"] = "idle"
                run["finished"] = int(time.time())
                run["lines"].append(f"[studio] 已停止并释放会话 {session}")
        return self.status(query_remote=False)

    def url(self, kind):
        if kind not in SESSIONS:
            raise Refused("未知的渲染类型")
        session = SESSIONS[kind]
        res = self._run(["url", "-s", session], timeout=30)
        url = ""
        for line in res.stdout.splitlines():
            line = line.strip()
            if line.startswith("https://"):
                url = line
                break
        if not url:
            raise Refused(f"会话 {session} 当前未运行")
        return {"session": session, "url": url}

    def _explainer_pins(self):
        """Read EXPLAINER_REF and EXPLAINER_SCRIPTS from worker.py without importing Colab-only deps."""
        import ast

        tree = ast.parse((HERE / "worker.py").read_text(encoding="utf-8"))
        found = {}
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                name = node.targets[0].id
                if name in ("EXPLAINER_REF", "EXPLAINER_SCRIPTS"):
                    found[name] = ast.literal_eval(node.value)
        return found["EXPLAINER_REF"], found["EXPLAINER_SCRIPTS"]

    def run_explainer_direct(
        self,
        input_zip,
        dest_folder,
        *,
        target_mb=5.0,
        region="japanwest",
        high_mem=True,
        azure_key="",
        tts="auto",
        tts_voice="zm_yunxi",
        keep=False,
        session="h3-studio-explainer",
    ):
        """Render an explainer job zip directly on Colab CPU via google-colab-cli and download deliverables."""
        import hashlib

        explainer_ref, explainer_scripts = self._explainer_pins()

        input_zip = Path(input_zip)
        dest_folder = Path(dest_folder)
        zip_sha = hashlib.sha256(input_zip.read_bytes()).hexdigest()
        run_id = uuid.uuid4().hex[:10]
        remote_root = f"/content/h3-explainer-direct-{run_id}"
        effective_azure = azure_key if tts in ("auto", "azure") else ""
        remote_az = f"/content/.h3-studio-az-{run_id}" if effective_azure else None

        sess_out = self._run(["sessions"], check=False, timeout=30).stdout
        if not _session_present(sess_out, session):
            new_args = ["new", "-s", session]
            if high_mem:
                new_args.append("--high-mem")
            self._run(new_args, timeout=180)

        try:
            self._run(
                ["exec", "-s", session, "--timeout", "60"],
                input_text=f"from pathlib import Path\nPath({remote_root!r}).mkdir(parents=True, exist_ok=True)\n",
                timeout=90,
            )
            self._run(["upload", "-s", session, str(input_zip), f"{remote_root}/input.zip"], timeout=180)
            if remote_az:
                self._upload_secret(session, effective_azure, remote_az)

            code = f"""
import hashlib, os, runpy, subprocess, sys, urllib.request, zipfile
from pathlib import Path

root = Path({remote_root!r})
raw = (root / "input.zip").read_bytes()
assert hashlib.sha256(raw).hexdigest() == {zip_sha!r}, "input.zip SHA-256 mismatch"
project, scripts, out = root / "project", root / "scripts", root / "out"
scripts.mkdir(exist_ok=True)
out.mkdir(exist_ok=True)

with zipfile.ZipFile(root / "input.zip") as z:
    for info in z.infolist():
        parts = Path(info.filename).parts
        if info.is_dir() or not parts or parts[0] != "project" or ".." in parts or info.filename.startswith("/"):
            continue
        target = root.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(z.read(info))

for name, digest in {explainer_scripts!r}.items():
    url = f"https://raw.githubusercontent.com/forsakesoul/awesome-skills/{explainer_ref}/colab-h3/scripts/{{name}}"
    data = urllib.request.urlopen(url, timeout=45).read()
    assert hashlib.sha256(data).hexdigest() == digest, "runner SHA-256 mismatch: " + name
    (scripts / name).write_bytes(data)

az_file = {remote_az!r}
az_key = None
if az_file and Path(az_file).is_file():
    az_key = Path(az_file).read_text(encoding="utf-8").strip()
    Path(az_file).unlink(missing_ok=True)

_orig_ud_get = None
if az_key:
    try:
        import google.colab.userdata as _ud
        _orig_ud_get = _ud.get
        _ud.get = lambda k, _k=az_key, _o=_orig_ud_get: _k if k == "AZURE_SPEECH_KEY" else _o(k)
    except Exception:
        import types
        fake_ud = types.SimpleNamespace(get=lambda k, _k=az_key: _k if k == "AZURE_SPEECH_KEY" else None)
        sys.modules.setdefault("google", types.ModuleType("google"))
        gc = sys.modules.setdefault("google.colab", types.ModuleType("google.colab"))
        gc.userdata = fake_ud

argv = sys.argv
sys.argv = [
    str(scripts / "render_explainer.py"),
    str(project),
    str(out),
    "--target-mb", {str(target_mb)!r},
    "--region", {region!r},
    "--tts", {tts!r},
    "--tts-voice", {tts_voice!r},
]
try:
    runpy.run_path(str(scripts / "render_explainer.py"), run_name="__main__")
finally:
    sys.argv = argv
    if _orig_ud_get is not None:
        import google.colab.userdata as _ud
        _ud.get = _orig_ud_get

video = out / "01-shot.mp4"
poster = out / "01-shot.png"
(out / "project.mp4").rename(video)
duration = float(subprocess.check_output(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
    text=True,
))
subprocess.run(
    ["ffmpeg", "-v", "error", "-y", "-ss", f"{{duration * 0.75:.2f}}", "-i", str(video), "-frames:v", "1", str(poster)],
    check=True,
)
"""
            cmd = self._base_cmd() + ["exec", "-s", session, "--timeout", "0"]
            proc = subprocess.run(cmd, input=code, text=True)
            if proc.returncode != 0:
                raise RuntimeError(f"Colab 讲解片渲染失败（exit {proc.returncode}）")

            for fname in ("01-shot.mp4", "01-shot.png", "project-分镜.jpg", "project-验收记录.json", "project-film.json"):
                self._run(["download", "-s", session, f"{remote_root}/out/{fname}", str(dest_folder / fname)], timeout=180)
        finally:
            if remote_az:
                try:
                    self._run(["rm", "-s", session, remote_az], check=False, timeout=20)
                except Exception:
                    pass
            if not keep:
                self._run(["stop", "-s", session], check=False, timeout=60)


runner = ColabRunner()
