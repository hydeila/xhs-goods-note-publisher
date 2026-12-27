#!/usr/bin/env python3
"""Fill a finished note (markdown) into the Xiaohongshu creator publish page.

The script STOPS BEFORE PUBLISHING by default: it uploads the images, sets the
title, body and real topic tags (data-topic anchors from the suggestion panel),
verifies everything, saves a preview screenshot, and leaves the tab open.
Publishing only happens with an explicit `--publish --xy X,Y` (use after the
user has confirmed, coordinates read off the screenshot).

Note markdown follows the six-section format validated by validate_note.py:
  ## 标题候选 / ## 正文 / ## 话题标签 / ## 封面文案 / ## 配图与拍摄脚本 / ## 元信息
Image order is taken from the 配图 section: `图1（images/xx.png）...`.

Usage:
  python upload_note.py ../xhs-notes/2026.../note-02-主场情怀.md --shot publish-02-preview.png
  python upload_note.py note.md --dry-run
  python upload_note.py note.md --tags "周冠宇" "F1周边" ...      # override tags
  # after the user confirms, on the SAME tab printed by the fill run:
  python upload_note.py note.md --click-only <target> --publish --xy 774,627
"""
import argparse
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdp  # noqa: E402
import constants as C  # noqa: E402

PUBLISH_URL = "https://creator.xiaohongshu.com/publish/publish?from=homepage&target=image"
TITLE_SELECTOR = 'input[placeholder="填写标题会有更多赞哦"]'
EDITOR_SELECTOR = ".tiptap.ProseMirror"


# ----------------------------------------------------------------------------- parsing
def parse_note(text):
    parsed = C.parse_note(text)
    secs = parsed["sections"]

    def lines_of(key):
        return [ln.strip() for ln in secs.get(key, {}).get("lines", [])]

    title_candidates = []
    for ln in lines_of("标题候选"):
        m = re.match(r"^(?:[-*+]|\d+[.、)])\s*(.+)$", ln)
        if m and m.group(1).strip():
            title_candidates.append(m.group(1).strip())

    body_lines = [ln.strip() for ln in secs.get("正文", {}).get("lines", [])]
    while body_lines and not body_lines[0]:
        body_lines.pop(0)
    while body_lines and not body_lines[-1]:
        body_lines.pop()
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(body_lines)).strip()

    tags = []
    for ln in lines_of("话题标签"):
        for t in re.findall(r"#\s*([^\s#]+)", ln):
            if t not in tags:
                tags.append(t)

    images = []
    for ln in lines_of("配图"):
        for m in re.finditer(r"图\s*(\d+)\s*[（(]\s*([^）)]+?\.(?:png|jpe?g|webp))\s*[）)]", ln, re.IGNORECASE):
            images.append((int(m.group(1)), m.group(2).strip()))
    images = [p for _, p in sorted(images)]

    return {
        "title_candidates": title_candidates,
        "title": title_candidates[0] if title_candidates else None,
        "body": body,
        "tags": tags,
        "images": images,
    }


# ----------------------------------------------------------------------------- JS payloads
def js_set_title(title):
    return (
        "(() => { const el = document.querySelector(%s); if (!el) return JSON.stringify({ok:false,reason:'no title input'});"
        " const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;"
        " setter.call(el, %s); el.dispatchEvent(new Event('input', {bubbles:true})); el.dispatchEvent(new Event('change', {bubbles:true}));"
        " return JSON.stringify({ok:true, value: el.value, len: el.value.length}); })()"
    ) % (json.dumps(TITLE_SELECTOR), json.dumps(title, ensure_ascii=False))


def js_set_body(body):
    return (
        "(() => { const ed = document.querySelector('%s'); if (!ed) return JSON.stringify({ok:false,reason:'no editor'});"
        " ed.focus(); const sel = window.getSelection(); const r = document.createRange();"
        " r.selectNodeContents(ed); r.collapse(false); sel.removeAllRanges(); sel.addRange(r);"
        " const ok = document.execCommand('insertText', false, %s);"
        " return JSON.stringify({ok: ok, len: (ed.innerText||'').replace(/\\s+/g,'').length}); })()"
    ) % (EDITOR_SELECTOR, json.dumps(body, ensure_ascii=False))


