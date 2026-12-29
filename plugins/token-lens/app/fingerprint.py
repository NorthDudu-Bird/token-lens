"""Offline Dubias matching and an explicit, bounded local Codex sampler."""
import datetime as dt
import hashlib
import json
import math
import os
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from contextlib import closing
from pathlib import Path
from functools import lru_cache

from usage import HOME

BASE = Path(__file__).resolve().parent
BANK = BASE / "bank"
LEDGER = Path(os.environ.get("LOCALAPPDATA") or Path.home()/".local/share")/"TokenLens"/"history.sqlite3"
BANK_SHA = "687a5804fc184ea7f714825363e85f2e4a94cd57f0d0d59c41dcc11ecf275512"
META = json.loads((BANK/"unified_bank.json").read_bytes())
KNOWN = {r["id"] for r in META["models"]}
NATIVE_FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)
EFFORTS = ("low", "medium", "high", "xhigh")
# Keep linear algebra local to a single CPU thread alongside long-running jobs.
for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[key] = "1"
sys.path.insert(0, str(BASE/"vendor"))


class FriendlyError(Exception):
    pass


@lru_cache(maxsize=1)
def engine():
    try:
        import lmfpd
        digest = hashlib.sha256((BANK/"shared_detector.bin").read_bytes()).hexdigest()
        if digest != BANK_SHA:
            raise FriendlyError("指纹库校验失败，请从原始插件包重新安装。")
        return lmfpd, lmfpd.load(str(BANK))
    except (ImportError, OSError, ValueError) as exc:
        raise FriendlyError("无法加载指纹库，请检查插件文件及 Python 的 numpy、httpx 依赖。") from exc


def challenges():
    return engine()[0].generate_challenges()


def store_result(item):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(LEDGER)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY, report TEXT NOT NULL)")
        db.execute("INSERT INTO history(report) VALUES(?)", (json.dumps(item, ensure_ascii=False),))
        db.execute("DELETE FROM history WHERE id NOT IN (SELECT id FROM history ORDER BY id DESC LIMIT 100)")


def history(limit=100):
    if not LEDGER.exists():
        return []
    try:
        with closing(sqlite3.connect(LEDGER.as_uri()+"?mode=ro", uri=True)) as db:
            return [json.loads(x[0]) for x in db.execute(
                "SELECT report FROM history ORDER BY id DESC LIMIT ?", (limit,))]
    except (sqlite3.Error, ValueError, OSError) as exc:
        raise FriendlyError("检测历史暂时不可读。请检查本地历史数据库。") from exc


def clear_history():
    if LEDGER.exists():
        with closing(sqlite3.connect(LEDGER)) as db, db:
            db.execute("DELETE FROM history")


def score(outputs, expected="", mode="manual", effort=""):
    if not isinstance(outputs, list) or len(outputs) != 3:
        raise FriendlyError("请提供 3 个样本槽位，未填写的回复可留空。")
    if not isinstance(expected, str) or (expected and expected not in KNOWN and expected not in models()):
        raise FriendlyError("请选择列表内的模型，或选择不指定。")
    sdk, detector = engine()
    seen = set()
    counts = []
    cleaned = []
    for n, entry in enumerate(outputs, 1):
        if not isinstance(entry, dict):
            raise FriendlyError("样本格式不正确。")
        text, target = entry.get("text"), entry.get("expected_count")
        if type(target) is not int or not 292 <= target <= 332:
            raise FriendlyError(f"第 {n} 题的目标个数应在 292 到 332 之间。")
        if not isinstance(text, str) or len(text)>20000:
            raise FriendlyError(f"请检查第 {n} 条回复，最多可粘贴 2 万个字符。")
        nums = tuple(sdk.parse_numbers(text))
        minimum = max(80, math.ceil(0.55*target))
        if len(nums) >= minimum:
            if nums in seen:
                raise FriendlyError("有两份数字序列相同。请用独立的新对话获取样本，避免重复计分。")
            seen.add(nums)
        counts.append(dict(found=len(nums), min=minimum, target=target, valid=len(nums)>=minimum))
        cleaned.append(dict(text=text, expected_count=target))
    try:
        result = detector.analyze(cleaned)
    except sdk.LmfpdError as exc:
        raise FriendlyError("指纹计算失败，请检查输入和指纹库。") from exc
    ranking = result["results"]
    top = [dict(model=x["model"], probability=x["probability"], score=round(x["score"], 5))
           for x in ranking[:4]]
    rank = next((i for i,r in enumerate(ranking,1) if r["model"]==expected), None)
    report = dict(when=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                  mode=mode, effort=effort, expected=expected, rank=rank, counts=counts,
                  used=result["used_outputs"], decision=result["decision"], top=top,
                  bank=detector.built_at, bank_size=len(KNOWN), sdk="0.4.0",
                  in_bank=expected in KNOWN if expected else None, saved=False)
    if result["decision"]=="scored":
        report["saved"] = True
        try:
            store_result(report)
        except (sqlite3.Error, OSError):
            report["saved"] = False
    return report


