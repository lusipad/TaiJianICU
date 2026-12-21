from __future__ import annotations

import base64
import html
import json
import mimetypes
from pathlib import Path
from typing import Callable

from core.models.published_work import ReaderWorkDetail
from core.models.story_tree import StoryBranchNode, StoryEdition
from pipeline.reader_catalog import is_safe_media_filename

MAX_INLINE_IMAGE_BYTES = int(1.2 * 1024 * 1024)  # 1.2 MB per image cap

_ASSET_MIME_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".ogg": "audio/ogg",
    ".webm": "video/webm",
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


def _encode_asset_data_uri(path: Path, *, limit: int = MAX_INLINE_IMAGE_BYTES) -> str | None:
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
        if size <= 0 or size > limit:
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
        _add(node.media.vertical_image_url)
        _add(node.media.music_url)
        editions: list[StoryBranchNode | StoryEdition] = [node, *node.editions]
        for edition in editions:
            for portrait in edition.portrait_overrides.values():
                _add(portrait)
            if edition.ending:
                _add(edition.ending.image_url)
            for beat in edition.beats:
                _add(beat.media.image_url)
                _add(beat.media.vertical_image_url)
        for ending in node.ending_variants:
            _add(ending.image_url)
        for choice in node.choices:
            _add(choice.preview_image_url)
    return urls


