#!/usr/bin/env python3
"""Probe availability of the optional external data source (D3 / AC6).

Checks whether the REDFOX_API_KEY environment variable is set (used by the
optional xiaohongshu-write integration) and whether xiaohongshu-write exists
in common install locations. Prints a boolean availability signal plus a
reason; NEVER prints the credential value itself.

An "unavailable" probe result is a normal, non-blocking outcome: the
pipeline degrades to experience-based angles and never exits non-zero here.

Exit codes: 0 always (probe result is a signal, not a failure).
"""

import argparse
import json
import os
import sys
from pathlib import Path

ENV_VAR = "REDFOX_API_KEY"
TARGET_NAME = "xiaohongshu-write"
INSTALL_BASES = [
    Path.home() / ".workbuddy" / "plugins",
    Path.home() / ".workbuddy" / "skills",
    Path.home() / ".claude" / "skills",
    Path.home() / ".codebuddy" / "plugins",
]


def probe():
    value = os.environ.get(ENV_VAR)
    has_key = bool(value and value.strip())
    installed = []
    for base in INSTALL_BASES:
        candidate = base / TARGET_NAME
        try:
            if candidate.exists():
                installed.append(str(candidate))
        except OSError:
            continue
    return has_key, installed


def main():
    parser = argparse.ArgumentParser(
        description="Probe optional external data source availability (never prints credential values)."
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    has_key, installed = probe()
    if has_key:
        external = "available"
        reason = ("环境变量 " + ENV_VAR + " 已设置（值不输出）"
                  + ("；已在常见安装位置发现 " + TARGET_NAME if installed else ""))
    else:
        external = "unavailable"
        reason = ("未检测到环境变量 " + ENV_VAR
                  + ("；已在常见安装位置发现 " + TARGET_NAME + "，但缺少可用凭据" if installed
                     else "；常见安装位置未发现 " + TARGET_NAME)
                  + "。降级为经验推断，无数据支撑，流程继续")

    if args.json:
        print(json.dumps({
            "external_data": external,
            "reason": reason,
            "target": TARGET_NAME,
            "install_hits": installed,
        }, ensure_ascii=False, indent=2))
    else:
        print("external_data: " + external)
        print("reason: " + reason)
    raise SystemExit(0)


if __name__ == "__main__":
    main()
