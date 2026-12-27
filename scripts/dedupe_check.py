#!/usr/bin/env python3
"""Pairwise dedupe across finished notes (C6 / AC5).

For every pair of notes computes: title character n-gram similarity (with
threshold), first-sentence equality, tag-set overlap (with threshold), and
body skeleton signature equality. Any exceeded threshold fails the run.

Exit codes: 0 = all pairs pass, 1 = at least one pair exceeds a threshold,
2 = usage or IO error (fewer than 2 files, missing files, bad encoding).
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
SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;]+")
TAG_SPLIT_RE = re.compile(r"[\s，,、]+")


def fail(message):
    sys.stderr.write("error: " + message + "\n")
    raise SystemExit(_EXIT_USAGE)


def read_note(path_arg):
    path = Path(path_arg)
    if not path.is_file():
        fail("file not found: " + path_arg)
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail("file is not valid UTF-8: " + path_arg)


def first_title(text):
    secs = C.parse_note(text)["sections"]
    if "标题候选" not in secs:
        return ""
    for line in secs["标题候选"]["lines"]:
        title = TITLE_LABEL_RE.sub("", BULLET_RE.sub("", line.strip()))
        if title and not title.startswith("#"):
            return title
    return ""


def extract_features(text):
    return {
        "title": first_title(text),
        "first_sentence": first_sentence(text),
        "tags": tag_set(text),
        "skeleton": skeleton(text),
    }


def first_sentence(text):
    secs = C.parse_note(text)["sections"]
    if "正文" not in secs:
        return ""
    body = re.sub(r"\s+", "", "\n".join(secs["正文"]["lines"]))
    for part in SENTENCE_SPLIT_RE.split(body):
        if part:
            return part
    return ""


def tag_set(text):
    secs = C.parse_note(text)["sections"]
    if "话题标签" not in secs:
        return set()
    tags = set()
    for line in secs["话题标签"]["lines"]:
        clean = BULLET_RE.sub("", line.strip())
        if not clean:
            continue
        for token in TAG_SPLIT_RE.split(clean):
            token = token.strip()
            if not token:
                continue
            tags.add(token[1:] if token.startswith("#") else token)
    return tags


def skeleton(text):
    secs = C.parse_note(text)["sections"]
    if "正文" not in secs:
        return ""
    marks = []
    for para in re.split(r"\n\s*\n", "\n".join(secs["正文"]["lines"]).strip()):
        compact = re.sub(r"\s+", "", para)
        if not compact:
            continue
        if len(compact) >= 120:
            size = "L"
        elif len(compact) >= 50:
            size = "M"
        elif len(compact) >= 15:
            size = "S"
        else:
            size = "T"
        marks.append(("E" if C.EMOJI_RE.search(para) else "n") + size)
    return "-".join(marks)


def ngram_set(value, size):
    value = re.sub(r"\s+", "", value)
    if not value:
        return set()
    if len(value) < size:
        return {value}
    return {value[i:i + size] for i in range(len(value) - size + 1)}


def jaccard(left, right):
    if not left or not right:
        return 0.0
    union = left | right
    return len(left & right) / len(union) if union else 0.0


def main():
    parser = argparse.ArgumentParser(
        description="Pairwise dedupe across finished notes."
    )
    parser.add_argument(
        "files", nargs="+",
        help="two or more finished-note markdown paths",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    if len(args.files) < 2:
        fail("need at least 2 note files, got %d" % len(args.files))

    notes = {}
    for path_arg in args.files:
        notes[path_arg] = extract_features(read_note(path_arg))

    names = sorted(notes)
    pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            left, right = names[i], names[j]
            title_sim = jaccard(
                ngram_set(notes[left]["title"], C.DEDUPE_NGRAM_SIZE),
                ngram_set(notes[right]["title"], C.DEDUPE_NGRAM_SIZE),
            )
            title_exceed = title_sim > C.DEDUPE_TITLE_SIMILARITY_MAX
            sentence_same = (
                notes[left]["first_sentence"] != ""
                and notes[left]["first_sentence"] == notes[right]["first_sentence"]
            )
            tag_overlap = jaccard(notes[left]["tags"], notes[right]["tags"])
            tag_exceed = tag_overlap > C.DEDUPE_TAG_OVERLAP_MAX
            skeleton_same = (
                notes[left]["skeleton"] != ""
                and notes[left]["skeleton"] == notes[right]["skeleton"]
            )
            pairs.append({
                "pair": left + " vs " + right,
                "title_similarity": round(title_sim, 4),
                "title_similarity_max": C.DEDUPE_TITLE_SIMILARITY_MAX,
                "title_exceed": title_exceed,
                "title_left": notes[left]["title"],
                "title_right": notes[right]["title"],
                "first_sentence_same": sentence_same,
                "tag_overlap": round(tag_overlap, 4),
                "tag_overlap_max": C.DEDUPE_TAG_OVERLAP_MAX,
                "tag_exceed": tag_exceed,
                "skeleton_same": skeleton_same,
                "passed": not (title_exceed or sentence_same or tag_exceed or skeleton_same),
            })

    all_passed = all(pair["passed"] for pair in pairs)

    if args.json:
        payload = {
            "files": names,
            "all_passed": all_passed,
            "thresholds": {
                "ngram_size": C.DEDUPE_NGRAM_SIZE,
                "title_similarity_max": C.DEDUPE_TITLE_SIMILARITY_MAX,
                "tag_overlap_max": C.DEDUPE_TAG_OVERLAP_MAX,
            },
            "pairs": pairs,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("互查重对象：%s" % ", ".join(names))
        for pair in pairs:
            status = "通过" if pair["passed"] else "超阈值"
            print("  [%s] %s" % (status, pair["pair"]))
            print("      标题相似度 %.4f（阈值 %.2f，左：%s | 右：%s）"
                  % (pair["title_similarity"], pair["title_similarity_max"],
                     pair["title_left"], pair["title_right"]))
            print("      首句相同：%s | 标签重合度 %.4f（阈值 %.2f）| 骨架相同：%s"
                  % (pair["first_sentence_same"], pair["tag_overlap"],
                     pair["tag_overlap_max"], pair["skeleton_same"]))
        print("结论：%s" % ("全部通过" if all_passed else "存在超阈值项，需改写替换项后复跑"))
    raise SystemExit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