TAG_JS = r"""
(async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const ed = document.querySelector('.tiptap.ProseMirror');
  if (!ed) return JSON.stringify({ ok: false, reason: 'no editor' });
  const kw = __KW__;
  const cnt = () => ed.querySelectorAll('.tiptap-topic').length;
  const before = cnt();
  ed.focus();
  const sel = window.getSelection();
  const range = document.createRange();
  range.selectNodeContents(ed);
  range.collapse(false);
  sel.removeAllRanges();
  sel.addRange(range);
  document.execCommand('insertText', false, ' #' + kw);
  const want = ('#' + kw).toLowerCase();
  const t0 = Date.now();
  let hit = null, seen = [];
  while (Date.now() - t0 < __TAG_TIMEOUT_MS__) {
    await sleep(400);
    const names = Array.from(document.querySelectorAll('.item .name'));
    seen = Array.from(new Set(names.map(n => (n.innerText || '').trim())));
    hit = names.find(n => (n.innerText || '').trim().toLowerCase() === want);
    if (hit) break;
  }
  if (!hit) {
    // remove the plain text we inserted so it does not linger as a fake tag
    const r = document.createRange();
    r.selectNodeContents(ed);
    r.collapse(false);
    const s = window.getSelection();
    s.removeAllRanges();
    s.addRange(r);
    for (let i = 0; i < kw.length + 2; i++) document.execCommand('delete');
    return JSON.stringify({ ok: false, kw, reason: 'no exact suggestion', seen: seen.slice(0, 25) });
  }
  hit.click();
  const t1 = Date.now();
  let after = before;
  while (Date.now() - t1 < 6000) {
    await sleep(300);
    after = cnt();
    if (after > before) break;
  }
  return JSON.stringify({ ok: after > before, kw, before, after });
})()
"""

VERIFY_JS = r"""
(() => {
  const ti = document.querySelector('input[placeholder="填写标题会有更多赞哦"]');
  const ed = document.querySelector('.tiptap.ProseMirror');
  if (!ed) return JSON.stringify({ error: 'no editor' });
  const topics = Array.from(ed.querySelectorAll('.tiptap-topic')).map(a => {
    let d = {};
    try { d = JSON.parse(a.getAttribute('data-topic') || '{}'); } catch (e) {}
    return { name: d.name || (a.innerText || '').replace('[话题]#', ''), id: d.id || '', link: d.link || '' };
  });
  const paras = Array.from(ed.querySelectorAll('p')).map(p => (p.innerText || '').trim());
  const plain = paras.filter(Boolean).join('').replace(/#[^#\s]+\[话题\]#/g, '').replace(/\s+/g, '');
  const counter = (document.body.innerText.match(/\d+\s*\/\s*1000/) || [null])[0];
  return JSON.stringify({
    url: location.href,
    title: ti ? ti.value : null,
    titleLen: ti ? ti.value.length : null,
    paras,
    bodyCharsNoSpace: plain.length,
    counter,
    topics
  });
})()
"""

UPLOAD_DONE_JS = r"""
(() => {
  const ed = document.querySelector('.tiptap.ProseMirror');
  const ti = document.querySelector('input[placeholder="填写标题会有更多赞哦"]');
  const text = document.body.innerText || '';
  return !!(ed && ti) && !/上传中/.test(text);
})()
"""


