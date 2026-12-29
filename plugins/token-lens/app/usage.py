"""Read-only Codex usage accounting. No prompts or file paths leave this module."""
import datetime as dt
import io
import json
import os
import re
import statistics
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path

try:
    import zstandard
except ImportError:
    zstandard = None

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
MODEL = re.compile(r"^[\w.-]{1,80}$", re.ASCII)
EVENT = re.compile(rb'"type"\s*:\s*"(token_count|task_started|task_complete|turn_context|turn_aborted)"')
KEYS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")


def row():
    return [0, 0, 0, 0, 0]


def plus(target, values):
    for i, value in enumerate(values):
        target[i] += value


def metrics(v):
    i, c, o, r, count = v
    return dict(total=i + o, input=i, cached=c, uncached=i-c, output=o, reasoning=r,
                cache_pct=round(100*c/i, 2) if i else None, records=count)


class Log:
    def __init__(self):
        self.pos = self.size = self.mtime = self.prev = 0
        self.bad = self.duplicates = self.inherited = self.latest = 0
        self.daily = defaultdict(row)
        self.recent = Counter()
        self.singles = []
        self.model = "unknown"
        self.effort = ""
        self.started = False
        self.n = self.output = 0

    def add(self, line, now):
        if not EVENT.search(line[:240]):
            return
        try:
            obj = json.loads(line)
            v = obj["payload"]
            if obj["type"] == "turn_context":
                name = v.get("model") or "unknown"
                self.model = name if MODEL.fullmatch(name) else "unknown"
                self.effort = v.get("effort") or v.get("reasoning_effort") or ""
                if not isinstance(self.effort, str) or not MODEL.fullmatch(self.effort):
                    self.effort = ""
                return
            if obj["type"] != "event_msg":
                return
            kind = v["type"]
            if kind == "task_started":
                self.started = True
                self.n = self.output = 0
                return
            if kind in ("task_complete", "turn_aborted"):
                good = self.started and self.n == 1 and self.output >= 100
                self.started = False
                if good and kind == "task_complete" and not v.get("error"):
                    ms, tt = v.get("duration_ms"), v.get("time_to_first_token_ms")
                    if isinstance(ms, int) and isinstance(tt, int) and 0 <= tt < ms:
                        stamp = int(dt.datetime.fromisoformat(obj["timestamp"]).timestamp())
                        if stamp >= now - 7*86400:
                            self.singles.append((stamp, self.model, self.output*1000/(ms-tt), tt/1000))
                return
            if kind != "token_count" or not v.get("info"):
                return
            info = v["info"]
            total = info["total_token_usage"]["total_tokens"]
            if total == self.prev:
                self.duplicates += 1
                return
            u = info["last_token_usage"]
            t = dt.datetime.fromisoformat(obj["timestamp"]).astimezone()
            vals = [u["input_tokens"], u["cached_input_tokens"], u["output_tokens"],
                    u.get("reasoning_output_tokens", 0), 1]
            if not all(isinstance(x, int) and x >= 0 for x in vals + [total]):
                raise ValueError()
            if vals[1] > vals[0]:
                raise ValueError()
            if self.prev == 0 and total > vals[0]+vals[2]:
                self.inherited += 1
            self.prev = total
            plus(self.daily[t.date().isoformat()], vals)
            if self.started:
                self.n += 1
                self.output += vals[2]
            sec = int(t.timestamp())
            self.latest = max(sec, self.latest)
            if sec >= now-1000:
                self.recent[sec] += vals[2]
        except (ValueError, TypeError, KeyError, OverflowError, AttributeError, OSError):
            self.bad += 1
            self.started = False

    def read(self, path, stat, now):
        with path.open("rb") as f:
            if path.suffix == ".zst":
                with io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(f)) as stream:
                    for line in stream:
                        self.add(line, now)
            else:
                f.seek(self.pos)
                for line in f:
                    if not line.endswith(b"\n"):
                        break
                    self.add(line, now)
                    self.pos += len(line)
        self.size, self.mtime = stat.st_size, stat.st_mtime_ns


class Usage:
    def __init__(self, home=HOME):
        self.home = home
        self.logs = {}
        self.lock = threading.Lock()

    def snapshot(self):
        with self.lock:
            return self._read()

    def _read(self):
        skipped = 0
        active = {}
        now = int(time.time())
        for folder in ("sessions", "archived_sessions"):
            for p in (self.home / folder).rglob("*.jsonl*"):
                if not p.name.endswith((".jsonl", ".jsonl.zst")):
                    continue
                key = p.name.removesuffix(".zst")
                if key not in active or p.suffix == ".jsonl":
                    active[key] = p
        for p in active.values():
            try:
                st = p.stat()
                a = self.logs.get(p)
                if a and (a.size, a.mtime) == (st.st_size, st.st_mtime_ns):
                    continue
                if p.suffix == ".zst" and not zstandard:
                    skipped += 1
                    continue
                if not a or st.st_size <= a.size or p.suffix == ".zst":
                    a = Log()
                a.read(p, st, now)
                self.logs[p] = a
            except Exception:
                self.logs.pop(p, None)
                skipped += 1
        for p in self.logs.keys() - set(active.values()):
            del self.logs[p]
        now = int(time.time())
        days = defaultdict(row)
        seconds = [0]*960
        singles = defaultdict(list)
        recent = []
        for a in self.logs.values():
            for date, vals in a.daily.items():
                plus(days[date], vals)
            for sec in list(a.recent):
                if sec <= now-960:
                    del a.recent[sec]
                elif sec <= now:
                    seconds[959+sec-now] += a.recent[sec]
            for stamp, model, tps, tt in a.singles:
                if now-7*86400 <= stamp <= now:
                    singles[model].append((tps, tt))
            if a.latest:
                recent.append(dict(at=a.latest, model=a.model, effort=a.effort,
                                   output=sum(n for s, n in a.recent.items() if now-60 < s <= now)))
        recent.sort(key=lambda r: r["at"], reverse=True)
        estimates = {m: dict(n=len(v), speed=round(statistics.median(x[0] for x in v), 2),
                             ttft=round(statistics.median(x[1] for x in v), 3))
                     for m, v in singles.items()}
        rates = [round(sum(seconds[i-60:i])/60, 2) for i in range(60, 961, 5)]
        return dict(days=dict(days), rates=rates, now=now, today=dt.date.today().isoformat(),
                    latest=recent[0]["at"] if recent else 0, files=len(self.logs), skipped=skipped,
                    bad=sum(a.bad for a in self.logs.values()), estimates=estimates,
                    latest_model=recent[0]["model"] if recent else None,
                    latest_effort=recent[0]["effort"] if recent else None,
                    active=sum(1 for r in recent if r["at"] > now-60),
                    duplicates=sum(a.duplicates for a in self.logs.values()),
                    inherited=sum(a.inherited for a in self.logs.values()))

    def summary(self, count=1):
        d = self.snapshot()
        first = dt.date.fromisoformat(d["today"])
        days = {}
        for n in range(count):
            date = (first-dt.timedelta(days=n)).isoformat()
            days[date] = metrics(d["days"].get(date, row()))
        return {k:v for k,v in d.items() if k not in ("days", "rates")} | {
            "days":days, "output_per_second_60s":d["rates"][-1]}
