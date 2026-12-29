"""Install or remove this exact local marketplace with the official Codex CLI."""
import argparse
import datetime
import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugins/token-lens"
sys.path.insert(0, str(PLUGIN / "app"))
from fingerprint import find_cli, engine
from usage import HOME, zstandard

NAME = "token-lens-local"
SELECTOR = "token-lens@" + NAME
CONFIG = HOME / "config.toml"


def run(*args):
    cmd = [find_cli(), "plugin", *args, "--json"]
    data = subprocess.run(cmd, capture_output=True, cwd=ROOT, timeout=75)
    if data.returncode:
        raise SystemExit("Codex 操作失败。请在终端检查 codex plugin " + " ".join(args[:2]) + " 的提示。")
    return json.loads(data.stdout)


def config():
    return tomllib.loads(CONFIG.read_text(encoding="utf-8-sig")) if CONFIG.is_file() else {}


def unrelated(cfg):
    for section,k in (("marketplaces",NAME),("plugins",SELECTOR)):
        if section in cfg:
            cfg[section].pop(k,None)
            if not cfg[section]:
                del cfg[section]
    return cfg


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action",choices=["install","remove","check"])
    action=parser.parse_args().action
    if not find_cli():
        raise SystemExit("未找到 Codex 可执行文件。请确认已安装 Codex 桌面版或原生 CLI。")
    before=config()
    source=before.get("marketplaces",{}).get(NAME)
    if action=="check":
        print(json.dumps(run("list","--marketplace",NAME), ensure_ascii=False))
        return
    if source:
        path = source.get("source","")
        if source.get("source_type")!="local" or not path or not os.path.samefile(path, ROOT):
            raise SystemExit("已注册的同名市场指向其他目录。请先使用原目录的卸载入口。")
    elif action=="remove":
        raise SystemExit("当前未注册这个本地市场。")
    if action=="install":
        print("Dubias reference:", engine()[1].built_at)
        if zstandard is None:
            raise SystemExit("请先安装 zstandard 以支持压缩的本机日志。")
    if CONFIG.is_file():
        # Keep the private configuration backup outside the redistributable package.
        directory = HOME / "backups" / "token-lens"
        directory.mkdir(parents=True, exist_ok=True)
        backup = directory / ("config-"+datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")+".toml")
        with backup.open("xb") as f:
            f.write(CONFIG.read_bytes())
        print("配置备份",backup)
    if action=="install":
        if not source:
            run("marketplace","add",str(ROOT))
        info = run("add", SELECTOR)
        status = run("list","--marketplace", NAME)
        if not any(x["pluginId"]==SELECTOR and x["enabled"] and x["installed"] for x in status["installed"]):
            raise SystemExit("未能确认插件启用，请检查插件目录。")
        print("插件已启用",info.get("installedPath",SELECTOR))
    else:
        if any(x["pluginId"]==SELECTOR for x in run("list","--marketplace",NAME)["installed"]):
            run("remove",SELECTOR)
        run("marketplace","remove",NAME)
        print("插件及其本地市场已卸载。指纹摘要仍保留在本机。")
    if unrelated(before)!=unrelated(config()):
        raise SystemExit("检测到其他配置项也发生了变化。请对照上方备份核查。")
    print("其他配置项保持不变。")


if __name__=="__main__":
    main()