# ----------------------------------------------------------------------------- steps
def fill(target, note, tag_timeout=15.0, verbose=True):
    result = {"target": target, "steps": {}, "failed_tags": []}

    cdp.wait_for(target, "!!document.querySelector('input.upload-input')", timeout=40, label="publish page file input")

    result["steps"]["upload"] = cdp.set_files(target, "input.upload-input", note["images"])
    cdp.wait_for(target, UPLOAD_DONE_JS, timeout=90, interval=1.0, label="uploaded images + editor")

    res_title = cdp.eval_json(target, js_set_title(note["title"]))
    result["steps"]["title"] = res_title
    if not res_title.get("ok"):
        raise cdp.ProxyError("title not set: %s" % res_title)

    res_body = cdp.eval_json(target, js_set_body(note["body"]))
    result["steps"]["body"] = res_body
    if not res_body.get("ok"):
        raise cdp.ProxyError("body not set: %s" % res_body)

    tag_results = []
    for kw in note["tags"]:
        js = TAG_JS.replace("__KW__", json.dumps(kw, ensure_ascii=False)).replace("__TAG_TIMEOUT_MS__", str(int(tag_timeout * 1000)))
        try:
            r = cdp.eval_json(target, js, timeout=45)
        except cdp.ProxyError as exc:
            r = {"ok": False, "kw": kw, "reason": str(exc)}
        tag_results.append(r)
        if verbose:
            print("  tag %-12s %s" % (kw, "ok" if r.get("ok") else "FAILED " + str(r.get("reason") or r.get("seen"))), file=sys.stderr)
        if not r.get("ok"):
            result["failed_tags"].append({"kw": kw, "seen": r.get("seen"), "reason": r.get("reason")})
        time.sleep(0.5)
    result["steps"]["tags"] = tag_results
    return result


def publish(target, xy, timeout=45):
    x, y = xy
    cdp.click_xy(target, x, y)
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(1.5)
        try:
            url = cdp.evaljs(target, "location.href")
        except cdp.ProxyError:
            continue
        if url and "/publish/success" in url:
            return {"published": True, "url": url}
    return {"published": False, "url": cdp.evaljs(target, "location.href")}


