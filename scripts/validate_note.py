#!/usr/bin/env python3
"""Hard structural validation for finished notes (C3 / AC4).

Checks: fixed six-section presence and order, title candidates (count,
distinctness, length), body length and ending interaction signal, tag count,
cover copy count and length, shot-list count and required field, metadata
fields, and counts input placeholders (reported, not a violation).

Exit codes: 0 = pass, 1 = violations found, 2 = usage or IO error.
"""

import argparse
import json
import re
import sys
from pathlib import Path

_EXIT_USAGE = 2

try:
    import constants as C
except ImportError:
    sys.stderr.write("error: constants.py must sit next to this script\n")
    raise SystemExit(_EXIT_USAGE)

BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d{1,2}[.、)）])\s*")
TITLE_LABEL_RE = re.compile(r"^标题\d*\s*[:：]\s*")
TAIL_WINDOW = 200


def fail(message):
    sys.stderr.write("error: " + message + "\n")
    raise SystemExit(2)


def strip_bullet(line):
    return BULLET_RE.sub("", line.strip())


def read_input(path_arg):
    if path_arg and path_arg != "-":
        path = Path(path_arg)
        if not path.is_file():
            fail("file not found: " + path_arg)
        try:
            return path.read_text(encoding="utf-8"), str(path)
        except UnicodeDecodeError:
            fail("file is not valid UTF-8: " + path_arg)
    if sys.stdin.isatty():
        fail("no input: pass a file path or pipe note content via stdin")
    return sys.stdin.read(), "<stdin>"


def collect_titles(lines):
    titles = []
    for line in lines:
        text = TITLE_LABEL_RE.sub("", strip_bullet(line))
        if text and not text.startswith("#"):
            titles.append(text)
    return titles


def extract_tags(lines):
    tags = []
    for line in lines:
        text = strip_bullet(line)
        if not text or text.startswith("##"):
            continue
        for token in re.split(r"[\s，,、]+", text):
            token = token.strip()
            if not token:
                continue
            tags.append(token[1:] if token.startswith("#") else token)
    return tags


def cover_items(lines):
    items = [strip_bullet(line) for line in lines]
    return [item for item in items if item]


def shot_blocks(lines):
    blocks = []
    current = []
    for line in lines:
        if line.strip() == "":
            if current:
                blocks.append("\n".join(current))
                current = []
        else:
            current.append(line)
    if current:
        blocks.append("\n".join(current))
    return [
        b for b in blocks
        if not all(part.strip().startswith("#") for part in b.splitlines())
    ]


def check_note(text):
    violations = []
    parsed = C.parse_note(text)
    secs = parsed["sections"]

    for keyword in C.SECTION_ORDER:
        if keyword not in secs:
            violations.append("[结构] 缺少固定段落：" + keyword)

    first_seen = {}
    for order_idx, header in enumerate(parsed["all_headers"]):
        for keyword in C.SECTION_ORDER:
            if keyword in header:
                if keyword in first_seen:
                    violations.append("[结构] 段落重复出现：" + keyword)
                else:
                    first_seen[keyword] = order_idx
    positions = [first_seen[k] for k in C.SECTION_ORDER if k in first_seen]
    if positions != sorted(positions):
        violations.append(
            "[结构] 段落顺序错误，固定顺序应为：" + " → ".join(C.SECTION_ORDER)
        )

    if "标题候选" in secs:
        titles = collect_titles(secs["标题候选"]["lines"])
        if len(titles) < C.TITLE_MIN_COUNT:
            violations.append(
                "[标题] 标题候选不足 %d 条（当前 %d 条）"
                % (C.TITLE_MIN_COUNT, len(titles))
            )
        seen = set()
        for title in titles:
            if title in seen:
                violations.append("[标题] 标题候选重复：" + title)
            seen.add(title)
            if len(title) > C.TITLE_MAX_CHARS:
                violations.append(
                    "[标题] 标题超 %d 字（当前 %d 字）：%s"
                    % (C.TITLE_MAX_CHARS, len(title), title)
                )

    if "正文" in secs:
        body = re.sub(r"\s+", "", "\n".join(secs["正文"]["lines"]))
        if not body:
            violations.append("[正文] 正文为空")
        else:
            if len(body) > C.BODY_MAX_CHARS:
                violations.append(
                    "[正文] 正文超 %d 字（当前 %d 字）" % (C.BODY_MAX_CHARS, len(body))
                )
            tail = body[-TAIL_WINDOW:]
            if not any(signal in tail for signal in C.INTERACTION_SIGNALS):
                violations.append(
                    "[正文] 结尾缺少互动引导信号（提问/评论区/关注类）"
                )

    if "话题标签" in secs:
        tags = extract_tags(secs["话题标签"]["lines"])
        if not (C.TAG_MIN <= len(tags) <= C.TAG_MAX):
            violations.append(
                "[标签] 话题标签数量须在 %d-%d 之间（当前 %d 个）"
                % (C.TAG_MIN, C.TAG_MAX, len(tags))
            )

    if "封面文案" in secs:
        items = cover_items(secs["封面文案"]["lines"])
        if len(items) < C.COVER_MIN_COUNT:
            violations.append(
                "[封面] 封面文案不足 %d 条（当前 %d 条）"
                % (C.COVER_MIN_COUNT, len(items))
            )
        for item in items:
            if len(item) > C.COVER_LINE_MAX_CHARS:
                violations.append(
                    "[封面] 封面文案超 %d 字（当前 %d 字）：%s"
                    % (C.COVER_LINE_MAX_CHARS, len(item), item)
                )

    if "配图" in secs:
        blocks = shot_blocks(secs["配图"]["lines"])
        if not (C.IMAGE_MIN_COUNT <= len(blocks) <= C.IMAGE_MAX_COUNT):
            violations.append(
                "[配图] 配图脚本张数须在 %d-%d 之间（当前 %d 张）"
                % (C.IMAGE_MIN_COUNT, C.IMAGE_MAX_COUNT, len(blocks))
            )
        for idx, block in enumerate(blocks, start=1):
            if "拍摄要点" not in block:
                violations.append("[配图] 第 %d 张缺少「拍摄要点」" % idx)

    if "元信息" in secs:
        meta = "\n".join(secs["元信息"]["lines"])
        for field in C.META_REQUIRED_FIELDS:
            if field not in meta:
                violations.append("[元信息] 缺少字段：" + field)

    placeholders = C.PLACEHOLDER_RE.findall(text)
    return violations, {"count": len(placeholders), "items": placeholders}


def main():
    parser = argparse.ArgumentParser(
        description="Structural hard validation for a finished note."
    )
    parser.add_argument(
        "file", nargs="?", default=None,
        help="note markdown path, or stdin when omitted or '-'",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    text, source = read_input(args.file)
    violations, placeholders = check_note(text)

    if args.json:
        payload = {
            "file": source,
            "valid": not violations,
            "violation_count": len(violations),
            "violations": violations,
            "placeholders": placeholders,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("校验对象：" + source)
        print("占位符检出：%d 处" % placeholders["count"])
        if placeholders["items"]:
            for item in placeholders["items"]:
                print("  占位：" + item)
        if violations:
            print("违规 %d 项：" % len(violations))
            for item in violations:
                print("  - " + item)
        else:
            print("校验通过：六段结构、字数与数量硬校验全部通过")
    raise SystemExit(1 if violations else 0)


if __name__ == "__main__":
    main()