def _embed_honglou_film(static_dir: Path, assets: dict[str, str], *, focus: bool) -> dict[str, object]:
    def read(name: str) -> dict:
        return json.loads((static_dir / f"honglou-{name}.json").read_text(encoding="utf-8"))

    lines: dict[str, list[str]] = {}
    if focus:
        lines = read("focus")
    else:
        for script in sorted(static_dir.glob("honglou-film-*.json")):
            if script.name != "honglou-film-audio.json":
                lines.update(json.loads(script.read_text(encoding="utf-8")))
    audio = read("focus-audio" if focus else "film-audio")
    clips = {key: shots for key, shots in read("clips").items() if key in lines}
    prefix = "spot-" if focus else ""
    filenames = {f"hl-voice-{prefix}{key.replace('@', '-')}.ogg" for key in audio}
    filenames.update(f"hl-film-{cut[0]}.webm" for cuts in clips.values() for cut in cuts)
    filenames.update(f"hl-signal-{cue}.mp3" for cue in ("fork", "turn", "end"))
    # Only the built-in shot list can opt in to video. Manuscript URLs stay untrusted.
    for name in sorted(filenames):
        url = f"/static/theater/{name}"
        path = _resolve_asset_path(url, work_id="honglou_dream", static_dir=static_dir, media_resolver=None)
        if path is not None:
            limit = 16 * 1024 * 1024 if path.suffix == ".webm" else MAX_INLINE_IMAGE_BYTES
            src = _encode_asset_data_uri(path, limit=limit)
            if src:
                assets[url] = src
    return {"focus": focus, "lines": lines, "audio": audio, "clips": clips, "decisions": read("decisions")}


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
        shots = [node["media"]]
        for edition in [node, *node.get("editions", [])]:
            edition["portrait_overrides"] = {
                name: url for name, url in edition["portrait_overrides"].items() if url in asset_map
            }
            ending = edition.get("ending")
            if ending and ending.get("image_url") not in asset_map:
                ending["image_url"] = ""
            shots.extend(beat["media"] for beat in edition["beats"])
        for ending in node.get("ending_variants", []):
            if ending and ending.get("image_url") not in asset_map:
                ending["image_url"] = ""
        media = node.get("media") or {}
        if media.get("music_url") not in asset_map:
            media["music_url"] = ""
        for shot in shots:
            for key in ("image_url", "vertical_image_url"):
                if shot.get(key) not in asset_map:
                    shot[key] = ""
            shot["video_url"] = ""
        for choice in node.get("choices") or []:
            if choice.get("preview_image_url") not in asset_map:
                choice["preview_image_url"] = ""

    # Keep large, ASCII-only media outside the Chinese manuscript's JSON.
    # The browser can read a single shot without copying the whole archive.
    film = None
    if work.work_id == "honglou_dream" and "node_hl_interlude_81" in work.tree.nodes:
        film = _embed_honglou_film(static_dir, asset_map, focus=work.tree.tree_id == "honglou_focus")
    bundle = {"work": work_payload, "film": film, "assets": {url: f"art-{i}" for i, url in enumerate(asset_map)}}
    embedded_json = _safe_json_for_script(bundle)
    media_blocks = "\n".join(
        f'<script type="application/octet-stream" id="art-{i}">{uri}</script>'
        for i, uri in enumerate(asset_map.values())
    )
    safe_title = html.escape(work.title or "互动影游")
    safe_subtitle = html.escape(work.subtitle or "离线单文件互动影游")
    safe_author = html.escape(work.author_label or "TaiJianICU")

    return _HTML_TEMPLATE.format(
        page_title=safe_title,
        work_subtitle=safe_subtitle,
        work_author=safe_author,
        embedded_json=embedded_json,
        media_blocks=media_blocks,
        film_js=(static_dir / "honglou-film.js").read_text(encoding="utf-8") if film else "",
        film_css=(static_dir / "honglou-film.css").read_text(encoding="utf-8") if film else "",
        route=(static_dir / "story-route.js").read_text(encoding="utf-8")
        if any(n.editions for n in work.tree.nodes.values()) else "",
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
/* The illustration and the page occupy separate, stable regions. */
.stage {{
  --paper: #f7f3e9;
  --ink: #302b25;
  --quiet: #776d60;
  --rule: #dcd3c1;
  --accent: #963c27;
  --size: clamp(18px, 1.4vw, 23px);
  height: 100vh; height: 100dvh; display: grid;
  grid-template-columns: minmax(0, 43fr) minmax(0, 57fr);
  grid-template-rows: minmax(0, 1fr);
}}
button {{ font: inherit; color: inherit; cursor: pointer; }}
button:disabled {{ opacity: .42; cursor: default; }}
button:focus-visible, input:focus-visible {{ outline: 2px solid #c88739; outline-offset: 3px; }}
button svg {{ height: 19px; width: 19px; flex: none; fill: none; stroke: currentColor; stroke-width: 1.65; stroke-linecap: round; stroke-linejoin: round; }}
.artwork {{
  position: relative; isolation: isolate; overflow: hidden; background: #182925; container-type: size;
  display: flex; flex-direction: column; justify-content: space-between;
  padding: clamp(24px, 3vw, 60px); padding-top: clamp(18px, 2.1vw, 38px);
}}
.bg-layer, .vignette, #rain-canvas {{ position: absolute; inset: 0; pointer-events: none; }}
.bg-layer {{ z-index: -3; background: var(--scene, none) var(--focus, 50%) center / cover no-repeat; opacity: 0; transition: opacity .55s; }}
@container (max-aspect-ratio: 4/5) {{
  .bg-layer.has-vertical {{ background-image: var(--vertical); background-position: center 32%; }}
}}
.bg-layer.active {{ opacity: 1; }}
#rain-canvas {{ z-index: -2; width: 100%; height: 100%; opacity: .65; }}
.vignette {{
  z-index: -1;
  background: linear-gradient(to bottom, rgba(15,25,22,.48), transparent 19%),
    linear-gradient(to top, rgba(8,19,18,.86), rgba(10,23,22,.44) 25%, transparent 53%);
}}
.art-top, .cast-row, .portraits, .portrait-slot, .art-button, .hud-top, .hud-actions, .tool, .dialogue-footer, .page-button {{
  display: flex; align-items: center;
}}
.art-top, .cast-row, .hud-top, .dialogue-footer {{ justify-content: space-between; }}
.brand-title {{ font: clamp(15px, 1.45vw, 21px) var(--serif); letter-spacing: .1em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; text-shadow: 0 1px 5px #283128; }}
.art-button {{
  flex-shrink: 0; justify-content: center; gap: 7px; border: 1px solid #fff9e661; color: #fff9ed; background: #1a1e1966;
  border-radius: 30px; padding: 0 15px; min-height: 38px; font-size: 13px;
}}
.art-button:hover {{ background: #121b18b3; }}
.art-caption {{ text-shadow: 0 2px 14px #111a15a8; }}
.chapter-number {{ color: #ffe6b6; font: 17px var(--serif); letter-spacing: .18em; }}
.chapter-number::after {{ content: ""; display: inline-block; margin-left: 16px; width: 64px; border-top: 1px solid #ffe6b6a8; vertical-align: middle; }}
#hud-chapter-sub {{
  font: 500 clamp(26px, 2.55vw, 48px)/1.44 "STKaiti", "KaiTi", var(--serif); letter-spacing: .07em;
  color: #fffbee; margin: 14px 0 clamp(18px, 3.4vh, 44px); white-space: pre-line; text-wrap: balance;
}}
.portraits {{ flex-wrap: wrap; gap: 14px 24px; }}
.portrait-slot {{ display: none; gap: 9px; font: 16px var(--serif); color: #fff6e8; }}
.portrait-slot.visible {{ display: flex; }}
.portrait-slot img {{ width: clamp(42px, 3.5vw, 58px); aspect-ratio: 1; object-fit: cover; object-position: center 28%; border-radius: 50%; border: 1px solid #fcebc7aa; }}
.portrait-slot.speaking img {{ outline: 1px solid #ebc687; outline-offset: 3px; }}
.cast-row {{ gap: 10px; align-items: flex-end; }}
#btn-skip-end {{ white-space: nowrap; margin-left: auto; }}
[hidden] {{ display: none !important; }}

.dialogue-box {{
  background: linear-gradient(90deg,#5d462610,transparent 16px), var(--paper);
  color: var(--ink); display: grid; grid-template-rows: auto minmax(0, 1fr) auto;
  padding: 0 max(4vw, calc((100% - 42em) / 2));
  font-size: var(--size); min-width: 0; position: relative;
}}
.hud-top {{ min-height: clamp(62px, 9vh, 94px); border-bottom: 1px solid var(--rule); gap: 8px; }}
.hud-actions {{ gap: clamp(8px, 1.3vw, 24px); }}
.tool {{
  gap: 6px; font: 14px var(--sans); background: none; border: none; padding: 0 3px;
  min-height: 42px; color: #61594e; white-space: nowrap;
}}
.tool:hover, .tool.active {{ color: var(--accent); }}
.tool.active svg {{ stroke-width: 2.25; }}
#btn-settings {{ font: bold 19px Georgia, serif; min-width: 36px; justify-content: center; }}
#btn-settings small {{ font-size: 14px; }}
.read-settings {{
  position: absolute; right: 3vw; top: clamp(58px, 8.6vh, 90px); z-index: 6;
  background: var(--paper); color: var(--ink); padding: 16px 20px;
  border: 1px solid var(--rule); border-radius: 10px; box-shadow: 0 10px 40px #21170422;
  font: 14px var(--sans); max-width: 94vw;
}}
.size-controls {{ display: flex; align-items: center; gap: 14px; }}
.size-controls button, #btn-speed {{ border: 1px solid var(--rule); border-radius: 5px; min-width: 44px; height: 38px; background: transparent; }}
#btn-speed {{ margin-top: 12px; width: 100%; }}
.read-settings p {{ line-height: 1.8; font-size: 12px; margin-top: 10px; color: var(--quiet); }}
.dialogue-text {{
  font-family: var(--serif); line-height: 1.88; letter-spacing: .035em;
  overflow: hidden; min-height: 0; overflow-wrap: anywhere; text-align: justify; line-break: strict;
  user-select: text; touch-action: pan-y pinch-zoom; margin: clamp(16px, 3.7vh, 52px) 0 clamp(12px, 2.5vh, 38px);
  cursor: pointer;
}}
.dialogue-text p {{ text-indent: 2em; margin-block-end: .48em; }}
.dialogue-text p:last-child {{ margin-bottom: 0; }}
.dialogue-text p.continued {{ text-indent: 0; }}
.dialogue-footer {{
  min-height: clamp(72px, 10vh, 98px); gap: clamp(14px, 2vw, 42px);
  border-top: 1px solid var(--rule); font: 14px var(--sans);
}}
.page-button {{
  background: none; border: 1px solid var(--rule); min-width: 100px; height: 44px; justify-content: center;
  border-radius: 8px; gap: 7px; color: #594739; white-space: nowrap;
}}
.page-button:not(:disabled):hover {{ border-color: var(--accent); color: var(--accent); }}
#btn-next {{ background: var(--accent); color: #fff9ef; border-color: var(--accent); }}
#btn-next:not(:disabled):hover {{ background: #7d2e1c; }}
.page-count {{ flex: 1; display: flex; align-items: center; gap: 16px; min-width: 0; }}
#line-counter {{ white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--quiet); }}
#page-progress {{
  min-width: 0; flex: 1; height: 32px; cursor: pointer; accent-color: var(--accent); width: 100%; -webkit-appearance: none; background: transparent;
}}
#page-progress:disabled {{ opacity: .4; cursor: default; }}
#page-progress::-webkit-slider-runnable-track {{
  height: 3px; border-radius: 4px;
  background: linear-gradient(to right, var(--accent) var(--pct), var(--rule) var(--pct));
}}
#page-progress::-webkit-slider-thumb {{ -webkit-appearance: none; width: 14px; height: 14px; margin-top: -5.5px; background: var(--accent); border-radius: 50%; box-shadow: 0 0 0 3px var(--paper); }}
.hud-btn {{
  appearance: none; border: 1px solid var(--border); background: rgba(12,16,26,0.72);
  color: var(--text); padding: 8px 14px; border-radius: 999px; font-size: 13px;
}}
.hud-btn:hover {{ border-color: var(--gold); color: var(--gold); }}
.hud-btn.active {{ border-color: var(--gold); background: var(--gold-soft); color: var(--gold); }}

/* Toast Notifications */
.toast-stack {{
  position: absolute; top: clamp(75px, 11vh, 110px); left: 3vw; z-index: 25;
  display: flex; flex-direction: column; gap: 8px; pointer-events: none; max-width: min(34vw, 340px);
}}
.toast {{
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  padding: 9px 14px; border-radius: 10px; font-size: 12.5px; line-height: 1.45;
  background: rgba(14, 18, 30, 0.92); border: 1px solid var(--border-strong); color: #f6dcb8;
  box-shadow: 0 12px 28px rgba(0,0,0,0.55); animation: toastIn 0.35s ease;
}}
@keyframes toastIn {{ from {{ opacity: 0; transform: translateX(18px); }} to {{ opacity: 1; transform: translateX(0); }} }}

.choices-panel {{ display: grid; gap: 14px; grid-template-columns: repeat(auto-fit, minmax(min(245px, 100%), 1fr)); }}
.choices-panel.is-trio {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }}
#choice-dialog .modal-card:has(.is-trio) {{ width: min(960px, 100%); }}
.is-trio .choice-card:not(.locked) .choice-meta {{ display: none; }}
.turning-points {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  gap: 8px; margin: 0 0 14px;
}}
.turning-points button {{ justify-content: center; border-radius: 8px; font-size: 14px; }}
.turning-points button[aria-pressed=true] {{ color: #ffd795; border-color: #d7a562; }}
.route-help {{ color: #b9b5ac; font-size: 13px; line-height: 1.6; margin: 8px 0; }}
#choice-dialog .modal-card {{ background: #f7f3e9; color: #302b25; }}
#choice-dialog h2 {{ color: #673524; }}
#choice-dialog .hud-btn {{ background: transparent; color: #673524; border-color: #cfc3ae; }}
.choice-card img {{ width: calc(100% + 30px); margin: -15px -15px 8px; aspect-ratio: 2.4; object-fit: cover; }}
.choice-card {{
  text-align: left; padding: 15px; border-radius: 9px; overflow: hidden;
  background: #fffdf6; border: 1px solid #d8cebb; color: inherit;
  transition: transform 0.2s ease, border-color 0.2s ease, background 0.2s ease;
  display: flex; flex-direction: column; gap: 6px;
}}
.choice-card:hover:not(.locked) {{
  transform: translateY(-2px); border-color: #963c27; background: #fff;
}}
.choice-card.secret {{
  border-color: rgba(221, 168, 114, 0.65);
  box-shadow: 0 0 22px rgba(221, 168, 114, 0.16);
}}
.choice-card.locked {{ opacity: 0.52; cursor: not-allowed; border-style: dashed; }}
.choice-head {{ width: 100%; display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
.choice-tone {{
  font-size: 11px; padding: 2px 8px; border-radius: 999px;
  background: var(--gold-soft); color: #8a492e; border: 1px solid var(--border);
}}
.choice-title {{ font-family: var(--serif); font-size: 17px; line-height: 1.55; font-weight: 600; }}
.choice-hook {{ font-size: 14px; color: #675d50; line-height: 1.65; }}
.choice-meta {{ font-size: 12px; color: #963c27; }}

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
  width: 100%; text-align: left; display: flex; justify-content: space-between; align-items: center; gap: 10px; cursor: pointer;
}}
.chapter-search {{
  position: sticky; top: 0; z-index: 1; width: 100%; font: 15px var(--sans); padding: 11px;
  color: var(--text); background: #1e232b; border: 1px solid var(--border); border-radius: 8px; margin: 0 0 12px;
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

/* Keep the book's type and portraits off the picture itself. */
.illustrated .art-caption {{ display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; }}
.illustrated #hud-chapter-sub {{ margin-bottom: 0; }}
@container (max-width: 410px) and (orientation: portrait) {{
  .illustrated .art-caption {{ display: grid; }}
}}
.hud-top .portraits {{ gap: 12px; }}
.hud-top .portrait-slot {{ color: var(--quiet); font-size: 14px; gap: 6px; }}
.hud-top .portrait-slot img {{ width: 32px; border-color: var(--rule); }}
.hud-top .portrait-slot.speaking {{ color: var(--accent); }}
.hud-top .portrait-slot.speaking img {{ outline-color: var(--accent); outline-offset: 1px; }}
@media (max-width: 1220px) {{
  .hud-top .portrait-slot span {{ display: none; }}
}}
@media (max-width: 960px) {{
  .hud-top .portraits {{ display: none; }}
}}

/* Viewing the artwork never changes the current reading position. */
body.ui-hidden .artwork {{ position: absolute; inset: 0; z-index: 20; background: #090e0e; }}
body.ui-hidden .bg-layer {{ transition: none; }}
body.ui-hidden.art-fit .bg-layer {{ background-image: var(--scene); background-size: contain; background-position: center; }}
body.ui-hidden :is(.vignette, .art-caption, .art-top, .toast-stack, .dialogue-box, #rain-canvas) {{ visibility: hidden; }}
.art-controls {{
  display: none; position: fixed; bottom: max(20px, env(safe-area-inset-bottom)); right: 22px; z-index: 30;
  gap: 10px; opacity: 0; pointer-events: none; transition: opacity .3s ease;
}}
body.ui-hidden .art-controls {{ display: flex; }}
.art-controls .art-button {{ background: #111914b8; }}
.art-controls.active, .art-controls:has(:focus-visible) {{ opacity: 1; pointer-events: auto; }}
@media (max-width: 1100px) {{
  .stage {{ grid-template-columns: minmax(0, 39fr) minmax(0, 61fr); }}
  .artwork {{ padding: 23px; }}
  .portraits {{ gap: 12px; }}
  .portrait-slot {{ gap: 6px; font-size: 14px; }}
  .portrait-slot img {{ width: 36px; }}
  .art-button {{ padding: 0 10px; gap: 4px; }}
  .dialogue-box {{ padding-inline: 3.2vw; }}
  .tool {{ font-size: 13px; gap: 4px; }}
  .page-button {{ min-width: 90px; }}
}}
@media (max-width: 880px) and (orientation:portrait), (max-width: 720px) {{
  .stage {{ grid-template-columns: 100%; grid-template-rows: clamp(150px, 32dvh, 55vw) minmax(0, 1fr); --size: 17px; }}
  .artwork {{ padding: 12px 20px 16px; }}
  .art-caption {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 12px; }}
  .chapter-number {{ font-size: 13px; }}
  .chapter-number::after {{ width: 36px; margin-left: 8px; }}
  #hud-chapter-sub {{ font-size: clamp(19px, 5vw, 26px); margin: 4px 0 0; }}
  .brand-title {{ font-size: 15px; }}
  .portraits {{ display: none; }}
  .art-button {{ font-size: 12px; min-height: 34px; }}
  .dialogue-box {{ padding-inline: 6vw; padding-bottom: env(safe-area-inset-bottom); }}
  .hud-top {{ min-height: 52px; }}
  .hud-actions {{ gap: 8px; }}
  .tool {{ justify-content: center; min-width: 36px; padding: 0; }}
  .tool svg {{ width: 18px; height: 18px; }}
  #btn-audio span, #btn-auto span {{ display: none; }}
  .read-settings {{ top: 49px; }}
  .dialogue-text {{ margin-block: 18px 10px; line-height: 1.8; }}
  .dialogue-footer {{ gap: 12px; min-height: 66px; font-size: 13px; }}
  .page-count {{ flex-direction: column; gap: 0; font-size: 12px; }}
  #page-progress {{ flex: auto; height: 24px; }}
  .page-button {{ min-width: 80px; gap: 3px; }}
  .toast-stack {{ top: 50px; left: 18px; max-width: 80vw; }}
  .toast {{ padding: 5px 9px; }}
  .modal-backdrop {{ padding: 12px; }}
  .modal-card {{ padding: 14px; max-height: 94dvh; }}
  .stats-grid {{ grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }}
  .stat-box {{ padding: 10px 2px; }}
  .stat-num {{ font-size: 20px; }}
  .stat-cap {{ font-size: 11px; }}
  .node-jump-item > span {{ flex-shrink: 0; }}
  .chapter-number:not(:empty) {{ letter-spacing: .08em; }}
  .choice-card img {{ aspect-ratio: 3; }}
  .choice-hook {{ display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
  .choices-panel.is-trio {{ grid-template-columns: 1fr; gap: 10px; }}
  .is-trio .choice-card {{ position: relative; padding: 12px; }}
  .is-trio .choice-card:has(img) {{ padding-left: clamp(82px, 25vw, 126px); }}
  .is-trio .choice-card img {{
    position: absolute; inset: 0 auto 0 0; width: clamp(70px, calc(25vw - 12px), 114px);
    height: 100%; margin: 0; object-position: center 35%;
  }}
  .is-trio .choice-title {{ font-size: 16px; }}
}}
@media (max-width: 370px), (max-height: 510px) {{
  .tool span {{ display: none; }}
  .tool {{ min-width: 32px; }}
  .hud-actions {{ gap: 6px; }}
  .page-button {{ min-width: 74px; gap: 1px; }}
}}
@media (max-height: 510px) and (orientation: landscape) {{
  .stage {{ grid-template-columns: minmax(0, 36fr) minmax(0, 64fr); grid-template-rows: 100%; --size: 16px; }}
  .artwork {{ padding: 14px; }}
  .art-caption {{ display: block; }}
  .portraits {{ display: none; }}
  .brand-title {{ font-size: 14px; }}
  #hud-chapter-sub {{ font-size: 18px; margin: 5px 0 16px; }}
  .hud-top, .dialogue-footer {{ min-height: 48px; }}
  .dialogue-box {{ padding-inline: 3vw; }}
  .dialogue-text {{ margin-block: 9px; }}
  .page-button {{ height: 36px; }}
  .read-settings {{ top: 43px; }}
}}
@media (prefers-reduced-motion: reduce) {{
  .bg-layer {{ transition: none; }}
}}
#btn-film {{ margin: 0 8px 0 auto; white-space: nowrap; }}
{film_css}
</style>
</head>
<body>
<div class="stage" id="stage">
  <aside class="artwork" id="artwork" aria-label="场景插画">
    <div class="bg-layer active" id="bg-a"></div>
    <div class="bg-layer" id="bg-b"></div>
    <canvas id="rain-canvas" aria-hidden="true"></canvas>
    <div class="vignette"></div>
    <header class="art-top">
      <div class="brand-title" id="hud-work-title">{page_title}</div>
      <button class="art-button" id="btn-film" type="button" hidden><svg viewBox="0 0 24 24"><path d="M6 4l14 8-14 8Z"/></svg>互动电影</button>
      <button class="art-button" id="btn-hide" title="完整欣赏场景（H）"><svg viewBox="0 0 24 24"><path d="M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5"/></svg>观景</button>
    </header>
    <div class="art-caption">
      <div>
        <div class="chapter-number" id="chapter-number"></div>
        <h1 id="hud-chapter-sub"></h1>
      </div>
      <div class="cast-row">
        <div class="portraits">
          <div class="portrait-slot" id="portrait-left"><img alt="" id="portrait-left-img"><span id="portrait-left-name"></span></div>
          <div class="portrait-slot" id="portrait-right"><img alt="" id="portrait-right-img"><span id="portrait-right-name"></span></div>
        </div>
        <button class="art-button" id="btn-skip-end" title="快进至本幕抉择">抉择<svg viewBox="0 0 24 24"><path d="m5 6 6 6-6 6m8-12 6 6-6 6"/></svg></button>
      </div>
    </div>
  </aside>
  <main class="dialogue-box" id="dialogue-box" aria-label="阅读正文">
    <nav class="hud-top" aria-label="阅读工具">
      <div class="hud-actions">
        <button class="tool" id="btn-worldline" title="目录与世界线" aria-label="目录与世界线"><svg viewBox="0 0 24 24"><path d="M3 5q5-2 9 1v14q-4-3-9-1ZM21 5q-5-2-9 1v14q4-3 9-1Z"/></svg><span>目录</span></button>
        <button class="tool" id="btn-dossier" title="羁绊与线索" aria-label="羁绊与线索"><svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9H3Z M7 12h8"/></svg><span>档案</span></button>
        <button class="tool" id="btn-saves" title="保存与读取进度" aria-label="存档"><svg viewBox="0 0 24 24"><path d="M6 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17l-6-4-6 4Z"/></svg><span>存档</span></button>
      </div>
      <div class="hud-actions">
        <button class="tool" id="btn-audio" title="背景音乐" aria-label="背景音乐" aria-pressed="false"><svg viewBox="0 0 24 24"><path d="M9 18V6l11-3v12M9 10l11-3"/><ellipse cx="6" cy="18" rx="3" ry="2.4"/><ellipse cx="17" cy="15" rx="3" ry="2.4"/></svg><span>配乐</span></button>
        <button class="tool" id="btn-auto" title="自动翻页" aria-label="自动翻页" aria-pressed="false"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path id="auto-icon" d="M10 8l6 4-6 4Z"/></svg><span>自动</span></button>
        <button class="tool" id="btn-settings" aria-label="阅读设置" title="阅读设置" aria-expanded="false">A<small>a</small></button>
      </div>
    </nav>
    <div id="read-settings" class="read-settings" hidden>
      <div class="size-controls"><span>字号</span><button id="font-down" aria-label="减小字号">A−</button><span id="font-value"></span><button id="font-up" aria-label="增大字号">A+</button></div>
      <button id="btn-speed" type="button">自动翻页 · 15 秒</button>
      <p>点正文左侧返回，中间或右侧前进。<br>也可左右滑动，或用方向键、滚轮翻页。</p>
    </div>
    <article class="dialogue-text" id="dialogue-text" aria-live="polite"></article>
    <footer class="dialogue-footer">
      <button id="btn-prev" class="page-button" title="上一页（←）"><svg viewBox="0 0 24 24"><path d="m15 5-7 7 7 7"/></svg>上一页</button>
      <div class="page-count">
        <input id="page-progress" type="range" aria-label="本幕页码" min="1" max="1" value="1">
        <span id="line-counter">1 / 1</span>
      </div>
      <button id="btn-next" class="page-button" title="下一页（→）"><span>下一页</span><svg viewBox="0 0 24 24"><path d="m9 5 7 7-7 7"/></svg></button>
    </footer>
  </main>
  <div class="toast-stack" id="toast-stack"></div>
</div>

<div class="art-controls">
  <button class="art-button" id="btn-fit" type="button" aria-pressed="false">查看全图</button>
  <button class="art-button" id="btn-restore-ui" type="button">返回阅读</button>
</div>

<div class="modal-backdrop" id="choice-dialog" role="dialog" aria-modal="true" aria-label="本幕抉择">
  <div class="modal-card">
    <div class="modal-head"><h2>选择接下来的故事</h2><button class="hud-btn" id="close-choices">返回正文</button></div>
    <div class="choices-panel" id="choices-panel"></div>
  </div>
</div>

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
{media_blocks}
<script>{atmosphere}</script>
<script>{route}</script>
<script>{film_js}</script>
<script>
(function () {{
  "use strict";
  const payload = JSON.parse(document.getElementById("theater-data").textContent || "{{}}");
  const WORK = payload.work || {{}};
  const TREE = WORK.tree || {{ nodes: {{}} }};
  const ASSETS = payload.assets || {{}};
  let NODES = TREE.nodes || {{}};
  const ANCHORS = (TREE.visual_bible && TREE.visual_bible.character_anchors) || [];
  const artwork = document.getElementById("artwork");
  if (WORK.work_id === "honglou_dream") {{
    artwork.classList.add("illustrated");
    document.querySelector(".hud-top").insertBefore(document.querySelector(".portraits"), document.querySelector(".hud-actions:last-child"));
  }}
  const SAVE_KEY = "taijian_offline_theater_" + (payload.film?.focus ? TREE.tree_id : WORK.work_id || "story");
  const PAGE_KEY = SAVE_KEY + "_page";
  const state = {{
    nodeId: TREE.root_node_id || Object.keys(NODES)[0] || "",
    lineIndex: 0,
    lines: [],
    offset: 0,
    paragraphs: [],
    history: [],
    autoTimer: null,
    autoPlay: false,
    interval: 15,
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
        if (parsed && typeof parsed === "object") {{
          const cursor = JSON.parse(localStorage.getItem(PAGE_KEY) || "null");
          if (parsed.auto && cursor?.nodeId === parsed.auto.nodeId) parsed.auto.offset = cursor.offset;
          return parsed;
        }}
      }}
    }} catch (_err) {{}}
    return state.memorySaves;
  }}
  function writeStore(data) {{
    state.memorySaves = data;
    try {{
      window.localStorage.setItem(SAVE_KEY, JSON.stringify(data));
      window.localStorage.removeItem(PAGE_KEY);
    }} catch (_err) {{}}
  }}

  function resolveAsset(url) {{
    if (!url || !ASSETS[url]) return "";
    const block = document.getElementById(ASSETS[url]);
    const src = block?.textContent || "";
    if (!src.startsWith("data:")) return src;
    // Decode once on demand. Keep long base64 strings out of the CSS and
    // img attributes during rapid page turns. Object URLs live with this book.
    const binary = atob(src.slice(src.indexOf(",") + 1));
    const bytes = new Uint8Array(binary.length);
    for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
    const type = src.slice(5, src.indexOf(";"));
    block.textContent = URL.createObjectURL(new Blob([bytes], {{ type }}));
    return block.textContent;
  }}

  function showToast(msg) {{
    const stack = document.getElementById("toast-stack");
    const el = document.createElement("div");
    el.className = "toast";
    el.textContent = msg;
    stack.replaceChildren(el);
    setTimeout(() => {{ el.style.opacity = "0"; el.style.transition = "opacity 0.4s"; }}, 2000);
    setTimeout(() => {{ el.remove(); }}, 2500);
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
      btn.setAttribute("aria-pressed", String(this.running));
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

  // Only for translating page numbers in saves from the fixed-length reader.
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

  // Preserve subjects near the edges when a wide illustration fills a tall column.
  const sceneFocus = {{
    "opening-dawn": 53, "opening-manuscript": 52, "opening-corridor": 56, "opening-chess": 44, "opening-sickbed": 57,
    81: 40, 82: 32, 86: 66, 88: 56, 89: 26, 92: 36, 93: 64, 95: 39, 98: 37,
    101: 62, 103: 38, 104: 70, 105: 75, 108: 28, 109: 60, 112: 37, 115: 37, 119: 39,
    "interlude-83": 64, "interlude-98": 33, "interlude-99": 66, "interlude-100": 36,
    "interlude-112": 67, "interlude-117": 33, "interlude-118": 60,
    "tale-84-path": 68, "tale-87-b": 34, "tale-88-path": 39, "tale-103-path": 39,
    "tale-105-path": 69, "tale-110-path": 38, "tale-112-a": 76, "tale-117-a": 27,
  }};

  function setBackground(url, verticalUrl) {{
    if (state.lastImage === url) return;
    state.lastImage = url;
    const dataUri = resolveAsset(url);
    const nextKey = state.activeBg === "a" ? "b" : "a";
    const nextEl = document.getElementById("bg-" + nextKey);
    const prevEl = document.getElementById("bg-" + state.activeBg);
    const scene = url.split("/").pop().replace(/^hl-(scene-)?/, "").split(".")[0];
    nextEl.style.setProperty("--focus", (sceneFocus[scene] || 50) + "%");
    nextEl.style.setProperty("--scene", dataUri ? "url('" + dataUri + "')" : "linear-gradient(#1d283f, #05070b)");
    const vertical = resolveAsset(verticalUrl);
    nextEl.classList.toggle("has-vertical", Boolean(vertical));
    nextEl.style.setProperty("--vertical", vertical ? "url('" + vertical + "')" : "none");
    nextEl.classList.add("active");
    prevEl.classList.remove("active");
    state.activeBg = nextKey;
  }}

  function updatePortraits(speaker, node, line, beat) {{
    const leftSlot = document.getElementById("portrait-left");
    const rightSlot = document.getElementById("portrait-right");
    const withPortrait = ANCHORS.filter(a => a && ASSETS[a.portrait_url]);
    let leftAnchor = withPortrait[0] || null;
    let rightAnchor = withPortrait.find(a => a !== leftAnchor && a.name === speaker) || withPortrait[1] || null;
    if (WORK.work_id === "honglou_dream") {{
      const mainCast = beat?.focus_characters || [];
      const mentioned = withPortrait.filter(a => getCharAliases(a.name).some(alias => line.includes(alias)));
      const focus = mainCast.length && node.beats.length > 1 ? mainCast
        : new Set([...(node.grants_flags?.length ? mainCast : []), speaker, ...mentioned.map(a => a.name), ...mainCast]);
      [leftAnchor, rightAnchor] = Array.from(focus).map(name => withPortrait.find(a => a.name === name)).filter(Boolean);
    }}

    function bind(slot, imgId, tagId, anchor) {{
      if (!anchor) {{
        slot.classList.remove("visible", "speaking");
        return;
      }}
      const uri = resolveAsset(node.portrait_overrides?.[anchor.name] || anchor.portrait_url);
      if (!uri) {{ slot.classList.remove("visible", "speaking"); return; }}
      const image = document.getElementById(imgId);
      if (image.getAttribute("src") !== uri) image.src = uri;
      document.getElementById(tagId).textContent = anchor.name;
      slot.classList.add("visible");
      slot.classList.toggle("speaking", speaker === anchor.name);
    }}
    bind(leftSlot, "portrait-left-img", "portrait-left-name", leftAnchor);
    bind(rightSlot, "portrait-right-img", "portrait-right-name", rightAnchor);
  }}

  function renderScene(node, line, paragraph) {{
    const beat = (node.beats || []).findLast(b => paragraph >= b.start_paragraph && (!b.end_paragraph || paragraph <= b.end_paragraph));
    const media = beat?.media?.image_url ? beat.media : node.media;
    setBackground(media?.image_url || WORK.cover_url || "", media?.vertical_image_url);
    if (window.honglouAtmosphere) {{
      const ending = resolveOfflineEnding(node);
      window.honglouAtmosphere(document.getElementById("rain-canvas"), ending ? {{ ...node, ending }} : node, true, media);
    }}
    updatePortraits(detectSpeaker(line), node, line, beat);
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
    panel.classList.toggle("is-trio", ready.length >= 3);
    if (!ready.length) {{
      choiceDialog.classList.remove("open");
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
      const target = NODES[targetId];
      const preview = resolveAsset(choice.preview_image_url || target.media?.image_url);
      if (preview) {{
        const img = new Image();
        img.alt = "";
        const narrow = ready.length >= 3 && window.matchMedia("(max-width: 680px)").matches;
        img.src = (narrow && resolveAsset(target.media?.vertical_image_url)) || preview;
        btn.prepend(img);
      }}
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
    choiceDialog.classList.add("open");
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
      resume.textContent = "从插幕另读第 " + (node.chapter_number + 1) + " 回";
      resume.onclick = () => enterNode(entry.converges_to_node_id, 0, true);
      choose.onclick = () => {{
        enterNode(node.parent_id, Number.MAX_SAFE_INTEGER, false);
        renderChoices(NODES[node.parent_id]);
      }};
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

  const textEl = document.getElementById("dialogue-text");
  const prevBtn = document.getElementById("btn-prev");
  const nextBtn = document.getElementById("btn-next");
  const progress = document.getElementById("page-progress");
  const settings = document.getElementById("read-settings");
  const choiceDialog = document.getElementById("choice-dialog");

  function appendParagraph(value, continued) {{
    const p = document.createElement("p");
    if (continued) p.className = "continued";
    p.textContent = value;
    textEl.appendChild(p);
    return p;
  }}

  // Measure in the real reading column, with its exact fonts, indents and line breaks.
  // Offsets count Unicode code points, independent of page width and paragraph spacing.
  function paginate(offset) {{
    if (!textEl.clientHeight || !textEl.clientWidth) return;
    state.layout = [textEl.clientWidth, textEl.clientHeight, getComputedStyle(textEl).fontSize].join("/");
    const pages = [];
    let position = 0;
    textEl.replaceChildren();
    const cuts = new Set((NODES[state.nodeId]?.beats || []).slice(1)
      .filter(b => b.beat_id.startsWith("hl_"))
      .map(b => b.start_paragraph + state.echoCount - state.heading));
    for (const [index, paragraph] of state.paragraphs.entries()) {{
      if (cuts.has(index)) textEl.replaceChildren();
      const chars = Array.from(paragraph);
      let start = 0;
      while (start < chars.length) {{
        if (!textEl.childElementCount) {{
          pages.push({{ offset: position, paragraph: index, continued: start > 0, parts: [] }});
        }}
        const page = pages[pages.length - 1];
        const p = appendParagraph(chars.slice(start).join(""), start > 0);
        let end = chars.length;
        if (textEl.scrollHeight > textEl.clientHeight) {{
          let lo = start, hi = end;
          while (lo + 1 < hi) {{
            const mid = Math.floor((lo + hi) / 2);
            p.textContent = chars.slice(start, mid).join("");
            if (textEl.scrollHeight <= textEl.clientHeight) lo = mid;
            else hi = mid;
          }}
          if (lo === start && page.parts.length) {{
            textEl.replaceChildren();
            continue;
          }}
          end = Math.max(start + 1, lo);
          // Prefer a nearby sentence boundary over a mid-word break.
          const floor = Math.max(start + 1, end - 25, start + Math.floor((end - start) * .75));
          for (let cut = end; cut >= floor; cut--) {{
            if (/[。！？；…”」!?]/.test(chars[cut - 1]) && !/[”」』]/.test(chars[cut])) {{
              end = cut;
              break;
            }}
          }}
          textEl.replaceChildren();
        }}
        page.parts.push(chars.slice(start, end).join(""));
        position += end - start;
        start = end;
      }}
    }}
    state.lines = pages;
    state.lineIndex = pages.findLastIndex(page => page.offset <= offset);
    if (state.lineIndex < 0) state.lineIndex = 0;
    state.offset = offset === Number.MAX_SAFE_INTEGER ? pages[state.lineIndex].offset : offset;
    renderLine();
    autoSave();
  }}

  function setAuto(enabled) {{
    clearTimeout(state.autoTimer);
    state.autoPlay = enabled;
    const btn = document.getElementById("btn-auto");
    btn.classList.toggle("active", enabled);
    btn.setAttribute("aria-pressed", String(enabled));
    btn.querySelector("span").textContent = enabled ? "暂停" : "自动";
    document.getElementById("auto-icon").setAttribute("d", enabled ? "M10 9v6m4-6v6" : "M10 8l6 4-6 4Z");
    if (enabled && !document.hidden) {{
      state.autoTimer = setTimeout(() => {{
        if (state.lineIndex + 1 >= state.lines.length) setAuto(false);
        else goToPage(state.lineIndex + 1);
      }}, state.interval * 1000);
    }}
  }}

  function renderLine() {{
    const node = NODES[state.nodeId];
    const page = state.lines[state.lineIndex];
    if (!page) return;
    textEl.replaceChildren();
    page.parts.forEach((text, idx) => appendParagraph(text, page.continued && idx === 0));
    const line = page.parts.join(" ");
    renderScene(node, line, Math.max(0, page.paragraph + state.heading - state.echoCount));
    const count = state.lines.length;
    const number = state.lineIndex + 1;
    document.getElementById("line-counter").textContent = number + " / " + count;
    progress.max = count;
    progress.value = number;
    progress.disabled = count <= 1;
    progress.style.setProperty("--pct", (count > 1 ? state.lineIndex * 100 / (count - 1) : 100) + "%");
    progress.setAttribute("aria-valuetext", "第 " + number + " 页，共 " + count + " 页");
    prevBtn.disabled = number === 1 && !state.history.length;
    const ready = getReadyOfflineChoices(node);
    const last = number === count;
    document.getElementById("btn-auto").disabled = last;
    const direct = ready.length === 1 && !ready[0].locked;
    nextBtn.querySelector("span").textContent = !last ? "下一页" : node.ending ? "看结局"
      : direct ? "下一幕" : ready.length ? "做选择" : "目录";
    nextBtn.title = nextBtn.textContent + "（→）";
    document.getElementById("btn-skip-end").hidden = Boolean(node.ending) || !ready.length;
    if (state.autoPlay) setAuto(!last);
  }}

  function goToPage(index) {{
    if (!state.lines[index]) return;
    state.lineIndex = index;
    state.offset = state.lines[index].offset;
    renderLine();
    // Page turns only change the reading position.
    if (state.memorySaves.auto) state.memorySaves.auto.offset = state.offset;
    try {{ localStorage.setItem(PAGE_KEY, JSON.stringify({{ nodeId: state.nodeId, offset: state.offset }})); }} catch {{}}
  }}

  function turn(direction) {{
    setAuto(false);
    if (direction < 0) {{
      if (state.lineIndex > 0) goToPage(state.lineIndex - 1);
      else if (state.history.length) {{
        const previous = state.history.pop();
        if (previous.flags) state.fateFlags = new Set(previous.flags);
        enterNode(previous.nodeId, previous.offset, false);
      }}
      return;
    }}
    if (state.lineIndex + 1 < state.lines.length) {{
      goToPage(state.lineIndex + 1);
      return;
    }}
    const node = NODES[state.nodeId];
    const ready = getReadyOfflineChoices(node);
    if (node.ending) {{
      renderEndingCurtain(node);
    }} else if (ready.length === 1 && !ready[0].locked) {{
      applyOfflineFlags(ready[0].choice.grants_flags, ready[0].choice.clears_flags);
      enterNode(ready[0].targetId, 0, true);
    }} else if (ready.length) {{
      renderChoices(node);
    }} else {{
      openWorldlineModal();
    }}
  }}

  function enterNode(nodeId, offset, remember, legacyIndex = 0) {{
    const source = TREE.nodes[nodeId];
    if (!source) return;
    setAuto(false);
    document.getElementById("toast-stack").replaceChildren();
    window.storyRoute?.rewind(TREE, source, state.fateFlags);
    applyOfflineFlags(source.grants_flags, []);
    if (remember && state.lines.length && nodeId !== state.nodeId) {{
      const previous = {{ nodeId: state.nodeId, offset: state.offset }};
      if (state.entryFlags.length !== state.fateFlags.size || state.entryFlags.some(id => !state.fateFlags.has(id))) {{
        previous.flags = state.entryFlags;
      }}
      state.history.push(previous);
    }}
    state.nodeId = nodeId;
    state.visitedNodes.add(nodeId);
    state.entryFlags = Array.from(state.fateFlags);
    if (window.storyRoute) NODES = window.storyRoute.nodes(TREE, state.fateFlags);
    const node = NODES[nodeId];
    const newlyFound = [];
    (node.clues || []).forEach(c => {{
      if (c && c.clue_id && !state.collectedClues.has(c.clue_id)) {{
        state.collectedClues.add(c.clue_id);
        newlyFound.push(c.name);
      }}
    }});
    const effEnding = resolveOfflineEnding(node);
    if (audioEngine.running) audioEngine.updateScore();
    document.querySelector("#btn-audio span").textContent = node.media?.music_url ? "配乐" : "声景";
    if (effEnding) {{
      state.unlockedEndings.add(effEnding.ending_code || nodeId);
    }}
    const echoes = (node.butterfly_echoes || []).filter(e => state.fateFlags.has(e.flag_id));
    const text = [...echoes.map(e => "✦ " + e.title + "　" + e.note), node.text || node.summary || node.title].join("\\n\\n");
    const paragraphs = text.split(/\\r?\\n+/).map(p => p.trim().replace(/^#{{1,6}}\\s+/, "")).filter(Boolean);
    state.echoCount = echoes.length;
    state.heading = 0;
    const honglou = WORK.work_id === "honglou_dream";
    const heading = paragraphs[state.echoCount];
    if (honglou && paragraphs.length > state.echoCount + 1 && /^(第[零一二三四五六七八九十百0-9]+回|因果插幕 )/.test(heading)) {{
      paragraphs.splice(state.echoCount, 1);
      state.heading = 1;
    }}
    state.paragraphs = paragraphs.length ? paragraphs : ["本幕暂无正文。"];
    if (legacyIndex) {{
      const read = splitParagraphs(text).slice(0, legacyIndex).join("").replace(/\\n/g, "");
      offset = Math.max(0, Array.from(read).length - (state.heading ? Array.from(heading).length : 0));
    }}

    const chapter = node.title.match(/^(第[^ ]+回)\\s*·\\s*(.+)$/);
    const label = honglou ? (chapter ? chapter[1] : "第 " + node.chapter_number + " 回 · 外篇")
      : (node.branch_label || "第 " + node.chapter_number + " 章");
    document.getElementById("chapter-number").textContent =
      chapter && node.required_flags?.length ? label + " · " + node.branch_label : label;
    document.getElementById("hud-chapter-sub").textContent = chapter ? chapter[2].split(/\\s+/).join("\\n")
      : node.title.replace(/^因果插幕 · /, "").replace("，", "\\n");
    document.getElementById("ending-curtain").classList.remove("open");
    choiceDialog.classList.remove("open");
    if (remember && state.history.length) {{
      const notice = (node.consequence_notices || [])[0];
      if (notice || newlyFound.length) showToast(notice || "新收录线索 " + newlyFound.length + " 条");
    }}
    paginate(offset);
  }}

  function snapshotState() {{
    const node = NODES[state.nodeId] || {{}};
    return {{
      nodeId: state.nodeId,
      lineIndex: state.lineIndex,
      offset: state.offset,
      history: state.history.slice(),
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
    state.history = (snap.history || []).filter(item => NODES[item.nodeId]);
    enterNode(snap.nodeId, snap.offset || 0, false, snap.offset == null ? snap.lineIndex : 0);
  }}

  function autoSave() {{
    const store = readStore();
    store.auto = snapshotState();
    store.fontSize = parseInt(textEl.style.fontSize) || null;
    store.interval = state.interval;
    if (!Array.isArray(store.slots)) store.slots = [null, null, null];
    writeStore(store);
  }}

  function openModal(title, renderFn) {{
    setAuto(false);
    document.getElementById("modal-title").textContent = title;
    const body = document.getElementById("modal-body");
    body.innerHTML = "";
    renderFn(body);
    document.getElementById("modal-backdrop").classList.add("open");
    body.closest(".modal-card").scrollTop = 0;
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
    openModal("目录与世界线", (body) => {{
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

      if (WORK.work_id === "honglou_dream") {{
        const help = document.createElement("p");
        help.className = "route-help";
        help.textContent = "四处改命　·　回到旧章会撤销从该回起的选择。想保留当前走向，请先存档。";
        const links = document.createElement("div");
        links.className = "turning-points";
        for (const f of TREE.fate_flags.filter(f => [84, 89, 102, 105].includes(f.source_chapter))) {{
          const button = document.createElement("button");
          button.type = "button";
          button.className = "hud-btn";
          const picked = state.fateFlags.has(f.flag_id);
          button.setAttribute("aria-pressed", String(picked));
          button.textContent = (picked ? "✓ " : "") + f.source_chapter + " · " + f.label.split(" · ")[0];
          button.onclick = () => {{
            closeModal();
            enterNode(f.source_node_id, 0, true);
          }};
          links.appendChild(button);
        }}
        body.append(help, links);
      }}

      const search = document.createElement("input");
      search.type = "search";
      search.className = "chapter-search";
      search.placeholder = "查找回目、外篇或输入回数";
      search.setAttribute("aria-label", search.placeholder);
      body.appendChild(search);
      search.oninput = () => {{
        const q = search.value.trim();
        for (const row of body.querySelectorAll(".node-jump-item")) {{
          row.hidden = /^\\d+$/.test(q) ? row.dataset.chapter !== q : !row.textContent.includes(q);
        }}
      }};

      allNodes.sort((a, b) => a.chapter_number - b.chapter_number ||
        Number(Boolean(a.grants_flags?.length)) - Number(Boolean(b.grants_flags?.length)));
      allNodes.forEach(n => {{
        const visited = state.visitedNodes.has(n.node_id);
        const row = document.createElement("button");
        row.dataset.chapter = n.chapter_number;
        row.className = "node-jump-item" + (n.node_id === state.nodeId ? " current" : "");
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
        state.history = [];
        enterNode(TREE.root_node_id || Object.keys(NODES)[0], 0, false);
        showToast("已重新开始旅途");
      }});
      body.appendChild(resetBtn);
    }});
  }}

  // Wire controls
  function blocked() {{
    return document.body.classList.contains("ui-hidden") || document.querySelector(".modal-backdrop.open, .ending-curtain.open");
  }}

  prevBtn.addEventListener("click", () => turn(-1));
  nextBtn.addEventListener("click", () => turn(1));
  progress.addEventListener("input", () => {{
    setAuto(false);
    goToPage(Number(progress.value) - 1);
  }});
  document.getElementById("btn-skip-end").addEventListener("click", () => {{
    setAuto(false);
    renderChoices(NODES[state.nodeId]);
  }});
  document.getElementById("close-choices").onclick = () => choiceDialog.classList.remove("open");
  choiceDialog.addEventListener("click", e => {{
    if (e.target === choiceDialog) choiceDialog.classList.remove("open");
  }});

  let touchStart = null;
  textEl.addEventListener("touchstart", e => {{
    touchStart = e.touches.length === 1 ? e.touches[0] : null;
  }}, {{ passive: true }});
  textEl.addEventListener("touchend", e => {{
    if (!touchStart || !window.getSelection().isCollapsed) return;
    const dx = e.changedTouches[0].clientX - touchStart.clientX;
    const dy = e.changedTouches[0].clientY - touchStart.clientY;
    touchStart = null;
    if (Math.abs(dx) > Math.max(42, Math.abs(dy) * 1.5)) {{
      e.preventDefault();
      turn(dx < 0 ? 1 : -1);
    }}
  }}, {{ passive: false }});
  textEl.addEventListener("click", e => {{
    if (!window.getSelection().isCollapsed || e.detail > 1) return;
    const rect = textEl.getBoundingClientRect();
    turn(e.clientX - rect.left < rect.width / 3 ? -1 : 1);
  }});
  let wheelSum = 0, lastWheel = 0, lastTurn = -Infinity;
  document.getElementById("stage").addEventListener("wheel", e => {{
    if (blocked() || e.ctrlKey || e.target === progress || !settings.hidden) return;
    const now = performance.now();
    if (now - lastWheel > 160) wheelSum = 0;
    lastWheel = now;
    if (now - lastTurn < 260) return;
    const delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    wheelSum += delta * (e.deltaMode === 0 ? 1 : 40);
    if (Math.abs(wheelSum) >= 48) {{
      turn(Math.sign(wheelSum));
      lastTurn = now;
      wheelSum = 0;
    }}
  }}, {{ passive: true }});

  const settingsBtn = document.getElementById("btn-settings");
  function toggleSettings(open) {{
    if (open) setAuto(false);
    settings.hidden = !open;
    settingsBtn.setAttribute("aria-expanded", String(open));
    if (open) document.getElementById("font-value").textContent = Math.round(parseFloat(getComputedStyle(textEl).fontSize));
  }}
  settingsBtn.onclick = () => toggleSettings(settings.hidden);
  document.addEventListener("pointerdown", e => {{
    if (!settings.hidden && !settings.contains(e.target) && !settingsBtn.contains(e.target)) toggleSettings(false);
  }});
  function setFont(size) {{
    const px = Math.max(15, Math.min(28, size));
    textEl.style.fontSize = px + "px";
    document.getElementById("font-value").textContent = px;
    document.getElementById("font-down").disabled = px === 15;
    document.getElementById("font-up").disabled = px === 28;
  }}
  for (const delta of [-1, 1]) {{
    document.getElementById(delta < 0 ? "font-down" : "font-up").onclick = () => {{
      setFont(Math.round(parseFloat(getComputedStyle(textEl).fontSize)) + delta);
      paginate(state.offset);
    }};
  }}
  document.getElementById("btn-audio").addEventListener("click", () => audioEngine.toggle());
  document.getElementById("btn-speed").addEventListener("click", (e) => {{
    const times = [8, 15, 25, 40];
    state.interval = times[(times.indexOf(state.interval) + 1) % times.length];
    e.currentTarget.textContent = "自动翻页 · " + state.interval + " 秒";
    autoSave();
  }});
  document.getElementById("btn-auto").addEventListener("click", () => setAuto(!state.autoPlay));
  document.addEventListener("visibilitychange", () => {{ if (state.autoPlay) setAuto(false); }});
  document.getElementById("btn-dossier").addEventListener("click", openDossierModal);
  document.getElementById("btn-worldline").addEventListener("click", openWorldlineModal);
  document.getElementById("btn-saves").addEventListener("click", openSavesModal);
  const artControls = document.querySelector(".art-controls");
  let fadeTimer;
  function showArtControls() {{
    clearTimeout(fadeTimer);
    artControls.classList.add("active");
    fadeTimer = setTimeout(() => artControls.classList.remove("active"), 2100);
  }}
  function toggleArt() {{
    setAuto(false);
    toggleSettings(false);
    const hidden = document.body.classList.toggle("ui-hidden");
    document.getElementById("dialogue-box").inert = hidden;
    if (hidden) showArtControls();
    else reflow();
  }}
  artwork.addEventListener("pointermove", e => {{
    if (e.pointerType === "mouse" && document.body.classList.contains("ui-hidden")) showArtControls();
  }});
  artwork.addEventListener("click", () => {{
    if (document.body.classList.contains("ui-hidden")) toggleArt();
  }});
  document.getElementById("btn-fit").addEventListener("click", (event) => {{
    const fit = document.body.classList.toggle("art-fit");
    event.currentTarget.textContent = fit ? "铺满画面" : "查看全图";
    event.currentTarget.setAttribute("aria-pressed", String(fit));
    showArtControls();
  }});
  document.getElementById("btn-hide").addEventListener("click", e => {{
    e.stopPropagation();
    toggleArt();
  }});
  document.getElementById("btn-restore-ui").addEventListener("click", toggleArt);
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
    state.history = [];
    enterNode(TREE.root_node_id || Object.keys(NODES)[0], 0, false);
  }});
  document.getElementById("ending-close").addEventListener("click", () => {{
    document.getElementById("ending-curtain").classList.remove("open");
  }});

  window.addEventListener("keydown", (ev) => {{
    if (ev.key === "Escape") {{
      closeModal();
      toggleSettings(false);
      if (document.body.classList.contains("ui-hidden")) toggleArt();
      choiceDialog.classList.remove("open");
      document.getElementById("ending-curtain").classList.remove("open");
      return;
    }}
    if (ev.ctrlKey || ev.altKey || ev.metaKey) return;
    if (ev.key.toLowerCase() === "h" && !document.querySelector(".modal-backdrop.open, .ending-curtain.open")) {{
      toggleArt();
      return;
    }}
    if (blocked() || !settings.hidden || ev.target === progress) return;
    if (["Space", "Enter"].includes(ev.code) && ev.target.closest("button")) return;
    const forward = ["Space", "Enter", "PageDown", "ArrowRight"].includes(ev.code);
    if (forward || ["PageUp", "ArrowLeft"].includes(ev.code)) {{
      ev.preventDefault();
      if (!ev.repeat) turn(forward ? 1 : -1);
    }}
  }});

  function reflow() {{
    if (document.body.classList.contains("ui-hidden")) return;
    const layout = [textEl.clientWidth, textEl.clientHeight, getComputedStyle(textEl).fontSize].join("/");
    if (state.layout !== layout) paginate(state.offset);
  }}
  new ResizeObserver(reflow).observe(textEl);
  window.addEventListener("resize", reflow);
  // Boot from auto-save or root node
  const saved = readStore();
  if (saved.fontSize) setFont(saved.fontSize);
  state.interval = saved.interval || 15;
  document.getElementById("btn-speed").textContent = "自动翻页 · " + state.interval + " 秒";
  if (saved && saved.auto && NODES[saved.auto.nodeId]) {{
    restoreSnapshot(saved.auto);
  }} else if (state.nodeId && NODES[state.nodeId]) {{
    enterNode(state.nodeId, 0, true);
  }}
  if (payload.film) {{
    const startFilm = auto => window.honglouFilm.open({{
      key: SAVE_KEY,
      data: payload.film,
      source: () => TREE,
      asset: resolveAsset,
      read: () => ({{
        node: NODES[state.nodeId], nodes: NODES, flags: state.fateFlags,
        seen: state.visitedNodes, endings: state.unlockedEndings,
        paragraph: Math.max(0, (state.lines[state.lineIndex]?.paragraph || 0) + state.heading - state.echoCount),
      }}),
      ending: resolveOfflineEnding,
      enter() {{
        setAuto(false);
        toggleSettings(false);
        if (audioEngine.running) audioEngine.toggle();
      }},
      move(id, choice) {{
        if (choice) applyOfflineFlags(choice.grants_flags, choice.clears_flags);
        enterNode(id, 0, true);
      }},
      seek(paragraph) {{
        const target = Math.max(0, paragraph - state.heading + state.echoCount);
        const i = state.lines.findIndex(line => line.paragraph >= target);
        if (i !== -1 && i !== state.lineIndex) goToPage(i);
      }},
      leave() {{ renderLine(); }},
      error: showToast,
    }}, auto);
    const filmBtn = document.getElementById("btn-film");
    filmBtn.hidden = false;
    filmBtn.onclick = () => startFilm(false);
    startFilm(true);
  }}
}})();
</script>
</body>
</html>
"""