def main():
    ap = argparse.ArgumentParser(description="Fill a note into the XHS publish page; never publishes unless --publish.")
    ap.add_argument("note", help="path to note-*.md")
    ap.add_argument("--title", default=None, help="override title (default: first 标题候选)")
    ap.add_argument("--title-index", type=int, default=1, help="1-based title candidate to use (default 1)")
    ap.add_argument("--tags", nargs="*", default=None, help="override tag list (without #)")
    ap.add_argument("--images", nargs="*", default=None, help="override image paths (default: parsed from 配图 section)")
    ap.add_argument("--shot", default=None, help="preview screenshot path (default: <note dir>/publish-preview.png)")
    ap.add_argument("--tag-timeout", type=float, default=15.0, help="seconds to wait for each tag suggestion (default 15)")
    ap.add_argument("--dry-run", action="store_true", help="only parse and print, touch no browser")
    ap.add_argument("--stop-after", choices=["upload", "title", "body", "tags", "verify"], default="verify",
                    help="stop after a given step (debugging)")
    ap.add_argument("--publish", action="store_true", help="REAL PUBLISH: click the bottom red button (needs --xy)")
    ap.add_argument("--xy", default=None, help="viewport coordinates 'x,y' of the bottom red 发布 button")
    ap.add_argument("--click-only", default=None, metavar="TARGET",
                    help="skip filling; only click publish on an already-filled tab (needs --publish --xy)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    note_path = os.path.abspath(args.note)
    note_dir = os.path.dirname(note_path)
    with open(note_path, "r", encoding="utf-8") as fh:
        text = fh.read()

    if args.click_only:
        if not (args.publish and args.xy):
            print("ERROR: --click-only needs --publish --xy X,Y", file=sys.stderr)
            raise SystemExit(2)
        try:
            cdp.require_connected()
        except cdp.ProxyError as exc:
            print("ERROR: " + str(exc), file=sys.stderr)
            raise SystemExit(2)
        x, y = (int(v) for v in args.xy.split(","))
        res = publish(args.click_only, (x, y))
        print(json.dumps(res, ensure_ascii=False))
        raise SystemExit(0 if res.get("published") else 1)

    note = parse_note(text)
    if args.title:
        note["title"] = args.title
    elif args.title_index and 1 <= args.title_index <= len(note["title_candidates"]):
        note["title"] = note["title_candidates"][args.title_index - 1]
    if args.tags:
        note["tags"] = [t.lstrip("#") for t in args.tags]
    if args.images:
        note["images"] = args.images
    note["images"] = [p if os.path.isabs(p) else os.path.join(note_dir, p) for p in note["images"]]

    problems = []
    if not note["title"]:
        problems.append("missing title (标题候选 is empty)")
    elif len(note["title"]) > C.TITLE_MAX_CHARS:
        problems.append("title longer than %d chars: %s" % (C.TITLE_MAX_CHARS, note["title"]))
    if not note["body"]:
        problems.append("missing body (正文 is empty)")
    if not note["images"]:
        problems.append("no images parsed from 配图 section (use --images)")
    for p in note["images"]:
        if not os.path.isfile(p):
            problems.append("image not found: " + p)
    if args.json:
        print(json.dumps(note, ensure_ascii=False, indent=2))
    if problems:
        print("ERROR: " + "; ".join(problems), file=sys.stderr)
        raise SystemExit(2)
    if args.dry_run:
        if not args.json:
            print("DRY RUN OK")
            print("title (%d): %s" % (len(note["title"]), note["title"]))
            print("images (%d):" % len(note["images"]))
            for p in note["images"]:
                print("  " + p)
            print("tags (%d): %s" % (len(note["tags"]), " ".join("#" + t for t in note["tags"])))
            print("body (%d chars no-space):" % len(re.sub(r"\s+", "", note["body"])))
            print(note["body"])
        raise SystemExit(0)

    try:
        cdp.require_connected()
    except cdp.ProxyError as exc:
        print("ERROR: " + str(exc), file=sys.stderr)
        raise SystemExit(2)

    target = cdp.new_tab(PUBLISH_URL)
    raw = fill(target, note, tag_timeout=args.tag_timeout)
    if args.stop_after in ("upload", "title", "body", "tags"):
        print(json.dumps({"target": target, "steps": raw["steps"], "stopped_after": args.stop_after}, ensure_ascii=False, indent=2))
        raise SystemExit(0)

    time.sleep(1.0)
    cdp.evaljs(target, "(() => { const ed = document.querySelector('.tiptap.ProseMirror'); if (ed) ed.blur(); const p = document.querySelector('.publish-page'); if (p) p.scrollTop = 0; window.scrollTo(0,0); return 'ok'; })()")
    time.sleep(0.8)
    shot = args.shot or os.path.join(note_dir, "publish-preview.png")
    verify = cdp.eval_json(target, VERIFY_JS)
    try:
        cdp.screenshot(target, shot)
    except cdp.ProxyError as exc:
        shot = None
        print("WARN: screenshot failed: %s" % exc, file=sys.stderr)

    summary = {
        "target": target,
        "note": note_path,
        "title": verify.get("title"),
        "title_len": verify.get("titleLen"),
        "body_chars": verify.get("bodyCharsNoSpace"),
        "counter": verify.get("counter"),
        "topics": [t["name"] for t in verify.get("topics", [])],
        "topics_missing_id": [t["name"] for t in verify.get("topics", []) if not t.get("id")],
        "topics_missing_link": [t["name"] for t in verify.get("topics", []) if not t.get("link")],
        "failed_tags": raw.get("failed_tags", []),
        "screenshot": shot,
        "published": False,
        "next": "page is filled but NOT published; ask the user to confirm, then rerun with --publish --xy X,Y on this target",
    }

    if args.publish:
        if not args.xy:
            print("ERROR: --publish needs --xy X,Y (read it off the screenshot)", file=sys.stderr)
            raise SystemExit(2)
        x, y = (int(v) for v in args.xy.split(","))
        summary["publish"] = publish(target, (x, y))
        summary["published"] = bool(summary["publish"].get("published"))

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print("target: %s" % target)
        print("标题(%d字): %s" % (len(summary["title"] or ""), summary["title"]))
        print("正文: %d 字（不含话题）  计数器: %s" % (summary["body_chars"] or 0, summary["counter"]))
        print("话题(%d): %s" % (len(summary["topics"]), " ".join("#" + t for t in summary["topics"])))
        if summary["failed_tags"]:
            print("未生成的话题: %s" % ", ".join(f["kw"] for f in summary["failed_tags"]))
        if summary["topics_missing_link"]:
            print("提示: 以下话题无 link 字段（有 id 仍可发布）: %s" % ", ".join(summary["topics_missing_link"]))
        print("截图: %s" % summary["screenshot"])
        print("状态: 已填入，未发布（等待用户确认）" if not summary["published"] else "状态: 已发布")

    raise SystemExit(0 if not summary["failed_tags"] else 1)


if __name__ == "__main__":
    main()