@lru_cache(maxsize=1)
def models():
    choices = {}
    for file in ("models_cache.json", "models_cache.codex_work_desktop.json"):
        try:
            entries = json.loads((HOME/file).read_bytes())["models"]
            for m in entries:
                name = m.get("slug", "")
                if re.fullmatch(r"gpt-\d[\w.-]{0,50}", name, re.ASCII):
                    levels = [r["effort"] for r in m.get("supported_reasoning_levels",[])]
                    valid = [v for v in EFFORTS if v in levels]
                    if valid:
                        choices[name] = valid
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            pass
    if not choices:
        choices["gpt-6.3-astra"] = list(EFFORTS)
    return choices


@lru_cache(maxsize=1)
def find_cli():
    # Resolve only the native CLI, never a .cmd wrapper or a command from the page.
    if os.name == "nt":
        ps = Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/WindowsPowerShell/v1.0/powershell.exe"
        try:
            result = subprocess.run([str(ps),"-NoProfile","-NonInteractive","-Command",
                "(Get-AppxPackage -Name OpenAI.Codex | Select-Object -First 1).InstallLocation"],
                capture_output=True, timeout=7, creationflags=NATIVE_FLAGS)
            root = result.stdout.decode(errors="replace").strip()
            app = Path(root)/"app/resources/codex.exe"
            if root and app.is_absolute() and app.is_file():
                return str(app)
        except (OSError, subprocess.TimeoutExpired):
            pass
    name = "codex.exe" if os.name=="nt" else "codex"
    for folder in os.get_exec_path():
        if folder and Path(folder).is_absolute():
            candidate = Path(folder)/name
            if candidate.is_file() and candidate.parent.resolve() != Path.cwd().resolve():
                return str(candidate)
    return None


def cli_env():
    # Don't inherit API credentials or an alternate API base into a subscription test.
    env = os.environ.copy()
    for k in list(env):
        if k.upper().startswith(("OPENAI_", "AZURE_OPENAI_", "CODEX_")) and k.upper()!="CODEX_HOME":
            env.pop(k, None)
    return env


def command(exe, model, effort):
    return [exe,"exec","--ephemeral","--skip-git-repo-check","--sandbox","read-only",
            "--ignore-user-config","--no-read-memories","--no-subagents","--web-search","disabled",
            "--disable","shell_tool","--disable","unified_exec","--disable","hooks",
            "--disable","plugins","--disable","apps","--disable","multi_agent_v2",
            "--model",model,"--effort",effort,"--json","--color","never","-"]


def decode_reply(raw):
    answer = ""
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event,dict):
            continue
        if event.get("type")=="turn.failed":
            raise FriendlyError("Codex 未能完成取样。请检查网络、模型的使用权限和剩余额度。")
        item = event.get("item") or {}
        if event.get("type") not in {"item.started", "item.completed"}:
            continue
        kind = item.get("type","")
        if kind in {"command_execution","file_change","mcp_tool_call","web_search","collab_tool_call",
                    "tool_call","dynamic_tool_call","image_generation"}:
            raise FriendlyError("取样过程中出现了工具调用，已停止本轮以避免污染结果。")
        if kind=="agent_message" and event["type"]=="item.completed":
            answer = item.get("text","")
    if not isinstance(answer,str) or not answer.strip():
        raise FriendlyError("没有收到数字回复，请检查 Codex CLI 版本或改用手动粘贴。")
    return answer


