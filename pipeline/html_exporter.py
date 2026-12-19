from __future__ import annotations

import base64
import html
import json
import mimetypes
from pathlib import Path
from typing import Callable

from core.models.published_work import ReaderWorkDetail
from pipeline.reader_catalog import is_safe_media_filename

MAX_INLINE_IMAGE_BYTES = int(1.2 * 1024 * 1024)  # 1.2 MB per image cap

_ASSET_MIME_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
}


def _safe_json_for_script(data: object) -> str:
    """Serialize JSON safely for direct inclusion inside an HTML <script> block."""
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def _resolve_asset_path(
    url: str,
    *,
    work_id: str,
    static_dir: Path,
    media_resolver: Callable[[str], Path | None] | None,
) -> Path | None:
    cleaned = (url or "").strip()
    if not cleaned:
        return None

    if cleaned.startswith("/static/theater/"):
        filename = cleaned[len("/static/theater/") :]
        if not is_safe_media_filename(filename):
            return None
        theater_dir = (static_dir / "theater").resolve()
        candidate = (theater_dir / filename).resolve()
        if theater_dir in candidate.parents and candidate.is_file():
            return candidate
        return None

    reader_prefix = f"/api/reader/works/{work_id}/media/"
    if cleaned.startswith(reader_prefix):
        filename = cleaned[len(reader_prefix) :]
        if not is_safe_media_filename(filename):
            return None
        if media_resolver is not None:
            try:
                resolved = media_resolver(filename)
                if resolved is not None and resolved.is_file():
                    return resolved
            except Exception:
                return None
        theater_dir = (static_dir / "theater").resolve()
        candidate = (theater_dir / filename).resolve()
        if theater_dir in candidate.parents and candidate.is_file():
            return candidate
        return None

    return None


def _encode_asset_data_uri(path: Path) -> str | None:
    ext = path.suffix.lower()
    mime = _ASSET_MIME_TYPES.get(ext)
    if not mime:
        guessed, _ = mimetypes.guess_type(str(path))
        if guessed and guessed.startswith("image/"):
            mime = guessed
        else:
            return None
    try:
        size = path.stat().st_size
        if size <= 0 or size > MAX_INLINE_IMAGE_BYTES:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _collect_asset_urls(work: ReaderWorkDetail) -> list[str]:
    urls: list[str] = []
    seen: set[str] = set()

    def _add(url: str | None) -> None:
        cleaned = (url or "").strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            urls.append(cleaned)

    _add(work.cover_url)
    for anchor in work.tree.visual_bible.character_anchors:
        _add(anchor.portrait_url)
    for node in work.tree.nodes.values():
        _add(node.media.image_url)
        _add(node.media.music_url)
        for portrait in node.portrait_overrides.values():
            _add(portrait)
        for ending in [node.ending, *node.ending_variants]:
            if ending:
                _add(ending.image_url)
        for beat in node.beats:
            _add(beat.media.image_url)
        for choice in node.choices:
            _add(choice.preview_image_url)
    return urls


def export_playable_theater_html(
    work: ReaderWorkDetail,
    static_dir: Path,
    media_resolver: Callable[[str], Path | None] | None = None,
) -> str:
    """Export a zero-dependency, self-contained offline playable interactive theater HTML file."""
    asset_map: dict[str, str] = {}
    for url in _collect_asset_urls(work):
        path = _resolve_asset_path(
            url,
            work_id=work.work_id,
            static_dir=static_dir,
            media_resolver=media_resolver,
        )
        if path is None:
            continue
        data_uri = _encode_asset_data_uri(path)
        if data_uri:
            asset_map[url] = data_uri

    # Strip video URLs & non-inlined external URLs so the offline file makes zero network requests
    work_payload = work.model_dump(mode="json")
    work_payload["cover_url"] = work.cover_url if work.cover_url in asset_map else ""
    tree_payload = work_payload.get("tree", {})
    for anchor in tree_payload.get("visual_bible", {}).get("character_anchors", []):
        if anchor.get("portrait_url") not in asset_map:
            anchor["portrait_url"] = ""
    for node in tree_payload.get("nodes", {}).values():
        node["portrait_overrides"] = {
            name: url for name, url in node["portrait_overrides"].items() if url in asset_map
        }
        for ending in [node.get("ending"), *node.get("ending_variants", [])]:
            if ending and ending.get("image_url") not in asset_map:
                ending["image_url"] = ""
        media = node.get("media") or {}
        if media.get("music_url") not in asset_map:
            media["music_url"] = ""
        if media.get("image_url") not in asset_map:
            media["image_url"] = ""
        media["video_url"] = ""
        for beat in node.get("beats") or []:
            bmedia = beat.get("media") or {}
            if bmedia.get("image_url") not in asset_map:
                bmedia["image_url"] = ""
            bmedia["video_url"] = ""
        for choice in node.get("choices") or []:
            if choice.get("preview_image_url") not in asset_map:
                choice["preview_image_url"] = ""

    bundle = {
        "work": work_payload,
        "assets": asset_map,
    }
    embedded_json = _safe_json_for_script(bundle)
    safe_title = html.escape(work.title or "互动影游")
    safe_subtitle = html.escape(work.subtitle or "离线单文件互动影游")
    safe_author = html.escape(work.author_label or "TaiJianICU")

    return _HTML_TEMPLATE.format(
        page_title=safe_title,
        work_subtitle=safe_subtitle,
        work_author=safe_author,
        embedded_json=embedded_json,
        atmosphere=(static_dir / "honglou-atmosphere.js").read_text(encoding="utf-8")
        if work.work_id == "honglou_dream" else "",
    )


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{page_title} · 离线互动影游</title>
<style>
:root {{
  --bg: #05070b;
  --panel: rgba(11, 15, 24, 0.84);
  --panel-strong: rgba(9, 12, 20, 0.94);
  --border: rgba(221, 168, 114, 0.22);
  --border-strong: rgba(221, 168, 114, 0.55);
  --gold: #dda872;
  --gold-soft: rgba(221, 168, 114, 0.16);
  --text: #f3efe6;
  --muted: #a6aab7;
  --danger: #e26d6d;
  --ok: #78c99a;
  --serif: "Songti SC", "STSong", "Noto Serif CJK SC", "SimSun", Georgia, serif;
  --sans: "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", system-ui, -apple-system, sans-serif;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 100%; height: 100%; overflow: hidden;
  background: var(--bg); color: var(--text);
  font-family: var(--sans);
  -webkit-font-smoothing: antialiased;
  user-select: none;
}}
.stage {{
  position: relative; width: 100vw; height: 100vh; overflow: hidden;
  background: radial-gradient(circle at 50% 35%, #162033 0%, #090d16 55%, #05070b 100%);
}}
.bg-layer {{
  position: absolute; inset: -4%; background-size: cover; background-position: center;
  transition: opacity 0.85s ease, transform 14s ease-out;
  transform: scale(1.04); opacity: 0;
  filter: brightness(0.76) contrast(1.06) saturate(0.92);
}}
.bg-layer.active {{ opacity: 1; transform: scale(1.11); }}
.vignette {{
  position: absolute; inset: 0; pointer-events: none;
  background:
    radial-gradient(ellipse at center, rgba(5,7,11,0.08) 25%, rgba(5,7,11,0.78) 100%),
    linear-gradient(180deg, rgba(5,7,11,0.72) 0%, rgba(5,7,11,0.04) 24%, rgba(5,7,11,0.18) 58%, rgba(5,7,11,0.94) 100%);
}}
#rain-canvas {{
  position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; opacity: 0.42;
}}
.portraits {{
  position: absolute; inset: 0; pointer-events: none;
  display: flex; justify-content: space-between; align-items: flex-end;
  padding: 0 5vw 14vh; z-index: 4;
}}
.portrait-slot {{
  width: min(26vw, 310px); max-height: 70vh; aspect-ratio: 3/4;
  border-radius: 14px; overflow: hidden; opacity: 0;
  transform: translateY(18px) scale(0.95);
  transition: opacity 0.45s ease, transform 0.45s ease, filter 0.35s ease, box-shadow 0.35s ease;
  border: 1px solid rgba(221,168,114,0.18);
  box-shadow: 0 24px 60px rgba(0,0,0,0.65);
  background: rgba(8,10,16,0.5);
}}
.portrait-slot.visible {{ opacity: 0.62; filter: brightness(0.62) saturate(0.8); transform: translateY(8px) scale(0.96); }}
.portrait-slot.speaking {{
  opacity: 1; filter: brightness(1.04) saturate(1.04); transform: translateY(0) scale(1.01);
  border-color: var(--border-strong);
  box-shadow: 0 26px 70px rgba(0,0,0,0.78), 0 0 26px rgba(221,168,114,0.22);
}}
.portrait-slot img {{ width: 100%; height: 100%; object-fit: cover; display: block; }}
.portrait-tag {{
  position: absolute; left: 10px; bottom: 10px;
  padding: 3px 10px; border-radius: 999px; font-size: 12px;
  background: rgba(5,7,11,0.78); border: 1px solid var(--border); color: var(--gold);
}}

