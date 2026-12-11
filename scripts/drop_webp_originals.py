#!/usr/bin/env python3
"""從 Hugo 輸出拿掉「已有較小 WebP」的 PNG/JPG/GIF，並把引用改到那個 WebP。

GitHub Pages 已發布站上限 1GB，部署超過 10 分鐘會被取消（2026-12-11 成品 1.26GB，
同步卡在 syncing_files 直到逾時，當天的頁面沒有上線）。figure 已經用 <source type="image/webp">，
原圖只是 fallback。static/ 裡的原圖不動，只改 public/。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RASTER = {".png", ".jpg", ".jpeg", ".gif"}
TEXT = {".html", ".css", ".js", ".mjs", ".json", ".xml", ".svg", ".txt", ".webmanifest"}
# 留一點空間給同步時間。平台上限是 1GB。
MAX_BYTES = 900_000_000


def drop_originals(public: Path, max_bytes: int = MAX_BYTES) -> tuple[int, int]:
    pairs: list[tuple[Path, str, str]] = []
    for src in public.rglob("*"):
        if not src.is_file() or src.suffix.lower() not in RASTER:
            continue
        webp = src.with_suffix(".webp")
        if not webp.is_file() or webp.stat().st_size >= src.stat().st_size:
            continue
        old = src.relative_to(public).as_posix()
        new = webp.relative_to(public).as_posix()
        pairs.append((src, old, new))
    pairs.sort(key=lambda item: -len(item[1]))
    repl = {old: new for _, old, new in pairs}
    saved = removed = rewritten = 0
    if repl:
        alts = "|".join(re.escape(old) for old in repl)
        rx = re.compile(rf"(?<![A-Za-z0-9_.\-])(?:{alts})(?![A-Za-z0-9_.\-])")
        for text in public.rglob("*"):
            if not text.is_file() or text.suffix.lower() not in TEXT:
                continue
            data = text.read_text(encoding="utf-8", errors="surrogateescape")
            updated = rx.sub(lambda m: repl[m.group(0)], data)
            if updated != data:
                text.write_text(updated, encoding="utf-8", errors="surrogateescape")
                rewritten += 1
        for src, _, _ in pairs:
            saved += src.stat().st_size
            src.unlink()
            removed += 1
    total = sum(p.stat().st_size for p in public.rglob("*") if p.is_file())
    print(f"拿掉 {removed} 張原圖（{saved / 1e6:.1f} MB），改寫 {rewritten} 個檔，public/ {total / 1e6:.1f} MB")
    if total > max_bytes:
        raise SystemExit(f"public/ 仍有 {total / 1e6:.0f} MB，超過 {max_bytes / 1e6:.0f} MB，Pages 部署會再逾時")
    return removed, rewritten


if __name__ == "__main__":
    root = Path(sys.argv[1] if len(sys.argv) > 1 else "public")
    drop_originals(root)
