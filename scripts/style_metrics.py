#!/usr/bin/env python3
"""Style metrics: emoji density and average sentence length (C5 / AC7).

With a single file, prints that file's metrics. With two or more files, the
LAST file is treated as the candidate note and the preceding ones as the
account sample group; candidate deviation from the sample mean is compared
against the tolerances in constants.py (emoji per 100 chars <= 50 percent,
average sentence length <= 30 percent). Exceeding a tolerance exits 1.

Empty files count as 0 and are flagged explicitly, never silently.

Exit codes: 0 = within tolerance (or single-file metrics only),
1 = candidate deviation exceeds a tolerance, 2 = usage or IO error.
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

SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;\n]+")


def fail(message):
    sys.stderr.write("error: " + message + "\n")
    raise SystemExit(_EXIT_USAGE)


def read_text(path_arg):
    path = Path(path_arg)
    if not path.is_file():
        fail("file not found: " + path_arg)
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        fail("file is not valid UTF-8: " + path_arg)


def metrics(text):
    compact = re.sub(r"\s+", "", text)
    emoji_count = len(C.EMOJI_RE.findall(text))
    rate = (emoji_count / len(compact) * 100.0) if compact else 0.0
    sentences = [s for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]
    if sentences:
        avg = sum(len(re.sub(r"\s+", "", s)) for s in sentences) / len(sentences)
    else:
        avg = 0.0
    result = {
        "char_count": len(compact),
        "emoji_count": emoji_count,
        "emoji_per_100_chars": round(rate, 2),
        "sentence_count": len(sentences),
        "avg_sentence_len": round(avg, 2),
        "empty": not compact,
    }
    if not compact:
        result["note"] = "空文件，指标按 0 计"
    return result


def deviation(candidate, mean):
    if mean == 0:
        return 0.0 if candidate == 0 else None
    return abs(candidate - mean) / mean


def main():
    parser = argparse.ArgumentParser(
        description="Emoji density and average sentence length with tolerance check."
    )
    parser.add_argument(
        "files", nargs="+",
        help="sample files followed by the candidate file (last one) when comparing",
    )
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    args = parser.parse_args()

    per_file = []
    for path_arg in args.files:
        entry = {"file": path_arg}
        entry.update(metrics(read_text(path_arg)))
        per_file.append(entry)

    comparison = None
    exceeded = []
    if len(per_file) >= 2:
        candidate = per_file[-1]
        samples = per_file[:-1]
        sample_rate = [s["emoji_per_100_chars"] for s in samples]
        sample_len = [s["avg_sentence_len"] for s in samples]
        mean_rate = round(sum(sample_rate) / len(sample_rate), 4)
        mean_len = round(sum(sample_len) / len(sample_len), 4)
        rate_dev = deviation(candidate["emoji_per_100_chars"], mean_rate)
        len_dev = deviation(candidate["avg_sentence_len"], mean_len)
        rate_over = rate_dev is None or rate_dev > C.EMOJI_RATE_TOLERANCE
        len_over = len_dev is None or len_dev > C.SENTENCE_LEN_TOLERANCE
        comparison = {
            "candidate": candidate["file"],
            "sample_files": [s["file"] for s in samples],
            "sample_mean_emoji_per_100_chars": mean_rate,
            "sample_mean_avg_sentence_len": mean_len,
            "candidate_emoji_rate_deviation": rate_dev,
            "candidate_sentence_len_deviation": len_dev,
            "emoji_rate_tolerance": C.EMOJI_RATE_TOLERANCE,
            "sentence_len_tolerance": C.SENTENCE_LEN_TOLERANCE,
            "emoji_rate_over_tolerance": rate_over,
            "sentence_len_over_tolerance": len_over,
        }
        if rate_over:
            exceeded.append("emoji 密度偏差超容差（每百字）")
        if len_over:
            exceeded.append("平均句长偏差超容差")

    if args.json:
        payload = {
            "files": per_file,
            "comparison": comparison,
            "within_tolerance": not exceeded,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for entry in per_file:
            print("%s | 每百字 emoji %.2f | 平均句长 %.2f%s"
                  % (entry["file"], entry["emoji_per_100_chars"],
                     entry["avg_sentence_len"],
                     (" | " + entry["note"]) if entry.get("note") else ""))
        if comparison:
            print("样本组均值：emoji %.2f / 百字，句长 %.2f" % (
                comparison["sample_mean_emoji_per_100_chars"],
                comparison["sample_mean_avg_sentence_len"],
            ))
            print("候选文件：%s" % comparison["candidate"])
            if exceeded:
                print("超容差项：%s" % "；".join(exceeded))
            else:
                print("候选文件偏差在容差内")
        else:
            print("单文件模式：仅输出指标，不做容差判定")
    raise SystemExit(1 if exceeded else 0)


if __name__ == "__main__":
    main()