/* Top HUD */
.hud-top {{
  position: absolute; top: 0; left: 0; right: 0; z-index: 20;
  display: flex; justify-content: space-between; align-items: center; gap: 12px;
  padding: 14px 20px;
  background: linear-gradient(180deg, rgba(5,7,11,0.86) 0%, rgba(5,7,11,0) 100%);
  transition: opacity 0.3s ease, transform 0.3s ease;
}}
.brand-block {{ display: flex; flex-direction: column; gap: 2px; min-width: 0; }}
.brand-title {{
  font-family: var(--serif); font-size: 17px; letter-spacing: 0.08em; color: var(--gold);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}}
.brand-sub {{ font-size: 12px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.hud-actions {{ display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }}
.hud-btn {{
  appearance: none; border: 1px solid var(--border); background: rgba(12,16,26,0.72);
  color: var(--text); padding: 6px 12px; border-radius: 999px; font-size: 12px;
  cursor: pointer; backdrop-filter: blur(10px); transition: all 0.2s ease;
}}
.hud-btn:hover {{ border-color: var(--gold); color: var(--gold); background: rgba(221,168,114,0.12); }}
.hud-btn.active {{ border-color: var(--gold); background: var(--gold-soft); color: var(--gold); }}

/* Toast Notifications */
.toast-stack {{
  position: absolute; top: 68px; right: 20px; z-index: 25;
  display: flex; flex-direction: column; gap: 8px; pointer-events: none; max-width: 340px;
}}
.toast {{
  padding: 9px 14px; border-radius: 10px; font-size: 12.5px; line-height: 1.45;
  background: rgba(14, 18, 30, 0.92); border: 1px solid var(--border-strong); color: #f6dcb8;
  box-shadow: 0 12px 28px rgba(0,0,0,0.55); animation: toastIn 0.35s ease;
}}
@keyframes toastIn {{ from {{ opacity: 0; transform: translateX(18px); }} to {{ opacity: 1; transform: translateX(0); }} }}

/* Title Card */
.title-card {{
  position: absolute; inset: 0; z-index: 18;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  background: rgba(5, 7, 11, 0.82); backdrop-filter: blur(8px);
  text-align: center; padding: 24px; cursor: pointer;
  opacity: 0; pointer-events: none; transition: opacity 0.45s ease;
}}
.title-card.show {{ opacity: 1; pointer-events: auto; }}
.title-card-eyebrow {{
  font-size: 12px; letter-spacing: 0.28em; text-transform: uppercase; color: var(--gold); margin-bottom: 12px;
}}
.title-card-main {{
  font-family: var(--serif); font-size: clamp(26px, 4.2vw, 44px); letter-spacing: 0.14em; color: var(--text);
  margin-bottom: 10px;
}}
.title-card-sub {{ font-size: 14px; color: var(--muted); max-width: 560px; line-height: 1.7; }}

/* Dialogue Box */
.dialogue-wrap {{
  position: absolute; left: 0; right: 0; bottom: 0; z-index: 15;
  padding: 0 24px 22px; display: flex; flex-direction: column; align-items: center; gap: 12px;
  transition: opacity 0.3s ease, transform 0.3s ease;
}}
.choices-panel {{
  width: min(920px, 100%); display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 10px; margin-bottom: 4px; max-height: 32vh; overflow-y: auto;
}}
.choices-panel.hidden {{ display: none; }}
.choice-card {{
  text-align: left; padding: 13px 15px; border-radius: 12px;
  background: rgba(12, 16, 26, 0.88); border: 1px solid var(--border);
  color: var(--text); cursor: pointer; backdrop-filter: blur(12px);
  transition: transform 0.2s ease, border-color 0.2s ease, background 0.2s ease;
  display: flex; flex-direction: column; gap: 6px;
}}
.choice-card:hover:not(.locked) {{
  transform: translateY(-2px); border-color: var(--gold); background: rgba(24, 29, 44, 0.94);
}}
.choice-card.secret {{
  border-color: rgba(221, 168, 114, 0.65);
  box-shadow: 0 0 22px rgba(221, 168, 114, 0.16);
}}
.choice-card.locked {{ opacity: 0.52; cursor: not-allowed; border-style: dashed; }}
.choice-head {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
.choice-tone {{
  font-size: 11px; padding: 2px 8px; border-radius: 999px;
  background: var(--gold-soft); color: var(--gold); border: 1px solid var(--border);
}}
.choice-title {{ font-family: var(--serif); font-size: 15px; color: var(--text); font-weight: 600; }}
.choice-hook {{ font-size: 12.5px; color: var(--muted); line-height: 1.5; }}
.choice-meta {{ font-size: 11.5px; color: #c7a983; }}

.dialogue-box {{
  width: min(1020px, 100%); min-height: 196px;
  padding: 20px 28px 18px; border-radius: 18px;
  background: rgba(8, 11, 18, 0.88); border: 1px solid var(--border);
  backdrop-filter: blur(18px); box-shadow: 0 22px 58px rgba(0,0,0,0.74);
  cursor: pointer; position: relative;
}}
.dialogue-header {{
  display: flex; justify-content: space-between; align-items: center; gap: 12px; margin-bottom: 10px;
}}
.speaker-badge {{
  display: inline-flex; align-items: center; gap: 8px;
  font-family: var(--serif); font-size: 15px; letter-spacing: 0.08em; color: var(--gold);
}}
.dialogue-meta {{ font-size: 12px; color: var(--muted); display: flex; gap: 10px; align-items: center; }}
.dialogue-text {{
  font-family: var(--serif); font-size: clamp(16px, 1.6vw, 17.5px);
  line-height: 1.92; color: var(--text); min-height: 140px; max-height: 44vh; overflow-y: auto;
  padding-right: 8px; white-space: pre-wrap; user-select: text;
}}
.dialogue-footer {{
  margin-top: 12px; display: flex; justify-content: space-between; align-items: center;
  font-size: 12px; color: var(--muted);
}}
.advance-hint {{ color: var(--gold); animation: pulse 1.6s infinite; }}
@keyframes pulse {{ 0%,100% {{ opacity: 0.45; }} 50% {{ opacity: 1; }} }}

/* Hide UI mode */
body.ui-hidden .hud-top, body.ui-hidden .dialogue-wrap {{ opacity: 0; pointer-events: none; }}
.ui-restore-pill {{
  position: fixed; bottom: 16px; right: 16px; z-index: 30; display: none;
  padding: 7px 14px; border-radius: 999px; font-size: 12px;
  background: rgba(5,7,11,0.75); border: 1px solid var(--border); color: var(--gold); cursor: pointer;
}}
body.ui-hidden .ui-restore-pill {{ display: inline-block; }}

/* Drawers / Modals */
.modal-backdrop {{
  position: fixed; inset: 0; z-index: 40; display: none;
  background: rgba(3, 5, 10, 0.78); backdrop-filter: blur(8px);
  align-items: center; justify-content: center; padding: 20px;
}}
.modal-backdrop.open {{ display: flex; }}
.modal-card {{
  width: min(760px, 100%); max-height: 84vh; overflow-y: auto;
  background: var(--panel-strong); border: 1px solid var(--border-strong);
  border-radius: 16px; padding: 22px 24px; box-shadow: 0 24px 80px rgba(0,0,0,0.85);
}}
.modal-head {{
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid var(--border); padding-bottom: 12px; margin-bottom: 16px;
}}
.modal-head h2 {{ font-family: var(--serif); font-size: 19px; color: var(--gold); letter-spacing: 0.08em; }}
.section-label {{
  font-size: 12px; letter-spacing: 0.16em; text-transform: uppercase;
  color: var(--gold); margin: 14px 0 8px;
}}
.rel-item, .clue-item, .save-slot, .node-jump-item {{
  padding: 11px 14px; border-radius: 10px; margin-bottom: 8px;
  background: rgba(255,255,255,0.03); border: 1px solid rgba(255,255,255,0.08);
}}
.bar-row {{ display: flex; align-items: center; gap: 10px; margin-top: 6px; font-size: 12px; color: var(--muted); }}
.bar-track {{ flex: 1; height: 6px; border-radius: 999px; background: rgba(255,255,255,0.1); overflow: hidden; }}
.bar-fill {{ height: 100%; background: linear-gradient(90deg, #b8834b, var(--gold)); }}
.save-slot {{ display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }}
.stats-grid {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 10px; margin-bottom: 14px;
}}
.stat-box {{
  padding: 12px; border-radius: 10px; text-align: center;
  background: rgba(221,168,114,0.07); border: 1px solid var(--border);
}}
.stat-num {{ font-family: var(--serif); font-size: 24px; color: var(--gold); }}
.stat-cap {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
.node-jump-item {{
  display: flex; justify-content: space-between; align-items: center; gap: 10px; cursor: pointer;
}}
.node-jump-item:hover {{ border-color: var(--gold); background: rgba(221,168,114,0.08); }}
.node-jump-item.current {{ border-color: var(--gold); }}

/* Ending Curtain */
.ending-curtain {{
  position: fixed; inset: 0; z-index: 35; display: none;
  background: radial-gradient(circle at center, rgba(20, 24, 38, 0.92), rgba(5, 7, 11, 0.98));
  align-items: center; justify-content: center; padding: 24px; text-align: center;
}}
.ending-curtain.open {{ display: flex; }}
.ending-box {{
  width: min(640px, 100%); padding: 34px 28px; border-radius: 18px;
  max-height: 100%; overflow-y: auto;
  border: 1px solid var(--border-strong); background: rgba(10,14,24,0.92);
  box-shadow: 0 30px 90px rgba(0,0,0,0.85);
}}
.ending-tier {{
  display: inline-block; padding: 4px 14px; border-radius: 999px; font-size: 12px;
  letter-spacing: 0.2em; border: 1px solid var(--gold); color: var(--gold); margin-bottom: 14px;
}}
.ending-title {{ font-family: var(--serif); font-size: clamp(22px, 6vw, 30px); text-wrap: balance; color: var(--text); margin-bottom: 14px; }}
.ending-epilogue {{ font-family: var(--serif); font-size: 15.5px; line-height: 1.9; color: #ddd6c9; margin-bottom: 20px; }}
.ending-actions {{ display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; margin-top: 18px; }}

@media (max-width: 720px) {{
  .portraits {{ padding: 0 12px 26vh; }}
  .portrait-slot {{ width: 38vw; }}
  .dialogue-wrap {{ padding: 0 10px 12px; }}
  .dialogue-box {{ padding: 14px 16px; min-height: 136px; }}
}}
@media (max-width: 720px), (max-height: 680px) {{
  .choices-panel:not(.hidden) + .dialogue-box .dialogue-text {{ min-height: 0; max-height: 24vh; }}
}}
</style>
</head>
<body>
<div class="stage" id="stage">
  <div class="bg-layer active" id="bg-a"></div>
  <div class="bg-layer" id="bg-b"></div>
  <canvas id="rain-canvas"></canvas>
  <div class="vignette"></div>

  <div class="portraits">
    <div class="portrait-slot" id="portrait-left"><img alt="" id="portrait-left-img"><span class="portrait-tag" id="portrait-left-name"></span></div>
    <div class="portrait-slot" id="portrait-right"><img alt="" id="portrait-right-img"><span class="portrait-tag" id="portrait-right-name"></span></div>
  </div>

  <header class="hud-top">
    <div class="brand-block">
      <div class="brand-title" id="hud-work-title">{page_title}</div>
      <div class="brand-sub" id="hud-chapter-sub">{work_subtitle} · {work_author}</div>
    </div>
    <div class="hud-actions">
      <button class="hud-btn" id="btn-audio" type="button">雨夜氛围音：关</button>
      <button class="hud-btn" id="btn-speed" type="button">语速：中</button>
      <button class="hud-btn" id="btn-auto" type="button">自动播放</button>
      <button class="hud-btn" id="btn-dossier" type="button">羁绊与线索</button>
      <button class="hud-btn" id="btn-worldline" type="button">世界线进度</button>
      <button class="hud-btn" id="btn-saves" type="button">S/L 存档</button>
      <button class="hud-btn" id="btn-hide" type="button">观景 (H)</button>
    </div>
  </header>

  <div class="toast-stack" id="toast-stack"></div>

  <div class="title-card" id="title-card">
    <div class="title-card-eyebrow" id="tc-eyebrow">CHAPTER</div>
    <div class="title-card-main" id="tc-title">{page_title}</div>
    <div class="title-card-sub" id="tc-sub">{work_subtitle}</div>
  </div>

  <section class="dialogue-wrap">
    <div class="choices-panel hidden" id="choices-panel"></div>
    <div class="dialogue-box" id="dialogue-box">
      <div class="dialogue-header">
        <div class="speaker-badge" id="speaker-name">旁白</div>
        <div class="dialogue-meta">
          <span id="line-counter">1 / 1</span>
          <span id="clue-counter">线索 0</span>
          <button class="hud-btn" id="btn-skip-end" type="button">快进至抉择</button>
        </div>
      </div>
      <div class="dialogue-text" id="dialogue-text"></div>
      <div class="dialogue-footer">
        <span id="node-branch-label">离线互动影游</span>
        <span class="advance-hint" id="advance-hint">点击或按 Space 继续 ▸</span>
      </div>
    </div>
  </section>
</div>

<button class="ui-restore-pill" id="btn-restore-ui" type="button">恢复界面 (H)</button>

<div class="modal-backdrop" id="modal-backdrop">
  <div class="modal-card">
    <div class="modal-head">
      <h2 id="modal-title">档案</h2>
      <button class="hud-btn" id="modal-close" type="button">关闭</button>
    </div>
    <div id="modal-body"></div>
  </div>
</div>

<div class="ending-curtain" id="ending-curtain">
  <div class="ending-box">
    <div class="ending-tier" id="ending-tier">ENDING</div>
    <h2 class="ending-title" id="ending-title">终章</h2>
    <img id="ending-art" hidden alt="" style="width:100%;max-height:36vh;object-fit:contain;border-radius:12px;margin-bottom:12px;">
    <p class="ending-epilogue" id="ending-epilogue"></p>
    <div class="stats-grid" id="ending-stats"></div>
    <div class="ending-actions">
      <button class="hud-btn active" id="ending-continue" type="button" hidden>续读全本</button>
      <button class="hud-btn" id="ending-choose" type="button" hidden>回到上一处抉择</button>
      <button class="hud-btn active" id="ending-rewind" type="button">回溯世界线探索其他结局</button>
      <button class="hud-btn" id="ending-replay" type="button">从头重玩</button>
      <button class="hud-btn" id="ending-close" type="button">留在当前画面</button>
    </div>
  </div>
</div>

<script id="theater-data" type="application/json">{embedded_json}</script>
<script>{atmosphere}</script>
<script>
(function () {{
  "use strict";
  const payload = JSON.parse(document.getElementById("theater-data").textContent || "{{}}");
  const WORK = payload.work || {{}};
  const TREE = WORK.tree || {{ nodes: {{}} }};
  const ASSETS = payload.assets || {{}};
  const NODES = TREE.nodes || {{}};
  const ANCHORS = (TREE.visual_bible && TREE.visual_bible.character_anchors) || [];
  const SAVE_KEY = "taijian_offline_theater_" + (WORK.work_id || "story");
  const SPEEDS = [
    {{ label: "慢", ms: 44 }},
    {{ label: "中", ms: 24 }},
    {{ label: "快", ms: 10 }},
    {{ label: "瞬", ms: 0 }}
  ];

  const state = {{
    nodeId: TREE.root_node_id || Object.keys(NODES)[0] || "",
    lineIndex: 0,
    lines: [],
    typing: false,
    typeTimer: null,
    autoTimer: null,
    autoPlay: false,
    speedIdx: 1,
    activeBg: "a",
    visitedNodes: new Set(),
    unlockedEndings: new Set(),
    collectedClues: new Set(),
    fateFlags: new Set(),
    memorySaves: {{ auto: null, slots: [null, null, null] }}
  }};

  function applyOfflineFlags(grants, clears) {{
    (clears || []).forEach(id => {{ if (id) state.fateFlags.delete(id); }});
    (grants || []).forEach(id => {{ if (id) state.fateFlags.add(id); }});
  }}

  function resolveOfflineEnding(node) {{
    if (!node || !node.ending) return null;
    const variants = node.ending_variants || [];
    for (const v of variants) {{
      if (!v) continue;
      const activeCount = v.counted_flags?.length ? v.counted_flags.filter(f => state.fateFlags.has(f)).length : state.fateFlags.size;
      const reqOk = !(v.required_flags || []).length || v.required_flags.every(f => state.fateFlags.has(f));
      const anyOk = !(v.any_flags || []).length || v.any_flags.some(f => state.fateFlags.has(f));
      const minOk = !Number(v.min_flags || 0) || activeCount >= Number(v.min_flags || 0);
      if (reqOk && anyOk && minOk) return v;
    }}
    return node.ending;
  }}

  // Safe localStorage wrapper (handles file:// restrictions)
  function readStore() {{
    try {{
      const raw = window.localStorage.getItem(SAVE_KEY);
      if (raw) {{
        const parsed = JSON.parse(raw);
        if (parsed && typeof parsed === "object") return parsed;
      }}
    }} catch (_err) {{}}
    return state.memorySaves;
  }}
  function writeStore(data) {{
    state.memorySaves = data;
    try {{
      window.localStorage.setItem(SAVE_KEY, JSON.stringify(data));
    }} catch (_err) {{}}
  }}

  function resolveAsset(url) {{
    if (!url) return "";
    return ASSETS[url] || "";
  }}

  function showToast(msg) {{
    const stack = document.getElementById("toast-stack");
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => {{ el.style.opacity = "0"; el.style.transition = "opacity 0.4s"; }}, 3400);
    setTimeout(() => {{ el.remove(); }}, 3900);
  }}

  // Web Audio procedural rain ambience (100% offline)
  const audioEngine = {{
    ctx: null,
    gain: null,
    running: false,
    score: new Audio(),
    updateScore() {{
      const url = NODES[state.nodeId]?.media?.music_url;
      const src = resolveAsset(url);
      if (!src) {{
        this.score.pause();
        return;
      }}
      if (this.score.dataset.track !== url) {{
        this.score.src = src;
        this.score.dataset.track = url;
        this.score.volume = 0.27;
        this.score.loop = true;
      }}
      if (this.running) this.score.play().catch(() => {{}});
    }},
    toggle() {{
      if (this.running) {{
        this.stop();
      }} else {{
        this.start();
      }}
      const btn = document.getElementById("btn-audio");
      btn.textContent = (NODES[state.nodeId]?.media?.music_url ? "配乐" : "雨夜氛围音") + (this.running ? "：开" : "：关");
      btn.classList.toggle("active", this.running);
    }},
    start() {{
      if (NODES[state.nodeId]?.media?.music_url) {{
        this.running = true;
        this.updateScore();
        return;
      }}
      try {{
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) {{ showToast("当前浏览器不支持 Web Audio 氛围音"); return; }}
        if (!this.ctx) {{
          this.ctx = new AudioCtx();
          const bufLen = this.ctx.sampleRate * 2;
          const buffer = this.ctx.createBuffer(1, bufLen, this.ctx.sampleRate);
          const data = buffer.getChannelData(0);
          let lastOut = 0.0;
          for (let i = 0; i < bufLen; i++) {{
            const white = Math.random() * 2 - 1;
            data[i] = (lastOut + 0.04 * white) / 1.04;
            lastOut = data[i];
            data[i] *= 2.4;
          }}
          const noise = this.ctx.createBufferSource();
          noise.buffer = buffer;
          noise.loop = true;

          const filter = this.ctx.createBiquadFilter();
          filter.type = "bandpass";
          filter.frequency.value = 680;
          filter.Q.value = 0.65;

          const drone = this.ctx.createOscillator();
          drone.type = "sine";
          drone.frequency.value = 110;
          const droneGain = this.ctx.createGain();
          droneGain.gain.value = 0.03;

          this.gain = this.ctx.createGain();
          this.gain.gain.value = 0.001;

          noise.connect(filter);
          filter.connect(this.gain);
          drone.connect(droneGain);
          droneGain.connect(this.gain);
          this.gain.connect(this.ctx.destination);
          noise.start();
          drone.start();
        }}
        if (this.ctx.state === "suspended") this.ctx.resume();
        this.gain.gain.setTargetAtTime(0.14, this.ctx.currentTime, 0.35);
        this.running = true;
      }} catch (_err) {{
        showToast("无法启动雨夜氛围音");
      }}
    }},
    stop() {{
      this.score.pause();
      if (this.ctx && this.gain) {{
        this.gain.gain.setTargetAtTime(0.0001, this.ctx.currentTime, 0.25);
      }}
      this.running = false;
    }}
  }};

  // Ambient rain canvas
  (function initRain() {{
    if (window.honglouAtmosphere) return;
    const canvas = document.getElementById("rain-canvas");
    const ctx = canvas.getContext("2d");
    let w = 0, h = 0;
    const drops = Array.from({{ length: 72 }}, () => ({{
      x: Math.random(), y: Math.random(), len: 10 + Math.random() * 18, spd: 5 + Math.random() * 7
    }}));
    function resize() {{
      w = canvas.width = window.innerWidth;
      h = canvas.height = window.innerHeight;
    }}
    window.addEventListener("resize", resize);
    resize();
    function tick() {{
      ctx.clearRect(0, 0, w, h);
      ctx.strokeStyle = "rgba(210, 224, 245, 0.28)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      for (const d of drops) {{
        const x = d.x * w;
        const y = d.y * h;
        ctx.moveTo(x, y);
        ctx.lineTo(x - 2, y + d.len);
        d.y += d.spd / Math.max(400, h);
        if (d.y > 1.05) {{ d.y = -0.05; d.x = Math.random(); }}
      }}
      ctx.stroke();
      window.requestAnimationFrame(tick);
    }}
    tick();
  }})();

  function splitParagraphs(text) {{
    const paras = String(text || "")
      .split(/\\r?\\n+/)
      .map(s => s.trim().replace(/^#{{1,6}}\\s+/, ""))
      .filter(Boolean);
    if (!paras.length) return [];
    const totalChars = paras.reduce((sum, p) => sum + p.length, 0);
    if (totalChars <= 560) return [paras.join("\\n\\n")];
    const pages = [];
    let start = 0;
    while (start < paras.length) {{
      let end = start;
      let chars = paras[start].length;
      while (end + 1 < paras.length) {{
        const nextLen = paras[end + 1].length;
        const nextCount = end - start + 2;
        if (chars >= 360 && (chars + nextLen > 500 || nextCount > 10)) break;
        if (chars + nextLen > 580 && end > start) break;
        end += 1;
        chars += nextLen;
      }}
      if (end + 1 < paras.length) {{
        let remaining = 0;
        for (let i = end + 1; i < paras.length; i += 1) remaining += paras[i].length;
        if (remaining <= 150 && chars + remaining <= 680) {{
          end = paras.length - 1;
        }}
      }}
      pages.push(paras.slice(start, end + 1).join("\\n\\n"));
      start = end + 1;
    }}
    return pages;
  }}

  const CHAR_ALIAS_MAP = {{
    "贾宝玉": ["贾宝玉", "宝玉", "宝二爷"],
    "林黛玉": ["林黛玉", "黛玉", "林姑娘", "林妹妹"],
    "薛宝钗": ["薛宝钗", "宝钗", "宝姑娘", "宝姐姐"],
    "王熙凤": ["王熙凤", "凤姐", "凤姐儿", "熙凤", "凤奶奶", "凤丫头"],
    "贾探春": ["贾探春", "探春", "三姑娘"],
    "贾迎春": ["贾迎春", "迎春", "二姑娘"],
    "贾母": ["贾母", "老太太", "老祖宗"],
    "贾元春": ["贾元春", "元春", "元妃", "大姐姐"],
    "贾惜春": ["贾惜春", "惜春", "四姑娘"],
    "贾巧姐": ["贾巧姐", "巧姐", "巧儿"],
    "贾环": ["贾环", "环儿", "环三爷"],
    "贾琏": ["贾琏", "琏二爷"],
    "史湘云": ["史湘云", "湘云", "云妹妹", "云丫头"],
    "王夫人": ["王夫人", "二太太"],
    "王嬷嬷": ["王嬷嬷"],
    "刘姥姥": ["刘姥姥", "姥姥"],
    "香菱": ["香菱", "英莲", "甄英莲"]
  }};

  function getCharAliases(name) {{
    if (!name) return [];
    const list = [name];
    const preset = CHAR_ALIAS_MAP[name];
    if (preset) {{
      for (const a of preset) {{
        if (list.indexOf(a) === -1) list.push(a);
      }}
    }} else if (/^[\\u4e00-\\u9fff]{{3}}$/.test(name)) {{
      list.push(name.slice(1));
    }}
    return list;
  }}

  function detectSpeaker(line) {{
    let bestName = null;
    let bestIdx = -1;
    for (const anchor of ANCHORS) {{
      if (!anchor || !anchor.name) continue;
      for (const alias of getCharAliases(anchor.name)) {{
        const idx = line.indexOf(alias);
        if (idx !== -1 && (bestIdx === -1 || idx < bestIdx)) {{
          bestIdx = idx;
          bestName = anchor.name;
        }}
      }}
    }}
    return bestName || "旁白";
  }}

  function setBackground(dataUri) {{
    const nextKey = state.activeBg === "a" ? "b" : "a";
    const nextEl = document.getElementById("bg-" + nextKey);
    const prevEl = document.getElementById("bg-" + state.activeBg);
    if (dataUri) {{
      nextEl.style.backgroundImage = "url('" + dataUri + "')";
    }} else {{
      nextEl.style.backgroundImage = "radial-gradient(circle at 50% 35%, #1d283f 0%, #0a0f1c 62%, #05070b 100%)";
    }}
    nextEl.classList.add("active");
    prevEl.classList.remove("active");
    state.activeBg = nextKey;
  }}

  function updatePortraits(speaker, node, line) {{
    const leftSlot = document.getElementById("portrait-left");
    const rightSlot = document.getElementById("portrait-right");
    const withPortrait = ANCHORS.filter(a => a && resolveAsset(a.portrait_url));
    let leftAnchor = withPortrait[0] || null;
    let rightAnchor = withPortrait.find(a => a !== leftAnchor && a.name === speaker) || withPortrait[1] || null;
    if (WORK.work_id === "honglou_dream") {{
      const mainCast = node.beats?.[0]?.focus_characters || [];
      const mentioned = withPortrait.filter(a => getCharAliases(a.name).some(alias => line.includes(alias)));
      const focus = new Set([...(node.grants_flags?.length ? mainCast : []), speaker, ...mentioned.map(a => a.name), ...mainCast]);
      [leftAnchor, rightAnchor] = Array.from(focus).map(name => withPortrait.find(a => a.name === name)).filter(Boolean);
    }}

    function bind(slot, imgId, tagId, anchor) {{
      if (!anchor) {{
        slot.classList.remove("visible", "speaking");
        return;
      }}
      const uri = resolveAsset(node.portrait_overrides?.[anchor.name] || anchor.portrait_url);
      if (!uri) {{ slot.classList.remove("visible", "speaking"); return; }}
      document.getElementById(imgId).src = uri;
      document.getElementById(tagId).textContent = anchor.name;
      slot.classList.add("visible");
      slot.classList.toggle("speaking", speaker === anchor.name);
    }}
    bind(leftSlot, "portrait-left-img", "portrait-left-name", leftAnchor);
    bind(rightSlot, "portrait-right-img", "portrait-right-name", rightAnchor);
  }}

  function updateBeatBackground(node, lineIdx) {{
    const beats = node.beats || [];
    let chosenUrl = (node.media && node.media.image_url) || WORK.cover_url || "";
    for (const beat of beats) {{
      if (lineIdx >= (beat.start_paragraph || 0) && lineIdx <= (beat.end_paragraph || 999)) {{
        if (beat.media && beat.media.image_url) {{
          chosenUrl = beat.media.image_url;
        }}
      }}
    }}
    setBackground(resolveAsset(chosenUrl));
  }}

  function showTitleCard(node) {{
    const tc = document.getElementById("title-card");
    document.getElementById("tc-eyebrow").textContent = node.chapter_subtitle || ("第 " + (node.chapter_number || 1) + " 章");
    document.getElementById("tc-title").textContent = node.title || WORK.title || "";
    document.getElementById("tc-sub").textContent = node.summary || "";
    tc.classList.add("show");
    clearTimeout(tc._hideTimer);
    tc._hideTimer = setTimeout(() => tc.classList.remove("show"), 1650);
  }}

  function getReadyOfflineChoices(node) {{
    return (node.choices || [])
      .map(choice => {{
        const targetId = (choice.child_node_ids || []).find(id => Boolean(NODES[id]));
        const missing = (choice.required_clue_ids || []).filter(id => !state.collectedClues.has(id));
        return {{ choice, targetId, locked: missing.length > 0 }};
      }})
      .filter(item => Boolean(item.targetId));
  }}

  function renderChoices(node) {{
    const panel = document.getElementById("choices-panel");
    panel.innerHTML = "";
    const ready = getReadyOfflineChoices(node);
    if (!ready.length) {{
      panel.classList.add("hidden");
      return;
    }}
    for (const item of ready) {{
      const {{ choice, targetId, locked }} = item;

      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "choice-card" + (choice.is_secret ? " secret" : "") + (locked ? " locked" : "");
      btn.innerHTML =
        '<div class="choice-head">' +
          '<span class="choice-tone"></span>' +
          '<span class="choice-meta"></span>' +
        '</div>' +
        '<div class="choice-title"></div>' +
        '<div class="choice-hook"></div>';
      btn.querySelector(".choice-tone").textContent = choice.tone_tag || "剧情抉择";
      btn.querySelector(".choice-meta").textContent = locked
        ? "🔒 需收集关键线索解锁"
        : "可直接进入 ▸";
      btn.querySelector(".choice-title").textContent = choice.title || "";
      btn.querySelector(".choice-hook").textContent = choice.hook_excerpt || "";

      btn.addEventListener("click", (ev) => {{
        ev.stopPropagation();
        if (locked) {{
          showToast("线索不足：请先在其他支线搜集关键铁证以解锁此选项。");
          return;
        }}
        applyOfflineFlags(choice.grants_flags, choice.clears_flags);
        enterNode(targetId, 0, true);
      }});
      panel.appendChild(btn);
    }}
    panel.classList.remove("hidden");
  }}

  function countEndings() {{
    const endingCodes = new Set();
    Object.values(NODES).forEach(n => {{
      if (!n) return;
      if (n.ending) endingCodes.add(n.ending.ending_code || n.node_id);
      (n.ending_variants || []).forEach(v => {{ if (v && v.ending_code) endingCodes.add(v.ending_code); }});
    }});
    return endingCodes.size;
  }}

  function renderEndingCurtain(node) {{
    const eff = resolveOfflineEnding(node);
    if (!eff) return;
    state.unlockedEndings.add(eff.ending_code || node.node_id);
    autoSave();
    const totalNodes = Object.keys(NODES).length;
    const totalEndings = countEndings();
    const entry = Object.values(NODES).find(n => n.converges_to_node_id && n.chapter_number === node.chapter_number);
    const resume = document.getElementById("ending-continue");
    const choose = document.getElementById("ending-choose");
    resume.hidden = choose.hidden = !entry;
    if (entry) {{
      resume.textContent = "续读全本第 " + (node.chapter_number + 1) + " 回";
      resume.onclick = () => enterNode(entry.converges_to_node_id, 0, true);
      choose.onclick = () => enterNode(node.parent_id, Number.MAX_SAFE_INTEGER, false);
    }}
    const allClues = new Set();
    Object.values(NODES).forEach(n => (n.clues || []).forEach(c => allClues.add(c.clue_id)));

    document.getElementById("ending-tier").textContent = eff.image_url ? node.chapter_subtitle : eff.ending_code || String(eff.tier || "ENDING").toUpperCase();
    document.getElementById("ending-title").textContent = eff.title || node.title;
    const artwork = document.getElementById("ending-art");
    const artSrc = resolveAsset(eff.image_url);
    artwork.hidden = !artSrc;
    if (artSrc) {{
      artwork.src = artSrc;
      artwork.alt = eff.title;
    }}
    document.getElementById("ending-epilogue").textContent = eff.epilogue || node.summary || "";
    document.getElementById("ending-stats").innerHTML =
      '<div class="stat-box"><div class="stat-num">' + state.visitedNodes.size + '/' + totalNodes + '</div><div class="stat-cap">已探索节点</div></div>' +
      '<div class="stat-box"><div class="stat-num">' + state.unlockedEndings.size + '/' + Math.max(1, totalEndings) + '</div><div class="stat-cap">已解锁结局</div></div>' +
      '<div class="stat-box"><div class="stat-num">' + state.collectedClues.size + '/' + allClues.size + '</div><div class="stat-cap">已收集线索</div></div>';
    document.getElementById("ending-curtain").classList.add("open");
  }}

  function finishTyping(fullText) {{
    clearInterval(state.typeTimer);
    state.typing = false;
    document.getElementById("dialogue-text").textContent = fullText;
    const node = NODES[state.nodeId];
    const atLast = state.lineIndex >= state.lines.length - 1;
    if (atLast && node) {{
      const ready = getReadyOfflineChoices(node);
      if (node.ending) {{
        document.getElementById("advance-hint").textContent = "抵达终章 · 点击查看结局谢幕 ✦";
      }} else if (ready.length === 1 && !ready[0].locked) {{
        const nextNode = NODES[ready[0].targetId];
        document.getElementById("advance-hint").textContent = "点击进入下一章：" + (nextNode?.title || "下一幕") + " ▸";
      }} else if (ready.length > 1) {{
        document.getElementById("advance-hint").textContent = "请在上方做出你的抉择";
        renderChoices(node);
      }}
    }} else {{
      document.getElementById("advance-hint").textContent = "点击或按 Space 继续 ▸";
      if (state.autoPlay) {{
        clearTimeout(state.autoTimer);
        state.autoTimer = setTimeout(() => advanceLine(), 1500);
      }}
    }}
  }}

  function renderLine() {{
    const node = NODES[state.nodeId];
    if (!node) return;
    const line = state.lines[state.lineIndex] || node.summary || "";
    const speaker = detectSpeaker(line);
    document.getElementById("speaker-name").textContent = speaker;
    document.getElementById("line-counter").textContent = (state.lineIndex + 1) + " / " + Math.max(1, state.lines.length);
    document.getElementById("clue-counter").textContent = "线索 " + state.collectedClues.size;
    document.getElementById("node-branch-label").textContent = node.branch_label || node.chapter_subtitle || "互动影游";
    document.getElementById("choices-panel").classList.add("hidden");
    updatePortraits(speaker, node, line);
    updateBeatBackground(node, state.lineIndex);

    clearInterval(state.typeTimer);
    clearTimeout(state.autoTimer);
    const speedMs = SPEEDS[state.speedIdx].ms;
    const textEl = document.getElementById("dialogue-text");
    textEl.scrollTop = 0;
    if (speedMs <= 0 || line.length > 140) {{
      finishTyping(line);
      return;
    }}
    state.typing = true;
    let cursor = 0;
    textEl.textContent = "";
    state.typeTimer = setInterval(() => {{
      cursor += 1;
      textEl.textContent = line.slice(0, cursor);
      if (cursor >= line.length) {{
        finishTyping(line);
      }}
    }}, speedMs);
  }}

  function advanceLine() {{
    const node = NODES[state.nodeId];
    if (!node) return;
    const line = state.lines[state.lineIndex] || "";
    if (state.typing) {{
      finishTyping(line);
      return;
    }}
    if (state.lineIndex < state.lines.length - 1) {{
      state.lineIndex += 1;
      autoSave();
      renderLine();
      return;
    }}
    if (node.ending) {{
      renderEndingCurtain(node);
    }} else {{
      const ready = getReadyOfflineChoices(node);
      if (ready.length === 1 && !ready[0].locked) {{
        applyOfflineFlags(ready[0].choice.grants_flags, ready[0].choice.clears_flags);
        enterNode(ready[0].targetId, 0, true);
      }} else if (ready.length > 0) {{
        renderChoices(node);
      }}
    }}
  }}

  function enterNode(nodeId, lineIndex, showCard) {{
    const node = NODES[nodeId];
    if (!node) return;
    state.nodeId = nodeId;
    state.visitedNodes.add(nodeId);
    applyOfflineFlags(node.grants_flags, []);
    const newlyFound = [];
    (node.clues || []).forEach(c => {{
      if (c && c.clue_id && !state.collectedClues.has(c.clue_id)) {{
        state.collectedClues.add(c.clue_id);
        newlyFound.push(c.name);
      }}
    }});
    const effEnding = resolveOfflineEnding(node);
    window.honglouAtmosphere?.(document.getElementById("rain-canvas"), effEnding ? {{ ...node, ending: effEnding }} : node);
    if (audioEngine.running) audioEngine.updateScore();
    else if (node.media?.music_url) document.getElementById("btn-audio").textContent = "配乐：关";
    if (effEnding) {{
      state.unlockedEndings.add(effEnding.ending_code || nodeId);
    }}
    const echoes = (node.butterfly_echoes || []).filter(e => state.fateFlags.has(e.flag_id));
    state.lines = splitParagraphs([...echoes.map(e => "✦ " + e.title + "　" + e.note), node.text].join("\\n\\n"));
    document.getElementById("btn-skip-end").hidden = Boolean(node.ending) || state.lines.length <= 1;
    if (!state.lines.length) state.lines = [node.summary || node.title || ""];
    state.lineIndex = Math.max(0, Math.min(lineIndex || 0, state.lines.length - 1));

    document.getElementById("hud-chapter-sub").textContent = (node.chapter_subtitle || ("第 " + node.chapter_number + " 章")) + " · " + node.title;
    document.getElementById("ending-curtain").classList.remove("open");

    if (showCard) {{
      showTitleCard(node);
      (node.consequence_notices || []).slice(0, 2).forEach(notice => showToast(notice));
      if (newlyFound.length) {{
        showToast("获得新线索：" + newlyFound.join("、"));
      }}
    }}
    autoSave();
    renderLine();
  }}

  function snapshotState() {{
    const node = NODES[state.nodeId] || {{}};
    return {{
      nodeId: state.nodeId,
      lineIndex: state.lineIndex,
      nodeTitle: node.title || "",
      visitedNodes: Array.from(state.visitedNodes),
      unlockedEndings: Array.from(state.unlockedEndings),
      collectedClues: Array.from(state.collectedClues),
      fateFlags: Array.from(state.fateFlags),
      savedAt: new Date().toLocaleString("zh-CN")
    }};
  }}

  function restoreSnapshot(snap) {{
    if (!snap || !NODES[snap.nodeId]) return;
    state.visitedNodes = new Set(snap.visitedNodes || [snap.nodeId]);
    state.unlockedEndings = new Set(snap.unlockedEndings || []);
    state.collectedClues = new Set(snap.collectedClues || []);
    state.fateFlags = new Set(snap.fateFlags || []);
    enterNode(snap.nodeId, snap.lineIndex || 0, false);
  }}

  function autoSave() {{
    const store = readStore();
    store.auto = snapshotState();
    if (!Array.isArray(store.slots)) store.slots = [null, null, null];
    writeStore(store);
  }}

  function openModal(title, renderFn) {{
    document.getElementById("modal-title").textContent = title;
    const body = document.getElementById("modal-body");
    body.innerHTML = "";
    renderFn(body);
    document.getElementById("modal-backdrop").classList.add("open");
  }}
  function closeModal() {{
    document.getElementById("modal-backdrop").classList.remove("open");
  }}

  function openDossierModal() {{
    const node = NODES[state.nodeId] || {{}};
    openModal("人物羁绊与线索档案", (body) => {{
      if (TREE.fate_flags?.length) {{
        const fate = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = "查看因果与选路提示（含剧透）";
        fate.appendChild(summary);
        for (const flag of TREE.fate_flags) {{
          const row = document.createElement("div");
          row.className = "clue-item";
          const mark = state.fateFlags.has(flag.flag_id) ? "✓" : "○";
          row.textContent = mark + " 第 " + flag.source_chapter + " 回 · " + flag.label + "　" + flag.summary;
          fate.appendChild(row);
        }}
        body.appendChild(fate);
      }}
      const relLabel = document.createElement("div");
      relLabel.className = "section-label";
      relLabel.textContent = "人物羁绊状态";
      body.appendChild(relLabel);
      const rels = node.relationships || [];
      if (!rels.length) {{
        const p = document.createElement("p");
        p.style.color = "#a6aab7";
        p.textContent = "暂无人物羁绊记录。";
        body.appendChild(p);
      }}
      rels.forEach(r => {{
        const card = document.createElement("div");
        card.className = "rel-item";
        const trustPct = Math.round(((Number(r.trust || 0) + 5) / 10) * 100);
        const tensionPct = Math.round((Number(r.tension || 0) / 10) * 100);
        card.innerHTML =
          '<div style="display:flex;justify-content:space-between;gap:8px;"><strong></strong><span style="color:#dda872;font-size:12px;"></span></div>' +
          '<div style="font-size:12.5px;color:#a6aab7;margin-top:4px;"></div>' +
          '<div class="bar-row"><span>信任 ' + r.trust + '</span><div class="bar-track"><div class="bar-fill" style="width:' + trustPct + '%"></div></div></div>' +
          '<div class="bar-row"><span>张力 ' + r.tension + '</span><div class="bar-track"><div class="bar-fill" style="width:' + tensionPct + '%"></div></div></div>';
        card.querySelector("strong").textContent = r.character_name + (r.role_tag ? " · " + r.role_tag : "");
        card.querySelector("span").textContent = r.mood || "";
        card.children[1].textContent = r.note || "";
        body.appendChild(card);
      }});

      const clueLabel = document.createElement("div");
      clueLabel.className = "section-label";
      clueLabel.textContent = "已收集线索档案";
      body.appendChild(clueLabel);
      const allClueMap = new Map();
      Object.values(NODES).forEach(n => (n.clues || []).forEach(c => {{
        if (c && c.clue_id && !allClueMap.has(c.clue_id)) allClueMap.set(c.clue_id, c);
      }}));
      if (!allClueMap.size) {{
        const p = document.createElement("p");
        p.style.color = "#a6aab7";
        p.textContent = "本作品暂无线索条目。";
        body.appendChild(p);
      }}
      allClueMap.forEach((clue, id) => {{
        const owned = state.collectedClues.has(id);
        const item = document.createElement("div");
        item.className = "clue-item";
        item.style.opacity = owned ? "1" : "0.48";
        item.innerHTML = '<div style="display:flex;justify-content:space-between;"><strong></strong><span style="color:#dda872;font-size:12px;"></span></div><div style="font-size:12.5px;color:#b8bcc8;margin-top:4px;"></div>';
        item.querySelector("strong").textContent = owned ? clue.name : "？？？ (尚未发现)";
        item.querySelector("span").textContent = owned ? (clue.category || "线索") : "未解锁";
        item.children[1].textContent = owned ? (clue.summary || "") : "探索其他世界线分支以获取此线索。";
        body.appendChild(item);
      }});
    }});
  }}

  function openWorldlineModal() {{
    openModal("世界线进度与节点回溯", (body) => {{
      const allNodes = Object.values(NODES);
      const totalEndings = countEndings();
      const pct = Math.round((state.visitedNodes.size / Math.max(1, allNodes.length)) * 100);
      const grid = document.createElement("div");
      grid.className = "stats-grid";
      grid.innerHTML =
        '<div class="stat-box"><div class="stat-num">' + pct + '%</div><div class="stat-cap">世界线探索率</div></div>' +
        '<div class="stat-box"><div class="stat-num">' + state.visitedNodes.size + '/' + allNodes.length + '</div><div class="stat-cap">已抵达幕数</div></div>' +
        '<div class="stat-box"><div class="stat-num">' + state.unlockedEndings.size + '/' + totalEndings + '</div><div class="stat-cap">已解锁结局</div></div>';
      body.appendChild(grid);

      const label = document.createElement("div");
      label.className = "section-label";
      label.textContent = "点击任意节点瞬间回溯";
      body.appendChild(label);

      allNodes.sort((a, b) => a.chapter_number - b.chapter_number ||
        Number(Boolean(a.grants_flags?.length)) - Number(Boolean(b.grants_flags?.length)));
      allNodes.forEach(n => {{
        const visited = state.visitedNodes.has(n.node_id);
        const row = document.createElement("div");
        row.className = "node-jump-item" + (n.node_id === state.nodeId ? " current" : "");
        row.style.opacity = visited ? "1" : "0.52";
        row.innerHTML =
          '<div><strong></strong><div style="font-size:12px;color:#a6aab7;margin-top:2px;"></div></div>' +
          '<span style="font-size:12px;color:#dda872;"></span>';
        row.querySelector("strong").textContent = /^第.+回/.test(n.title) ? n.title : "第 " + (n.chapter_number || 1) + " " + (TREE.fate_flags?.length ? "回" : "章") + " · " + n.title;
        row.querySelector("strong + div").textContent = n.branch_label || n.chapter_subtitle || "";
        row.querySelector("span").textContent = n.node_id === state.nodeId ? "当前所在" : (visited ? "回溯到此 ▸" : "未探索");
        row.addEventListener("click", () => {{
          closeModal();
          enterNode(n.node_id, 0, true);
        }});
        body.appendChild(row);
      }});
    }});
  }}

  function openSavesModal() {{
    openModal("本地 S/L 存档槽位 (3 槽位)", (body) => {{
      const store = readStore();
      if (!Array.isArray(store.slots)) store.slots = [null, null, null];
      for (let idx = 0; idx < 3; idx++) {{
        const slot = store.slots[idx];
        const row = document.createElement("div");
        row.className = "save-slot";
        const info = document.createElement("div");
        info.innerHTML = '<strong>存档槽 ' + (idx + 1) + '</strong><div style="font-size:12px;color:#a6aab7;margin-top:3px;"></div>';
        info.querySelector("div").textContent = slot ? (slot.nodeTitle + " · " + slot.savedAt) : "空槽位";
        const btns = document.createElement("div");
        btns.style.display = "flex";
        btns.style.gap = "8px";

        const saveBtn = document.createElement("button");
        saveBtn.type = "button";
        saveBtn.className = "hud-btn active";
        saveBtn.textContent = "保存进度";
        saveBtn.addEventListener("click", () => {{
          const fresh = readStore();
          if (!Array.isArray(fresh.slots)) fresh.slots = [null, null, null];
          fresh.slots[idx] = snapshotState();
          writeStore(fresh);
          showToast("已保存到存档槽 " + (idx + 1));
          openSavesModal();
        }});

        const loadBtn = document.createElement("button");
        loadBtn.type = "button";
        loadBtn.className = "hud-btn";
        loadBtn.textContent = "读取";
        loadBtn.disabled = !slot;
        loadBtn.addEventListener("click", () => {{
          if (!slot) return;
          closeModal();
          restoreSnapshot(slot);
          showToast("已读取存档槽 " + (idx + 1));
        }});
        btns.appendChild(saveBtn);
        btns.appendChild(loadBtn);
        row.appendChild(info);
        row.appendChild(btns);
        body.appendChild(row);
      }}

      const resetBtn = document.createElement("button");
      resetBtn.type = "button";
      resetBtn.className = "hud-btn";
      resetBtn.style.marginTop = "12px";
      resetBtn.textContent = "清空当前旅途并从头重玩";
      resetBtn.addEventListener("click", () => {{
        state.visitedNodes = new Set();
        state.unlockedEndings = new Set();
        state.collectedClues = new Set();
        state.fateFlags.clear();
        closeModal();
        enterNode(TREE.root_node_id || Object.keys(NODES)[0], 0, true);
        showToast("已重新开始旅途");
      }});
      body.appendChild(resetBtn);
    }});
  }}

  // Wire controls
  document.getElementById("dialogue-box").addEventListener("click", () => advanceLine());
  document.getElementById("btn-skip-end").addEventListener("click", (e) => {{
    e.stopPropagation();
    state.lineIndex = state.lines.length - 1;
    autoSave();
    renderLine();
    if (state.typing) finishTyping(state.lines[state.lineIndex]);
  }});
  document.getElementById("title-card").addEventListener("click", (e) => e.currentTarget.classList.remove("show"));
  document.getElementById("btn-audio").addEventListener("click", () => audioEngine.toggle());
  document.getElementById("btn-speed").addEventListener("click", (e) => {{
    state.speedIdx = (state.speedIdx + 1) % SPEEDS.length;
    e.currentTarget.textContent = "语速：" + SPEEDS[state.speedIdx].label;
  }});
  document.getElementById("btn-auto").addEventListener("click", (e) => {{
    state.autoPlay = !state.autoPlay;
    e.currentTarget.classList.toggle("active", state.autoPlay);
    if (state.autoPlay && !state.typing) advanceLine();
  }});
  document.getElementById("btn-dossier").addEventListener("click", openDossierModal);
  document.getElementById("btn-worldline").addEventListener("click", openWorldlineModal);
  document.getElementById("btn-saves").addEventListener("click", openSavesModal);
  document.getElementById("btn-hide").addEventListener("click", () => document.body.classList.toggle("ui-hidden"));
  document.getElementById("btn-restore-ui").addEventListener("click", () => document.body.classList.remove("ui-hidden"));
  document.getElementById("modal-close").addEventListener("click", closeModal);
  document.getElementById("modal-backdrop").addEventListener("click", (e) => {{
    if (e.target.id === "modal-backdrop") closeModal();
  }});
  document.getElementById("ending-rewind").addEventListener("click", () => {{
    document.getElementById("ending-curtain").classList.remove("open");
    openWorldlineModal();
  }});
  document.getElementById("ending-replay").addEventListener("click", () => {{
    document.getElementById("ending-curtain").classList.remove("open");
    state.fateFlags.clear();
    enterNode(TREE.root_node_id || Object.keys(NODES)[0], 0, true);
  }});
  document.getElementById("ending-close").addEventListener("click", () => {{
    document.getElementById("ending-curtain").classList.remove("open");
  }});

  window.addEventListener("keydown", (ev) => {{
    if (ev.key === "Escape") {{
      closeModal();
      document.getElementById("ending-curtain").classList.remove("open");
      return;
    }}
    if (document.getElementById("modal-backdrop").classList.contains("open")) return;
    if (ev.key === "h" || ev.key === "H") {{
      document.body.classList.toggle("ui-hidden");
      return;
    }}
    if (ev.code === "Space" || ev.key === "Enter") {{
      ev.preventDefault();
      document.getElementById("title-card").classList.remove("show");
      advanceLine();
    }}
  }});

  // Boot from auto-save or root node
  const saved = readStore();
  if (saved && saved.auto && NODES[saved.auto.nodeId]) {{
    restoreSnapshot(saved.auto);
  }} else if (state.nodeId && NODES[state.nodeId]) {{
    enterNode(state.nodeId, 0, true);
  }}
}})();
</script>
</body>
</html>
"""
