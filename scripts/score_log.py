#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Local score ledger for the logic-thinking-training skill.

Commands:
  add    Append one scored round
  stats  Show aggregate statistics and next-level suggestion
  recent Show the most recent N rounds
  reset  Clear the ledger (requires --yes)
"""
import argparse
import json
import os
import sys
import tempfile
from collections import defaultdict
from datetime import datetime
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")


def default_path():
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "logic-training" / "scores.json"
    return Path.home() / ".logic-training" / "scores.json"


def load(path):
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        os.replace(tmp, str(path))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def suggest_level(records):
    recent = records[-3:]
    if not recent:
        return 2
    avg = sum(r.get("score", 0) for r in recent) / len(recent)
    last_level = recent[-1].get("level", 2)
    if avg >= 85:
        return min(5, last_level + 1)
    if avg <= 60:
        return max(1, last_level - 1)
    return last_level


def grade(score):
    if score >= 90:
        return "优秀"
    if score >= 75:
        return "良好"
    if score >= 60:
        return "及格"
    return "需复盘"


def cmd_add(args, path):
    records = load(path)
    rec = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "category": args.category,
        "level": args.level,
        "score": args.score,
        "seconds": args.seconds,
        "answer": args.answer or "",
        "note": args.note or "",
        "source": args.source or "",
    }
    records.append(rec)
    save(path, records)
    print(f"已记录：{rec['category']} L{rec['level']} {rec['score']}/100（{grade(rec['score'])}）"
          + (f"｜来源 {rec['source']}" if rec["source"] else ""))
    print(f"累计 {len(records)} 题｜均分 {sum(r['score'] for r in records) / len(records):.1f}"
          f"｜下一题建议难度 L{suggest_level(records)}")


def cmd_stats(args, path):
    records = load(path)
    if not records:
        print("暂无记录。完成第一题后运行 add 记录成绩。")
        return
    scores = [r.get("score", 0) for r in records]
    avg = sum(scores) / len(scores)
    by_cat = defaultdict(list)
    for r in records:
        by_cat[r.get("category", "未分类")].append(r.get("score", 0))
    print(f"已练 {len(records)} 题｜均分 {avg:.1f}｜最高 {max(scores)}｜最低 {min(scores)}")
    print("各类别均分：" + "，".join(
        f"{k} {sum(v) / len(v):.1f}（{len(v)}题）" for k, v in by_cat.items()))
    weakest = min(by_cat.items(), key=lambda kv: sum(kv[1]) / len(kv[1]))
    print(f"最弱类别：{weakest[0]}（{sum(weakest[1]) / len(weakest[1]):.1f}）")
    by_src = defaultdict(list)
    for r in records:
        if r.get("source"):
            by_src[r["source"]].append(r.get("score", 0))
    if by_src:
        mat_n = sum(len(v) for v in by_src.values())
        print(f"材料题 {mat_n}/{len(records)} 题｜按来源均分：" + "，".join(
            f"{k} {sum(v) / len(v):.1f}（{len(v)}题）" for k, v in by_src.items()))
    recent3 = scores[-3:]
    print(f"最近 {len(recent3)} 题：{', '.join(str(s) for s in recent3)}"
          f"（均分 {sum(recent3) / len(recent3):.1f}）")
    streak = 0
    for s in reversed(scores):
        if s >= 75:
            streak += 1
        else:
            break
    print(f"连续良好（≥75）：{streak} 题｜下一题建议难度 L{suggest_level(records)}")


def cmd_recent(args, path):
    records = load(path)
    if not records:
        print("暂无记录。")
        return
    for i, r in enumerate(records[-args.n:], start=max(1, len(records) - args.n + 1)):
        secs = f"{r['seconds']}s" if r.get("seconds") is not None else "未计时"
        print(f"#{i} {r.get('ts', '')}｜{r.get('category', '')} L{r.get('level', '?')}"
              f"｜{r.get('score', 0)}/100｜{secs}"
              + (f"｜来源 {r.get('source')}" if r.get("source") else "")
              + (f"｜{r.get('note')}" if r.get("note") else ""))


def cmd_reset(args, path):
    if not args.yes:
        print("需加 --yes 确认清空战绩。")
        return
    save(path, [])
    print("战绩已清空。")


def main():
    p = argparse.ArgumentParser(description="逻辑思维训练战绩台账")
    p.add_argument("--file", type=Path, default=default_path(), help="JSON 台账路径")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="追加一题成绩")
    a.add_argument("--category", required=True)
    a.add_argument("--level", type=int, default=2, choices=range(1, 6))
    a.add_argument("--score", type=int, required=True)
    a.add_argument("--seconds", type=float, default=None)
    a.add_argument("--answer", default="")
    a.add_argument("--note", default="")
    a.add_argument("--source", default="", help="材料来源名（如 报告.pdf），通用题留空")

    s = sub.add_parser("stats", help="统计战绩与难度建议")
    r = sub.add_parser("recent", help="查看最近记录")
    r.add_argument("--n", type=int, default=20)
    c = sub.add_parser("reset", help="清空战绩")
    c.add_argument("--yes", action="store_true")

    args = p.parse_args()
    {"add": cmd_add, "stats": cmd_stats, "recent": cmd_recent, "reset": cmd_reset}[args.cmd](args, args.file)


if __name__ == "__main__":
    main()