def sample(exe, model, effort, prompt, stop):
    with tempfile.TemporaryDirectory(prefix="TokenLens-") as cwd:
        process = subprocess.Popen(command(exe, model, effort), cwd=cwd, env=cli_env(),
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=NATIVE_FLAGS)
        try:
            deadline = time.monotonic()+300
            payload = prompt.encode("utf-8")
            while True:
                if stop.is_set():
                    raise FriendlyError("取样已取消。已发出的请求仍可能计入额度。")
                if time.monotonic()>deadline:
                    raise FriendlyError("单题超过 5 分钟，本轮已停止。")
                try:
                    out, err = process.communicate(payload, timeout=0.5)
                    break
                except subprocess.TimeoutExpired:
                    payload = None
            if process.returncode:
                if b"unexpected argument" in err or b"unknown feature" in err.lower():
                    raise FriendlyError("本机 Codex CLI 不支持取样参数，请更新它或使用手动粘贴。")
                raise FriendlyError("Codex 取样失败。请检查 ChatGPT 登录、模型权限、网络和剩余额度。")
            return decode_reply(out)
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def verify_login(exe):
    result = subprocess.run([exe,"login","status"], capture_output=True, env=cli_env(),
                            timeout=12, creationflags=NATIVE_FLAGS)
    if result.returncode or b"chatgpt" not in (result.stdout+result.stderr).lower():
        raise FriendlyError("未检测到 ChatGPT 登录。请先用 Codex 登录，或手动粘贴三条回复。")


class Sampler:
    """One explicitly initiated round, three independent calls, never auto-retry."""
    def __init__(self, score_lock):
        self.mutex = threading.Lock()
        self.score_lock = score_lock
        self.state = {"phase":"idle", "completed":0}
        self.stop = threading.Event()
        self.token = secrets.token_hex(16)

    def status(self):
        with self.mutex:
            return dict(self.state, ticket=self.token)

    def cancel(self):
        with self.mutex:
            if self.state["phase"]=="running":
                self.stop.set()

    def discard_completed(self):
        with self.mutex:
            if self.state["phase"]!="running":
                self.state = {"phase":"idle", "completed":0}

    def start(self, body):
        model, effort = body.get("model"), body.get("effort")
        if not isinstance(model, str) or model not in models() or effort not in models()[model]:
            raise FriendlyError("模型或推理强度不可用。")
        exe = find_cli()
        if not exe:
            raise FriendlyError("未找到原生 Codex CLI。可使用手动取样。")
        with self.mutex:
            if self.state["phase"]=="running":
                raise FriendlyError("已有一轮取样在运行。")
            if body.get("ticket")!=self.token or body.get("confirm") is not True:
                raise FriendlyError("请重新确认本轮取样。")
            self.token = secrets.token_hex(16)
            self.stop.clear()
            self.state = dict(phase="running", model=model, effort=effort, completed=0,
                              start=int(time.time()), job=secrets.token_hex(10))
        threading.Thread(target=self._run,args=(exe,model,effort),daemon=True).start()
        return self.status()

    def _run(self, exe, model, effort):
        try:
            verify_login(exe)
            outputs = []
            for c in challenges():
                if self.stop.is_set():
                    raise FriendlyError("取样已取消，已发出的请求仍可能计入额度。")
                text = sample(exe, model, effort, c["prompt"], self.stop)
                outputs.append(dict(text=text, expected_count=c["expected_count"]))
                with self.mutex:
                    self.state["completed"] = len(outputs)
            with self.score_lock:
                if self.stop.is_set():
                    raise FriendlyError("取样已取消，已发出的请求仍可能计入额度。")
                result = score(outputs, model, "codex", effort)
            with self.mutex:
                self.state.update(phase="done", result=result)
        except Exception as exc:
            note = str(exc) if isinstance(exc, FriendlyError) else "本机取样未能完成。请检查 CLI 和插件依赖，或改用手动模式。"
            with self.mutex:
                self.state.update(phase="cancelled" if self.stop.is_set() else "error", error=note)
