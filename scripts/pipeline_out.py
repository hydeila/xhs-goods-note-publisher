#!/usr/bin/env python3
"""Create the output directory and write files by naming rules (D2 / AC1).

Directory layout: xhs-notes/<YYYYMMDD>-<product-short>-<angle-short>/
Filenames: note-NN-<angle-short>.md, audit-NN-<angle-short>.md, or fixed
names selling-points.md / style-card.md / dedupe-report.md.

Short names are validated FIRST and rejected with an explicit error when
illegal (no silent rewriting). Content comes from --input FILE or stdin.
Existing files are overwritten, so repeated runs with the same arguments are
idempotent (no duplicate copies).

Exit codes: 0 = written, 2 = usage or IO error (bad short name, bad date,
bad filename, missing input, empty content, disk error).
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

_EXIT_USAGE = 2

FIXED_FILENAMES = {"selling-points.md", "style-card.md", "dedupe-report.md"}
NOTE_FILE_RE = re.compile(r"^(note|audit)-(\d{2})-(.+)\.md$")
SHORTNAME_MAX_CHARS = 12


def fail(message):
    sys.stderr.write("error: " + message + "\n")
    raise SystemExit(_EXIT_USAGE)


def validate_short(name, label):
    violations = []
    if not name:
        violations.append(label + "为空")
        return violations
    if len(name) > SHORTNAME_MAX_CHARS:
        violations.append(
            label + "超 %d 字符（当前 %d 字符）" % (SHORTNAME_MAX_CHARS, len(name))
        )
    if re.search(r"\s", name):
        violations.append(label + "含空白字符")
    if "/" in name or "\\" in name:
        violations.append(label + "含路径分隔符")
    if ".." in name:
        violations.append(label + "含相对路径片段")
    return violations


def resolve_filename(args):
    if args.filename and args.kind:
        fail("--filename 与 --kind/--seq 只能用一种方式指定输出文件")
    if args.kind:
        if args.kind not in ("note", "audit"):
            fail("--kind 只能是 note 或 audit")
        if args.seq is None:
            fail("使用 --kind 时必须提供 --seq")
        if not (0 <= args.seq <= 99):
            fail("--seq 必须在 0-99 之间")
        if not args.angle:
            fail("使用 --kind 时必须提供 --angle（用于目录与文件命名）")
        return "%s-%02d-%s.md" % (args.kind, args.seq, args.angle), args.angle
    if args.filename:
        match = NOTE_FILE_RE.match(args.filename)
        if match:
            angle = match.group(3)
            violations = validate_short(angle, "文件名内角度短名")
            if violations:
                fail("非法文件名：%s（%s）" % (args.filename, "；".join(violations)))
            return args.filename, angle
        if args.filename in FIXED_FILENAMES:
            return args.filename, None
        fail("非法文件名：%s（须为 note-NN-短名.md / audit-NN-短名.md，或固定名之一）"
             % args.filename)
    fail("未指定输出文件：用 --kind + --seq + --angle 或 --filename")
    return None, None


def read_content(path_arg):
    if path_arg:
        path = Path(path_arg)
        if not path.is_file():
            fail("input file not found: " + path_arg)
        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            fail("input file is not valid UTF-8: " + path_arg)
    else:
        if sys.stdin.isatty():
            fail("no content: use --input FILE or pipe content via stdin")
        content = sys.stdin.read()
    if not content.strip():
        fail("content is empty; refusing to write an empty file")
    return content


def main():
    parser = argparse.ArgumentParser(
        description="Create xhs-notes output directory and write a file by naming rules."
    )
    parser.add_argument("--dir", default=None,
                        help="base directory (default: xhs-notes/ under the current working directory)")
    parser.add_argument("--date", default=None, help="YYYYMMDD (default: today)")
    parser.add_argument("--product", required=True, help="product short name")
    parser.add_argument("--angle", default=None, help="angle short name (optional for fixed-name files)")
    parser.add_argument("--kind", choices=["note", "audit"], default=None)
    parser.add_argument("--seq", type=int, default=None)
    parser.add_argument("--filename", default=None,
                        help="explicit output filename (note-NN-短名.md, audit-NN-短名.md, or a fixed name)")
    parser.add_argument("--input", default=None, help="content source file (default: stdin)")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    date = args.date or time.strftime("%Y%m%d")
    if not re.match(r"^\d{8}$", date):
        fail("--date must be YYYYMMDD, got: " + date)

    problems = validate_short(args.product, "产品短名")
    if problems:
        fail("非法产品短名：%s（%s）" % (args.product, "；".join(problems)))

    filename, angle_from_name = resolve_filename(args)
    angle = args.angle if args.angle is not None else angle_from_name
    if angle is not None:
        problems = validate_short(angle, "角度短名")
        if problems:
            fail("非法角度短名：%s（%s）" % (angle, "；".join(problems)))

    parts = [date, args.product] + ([angle] if angle else [])
    base = Path(args.dir) if args.dir else Path.cwd() / "xhs-notes"
    target_dir = base / "-".join(parts)
    target_file = target_dir / filename

    content = read_content(args.input)
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        target_file.write_text(content, encoding="utf-8")
    except OSError as exc:
        fail("disk error while writing " + str(target_file) + " (" + str(exc) + ")")

    try:
        listing = sorted(p.name for p in target_dir.iterdir() if p.is_file())
    except OSError as exc:
        fail("disk error while listing " + str(target_dir) + " (" + str(exc) + ")")

    if args.json:
        print(json.dumps({
            "directory": str(target_dir),
            "written": str(target_file),
            "files": listing,
        }, ensure_ascii=False, indent=2))
    else:
        print("已写入：" + str(target_file))
        print("目录清单：" + ", ".join(listing))
    raise SystemExit(0)


if __name__ == "__main__":
    main()
