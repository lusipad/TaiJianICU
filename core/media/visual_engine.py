from __future__ import annotations

import asyncio
import base64
import hashlib
import html
import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel

from config.settings import AppSettings
from core.models.story_tree import VisualBible


class MediaRuntimeOverride(BaseModel):
    image_provider: str | None = None
    image_model: str | None = None
    image_api_base_url: str | None = None
    image_api_key: str | None = None
    image_size: str | None = None
    video_provider: str | None = None
    video_model: str | None = None
    video_api_base_url: str | None = None
    video_api_key: str | None = None
    video_duration_seconds: int | None = None
    libtv_access_key: str | None = None
    libtv_base_url: str | None = None
    libtv_model: str | None = None
    metaso_api_key: str | None = None
    metaso_base_url: str | None = None
    metaso_model: str | None = None
    gemini_api_key: str | None = None
    gemini_video_model: str | None = None
    gemini_video_with_audio: bool | None = None
    comfyui_base_url: str | None = None


@dataclass(frozen=True)
class MediaGenerationResult:
    filename: str
    path: Path
    prompt: str
    provider: str
    is_placeholder: bool = False
    has_audio: bool = False


class PlatformPromptCard(BaseModel):
    platform_id: str
    platform_name: str
    recommended_role: str
    aspect_ratio: str = "16:9"
    duration_hint: str = "5s"
    prompt: str
    negative_prompt: str = ""
    audio_note: str = ""
    workflow_tip: str = ""


class DirectorStoryboardPack(BaseModel):
    work_title: str
    node_id: str
    node_title: str
    reference_image_url: str | None = None
    character_portraits: list[dict[str, str]] = []
    cards: list[PlatformPromptCard] = []


class DirectorStoryboardPackBuilder:
    @staticmethod
    def build(
        *,
        work_title: str,
        node_id: str,
        node_title: str,
        scene_text: str,
        visual_bible: VisualBible,
        focus_characters: list[str] | None = None,
        reference_image_url: str | None = None,
        custom_prompt: str = "",
    ) -> DirectorStoryboardPack:
        base_scene = VisualPromptComposer.compose_scene_prompt(
            visual_bible=visual_bible,
            work_title=work_title,
            node_title=node_title,
            scene_text=scene_text,
            focus_characters=focus_characters,
            custom_prompt=custom_prompt,
        )
        motion_zh = VisualPromptComposer.compose_motion_prompt(
            visual_bible=visual_bible,
            node_title=node_title,
            scene_text=scene_text,
            custom_prompt=custom_prompt,
        )
        excerpt = re.sub(r"\s+", " ", (scene_text or "").strip())[:160]
        portraits = [
            {
                "name": anchor.name,
                "appearance": anchor.appearance,
                "costume": anchor.costume,
                "portrait_url": anchor.portrait_url or "",
            }
            for anchor in visual_bible.character_anchors
            if not focus_characters or anchor.name in focus_characters or anchor.name in excerpt
        ][:4]
        char_names = ", ".join(item["name"] for item in portraits) or "lead protagonist"
        flow_prompt = (
            f"Cinematic 16:9 prestige drama film shot for '{work_title} — {node_title}'. "
            f"Visual language: {visual_bible.art_style}. Palette: {visual_bible.palette}. "
            f"Lighting: {visual_bible.lighting}. Camera: slow atmospheric dolly-in, locked character continuity ({char_names}), "
            f"subtle rain mist, flickering lantern reflections, gentle cloth motion, no abrupt cuts. "
            f"Scene beat: {excerpt}. "
            + (f"Director note: {custom_prompt.strip()}. " if custom_prompt.strip() else "")
            + "Ambient soundscape: soft night drizzle, creaking timber, restrained breathing, subtle low strings."
        )
        cards = [
            PlatformPromptCard(
                platform_id="libtv",
                platform_name="LibTV（liblib.tv）",
                recommended_role="国风/武侠角色一致性主力 · Seedance / 可灵 / 万相",
                aspect_ratio="16:9",
                duration_hint="5s",
                prompt=f"{base_scene}\n运镜与动态：{motion_zh}",
                negative_prompt=visual_bible.negative_prompt,
                audio_note="如选用支持音效模型可开启低沉夜雨与木门环境音",
                workflow_tip="可在 LibTV 无限画布上传本幕场景图与角色定妆图作为参考，生成完成后直接把 MP4 拖回左侧舞台绑定。",
            ),
            PlatformPromptCard(
                platform_id="metaso",
                platform_name="秘塔（MiniMax H3）",
                recommended_role="高性价比 10–15 秒长镜头连贯叙事主力",
                aspect_ratio="16:9",
                duration_hint="10s–15s",
                prompt=f"[15秒一镜到底·互动剧场镜头] {base_scene}\n节奏推进：{motion_zh.rstrip('。')}。前5秒建立环境氛围，中段人物微转头/抬手互动，后5秒停留在悬念细节上。",
                negative_prompt=visual_bible.negative_prompt,
                audio_note="适合连续镜头直出，避免中段突然切景",
                workflow_tip="可直接配置 METASO_API_KEY 一键渲染，或在网页端出片后拖回舞台替换。",
            ),
            PlatformPromptCard(
                platform_id="gemini_flow",
                platform_name="Google Flow（Gemini Flow / Veo）",
                recommended_role="电影级物理光影、原生环境音与首尾帧无缝转场旗舰",
                aspect_ratio="16:9",
                duration_hint="8s (With Native Audio)",
                prompt=flow_prompt,
                negative_prompt="text overlays, subtitles, watermarks, modern clothing, morphing faces, abrupt jump cuts",
                audio_note="Native audio ON: subtle drizzle, distant thunder or low wooden creaks, quiet tension",
                workflow_tip="在 Google Flow 网页端使用 Frames-to-Video / Ingredients 模式，拖入本幕参考图并粘贴上方英文 Prompt；出片后把 MP4 拖入本页即刻激活原生音轨播放。",
            ),
        ]
        return DirectorStoryboardPack(
            work_title=work_title,
            node_id=node_id,
            node_title=node_title,
            reference_image_url=reference_image_url,
            character_portraits=portraits,
            cards=cards,
        )


class VisualPromptComposer:
    @staticmethod
    def compose_scene_prompt(
        *,
        visual_bible: VisualBible,
        work_title: str,
        node_title: str,
        scene_text: str,
        focus_characters: list[str] | None = None,
        custom_prompt: str = "",
    ) -> str:
        excerpt = re.sub(r"\s+", " ", (scene_text or "").strip())[:240]
        character_lines: list[str] = []
        wanted = set(focus_characters or [])
        for anchor in visual_bible.character_anchors:
            if wanted and anchor.name not in wanted and anchor.name not in excerpt:
                continue
            if not wanted and anchor.name not in excerpt and len(character_lines) >= 2:
                continue
            desc = "，".join(
                part
                for part in (
                    anchor.name,
                    anchor.appearance,
                    anchor.costume,
                    f"主色：{anchor.color_accent}" if anchor.color_accent else "",
                )
                if part
            )
            if desc:
                character_lines.append(desc)
        clean = lambda s: (s or "").strip().rstrip("。.;； ")
        parts = [
            f"作品《{work_title}》互动影游关键场景：{clean(node_title)}。",
            f"画风：{clean(visual_bible.art_style)}。",
            f"色彩：{clean(visual_bible.palette)}。" if clean(visual_bible.palette) else "",
            f"光影：{clean(visual_bible.lighting)}。" if clean(visual_bible.lighting) else "",
            f"构图：{clean(visual_bible.camera_language)}。" if clean(visual_bible.camera_language) else "",
            ("出场人物外观锚点：" + "；".join(character_lines) + "。") if character_lines else "",
            f"画面剧情：{clean(excerpt)}。" if clean(excerpt) else "",
            f"导演补充要求：{clean(custom_prompt)}。" if clean(custom_prompt) else "",
            f"禁止出现：{clean(visual_bible.negative_prompt)}。" if clean(visual_bible.negative_prompt) else "",
        ]
        return " ".join(part for part in parts if part).strip()

    @staticmethod
    def compose_motion_prompt(
        *,
        visual_bible: VisualBible,
        node_title: str,
        scene_text: str,
        custom_prompt: str = "",
    ) -> str:
        excerpt = re.sub(r"\s+", " ", (scene_text or "").strip())[:160]
        clean = lambda s: (s or "").strip().rstrip("。.;； ")
        parts = [
            f"为互动视觉小说《{clean(node_title)}》生成 4–5 秒电影感微动态循环镜头（I2V）。",
            "镜头缓慢推进或轻微呼吸晃动，保持人物容貌、服饰与画面构图高度稳定，不切镜、不剧烈形变。",
            "重点表现环境微动态：细雨斜落、灯火或烛光轻晃、薄雾流动、衣袂或发丝微动、人物眼神轻移。",
            f"光影氛围：{clean(visual_bible.lighting)}。" if clean(visual_bible.lighting) else "",
            f"对应剧情：{clean(excerpt)}。" if clean(excerpt) else "",
            f"附加运镜要求：{clean(custom_prompt)}。" if clean(custom_prompt) else "",
        ]
        return " ".join(part for part in parts if part).strip()


def _safe_stem(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_")
    return cleaned or "media"


def _normalize_base_url(url: str) -> str:
    return url.strip().rstrip("/")


def _render_storyboard_svg(
    *,
    work_title: str,
    title: str,
    subtitle: str,
    excerpt: str,
    focus_characters: list[str],
    visual_bible: VisualBible,
) -> str:
    digest = hashlib.sha256(f"{work_title}:{title}:{excerpt}".encode("utf-8")).digest()
    variant = digest[0] % 3
    if variant == 0:
        bg_top, bg_mid, bg_bot, accent, glow = "#0b1118", "#15232c", "#080b10", "#d8a373", "#5aa4b5"
    elif variant == 1:
        bg_top, bg_mid, bg_bot, accent, glow = "#130f12", "#261b18", "#09080a", "#e1a96c", "#b85d43"
    else:
        bg_top, bg_mid, bg_bot, accent, glow = "#0d1317", "#1a202c", "#07090d", "#cfa174", "#7b8fb2"

    rain_lines = []
    for idx in range(28):
        x = 60 + ((digest[idx % len(digest)] * 17 + idx * 53) % 1480)
        y = 30 + ((digest[(idx + 5) % len(digest)] * 13 + idx * 41) % 620)
        length = 45 + (idx % 4) * 22
        opacity = 0.08 + (idx % 5) * 0.035
        rain_lines.append(
            f'<line x1="{x}" y1="{y}" x2="{x - 14}" y2="{y + length}" '
            f'stroke="#d9e7ee" stroke-opacity="{opacity:.2f}" stroke-width="1.2" />'
        )

    clean_excerpt = re.sub(r"\s+", " ", excerpt or "").strip()
    line1 = html.escape(clean_excerpt[:34])
    line2 = html.escape(clean_excerpt[34:68] + ("…" if len(clean_excerpt) > 68 else ""))
    escaped_work = html.escape(work_title or "互动续写")
    escaped_title = html.escape(title or "关键场景")
    escaped_sub = html.escape(subtitle or "氛围概念分镜 · 配置生图模型后可渲染真实 CG")
    chars = [html.escape(name) for name in (focus_characters or [])[:3]]
    chips = []
    for idx, name in enumerate(chars):
        cx = 104 + idx * 144
        chips.append(
            f'<g transform="translate({cx}, 538)">'
            f'<rect x="0" y="0" width="128" height="36" rx="18" fill="rgba(12,14,18,0.72)" '
            f'stroke="{accent}" stroke-opacity="0.52" />'
            f'<text x="64" y="23" text-anchor="middle" fill="#f3dfc9" font-size="16" '
            f'font-family="Noto Serif SC, Songti SC, serif">{name}</text>'
            f"</g>"
        )

    palette_note = html.escape((visual_bible.palette or "电影暗调")[:42])
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" width="1600" height="900">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0.8" y2="1">
      <stop offset="0%" stop-color="{bg_top}" />
      <stop offset="56%" stop-color="{bg_mid}" />
      <stop offset="100%" stop-color="{bg_bot}" />
    </linearGradient>
    <radialGradient id="lantern" cx="76%" cy="38%" r="42%">
      <stop offset="0%" stop-color="{accent}" stop-opacity="0.45" />
      <stop offset="45%" stop-color="{accent}" stop-opacity="0.14" />
      <stop offset="100%" stop-color="{bg_bot}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="moon" cx="24%" cy="22%" r="36%">
      <stop offset="0%" stop-color="{glow}" stop-opacity="0.28" />
      <stop offset="100%" stop-color="{bg_top}" stop-opacity="0" />
    </radialGradient>
    <linearGradient id="vignette" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#05070a" stop-opacity="0.35" />
      <stop offset="55%" stop-color="#05070a" stop-opacity="0.06" />
      <stop offset="100%" stop-color="#05070a" stop-opacity="0.88" />
    </linearGradient>
  </defs>

  <rect width="1600" height="900" fill="url(#sky)" />
  <rect width="1600" height="900" fill="url(#moon)" />
  <rect width="1600" height="900" fill="url(#lantern)" />

  <circle cx="380" cy="200" r="68" fill="#eef4f7" fill-opacity="0.11" />
  <circle cx="380" cy="200" r="46" fill="#f7efe4" fill-opacity="0.16" />

  <path d="M0,690 L220,610 L410,655 L680,585 L970,645 L1250,570 L1600,635 L1600,900 L0,900 Z"
        fill="#080b10" fill-opacity="0.62" />
  <path d="M0,760 L300,715 L620,750 L980,700 L1320,735 L1600,695 L1600,900 L0,900 Z"
        fill="#05070a" fill-opacity="0.82" />

  <g transform="translate(1180, 290)">
    <line x1="40" y1="-290" x2="40" y2="34" stroke="{accent}" stroke-opacity="0.4" stroke-width="2" />
    <rect x="14" y="34" width="52" height="82" rx="12" fill="{accent}" fill-opacity="0.22" stroke="{accent}" stroke-opacity="0.72" stroke-width="2" />
    <ellipse cx="40" cy="75" rx="14" ry="22" fill="#ffe2b8" fill-opacity="0.78" />
  </g>

  {"".join(rain_lines)}
  <rect width="1600" height="900" fill="url(#vignette)" />
  <rect x="44" y="44" width="1512" height="812" rx="18" fill="none" stroke="{accent}" stroke-opacity="0.24" stroke-width="1.5" />

  <text x="104" y="132" fill="{accent}" font-size="22" letter-spacing="4"
        font-family="Noto Serif SC, Songti SC, serif">{escaped_work} · 影游分镜</text>
  <text x="104" y="218" fill="#f6eadc" font-size="58" font-weight="700"
        font-family="Noto Serif SC, Songti SC, serif">{escaped_title}</text>
  <text x="104" y="272" fill="#d5c0ab" fill-opacity="0.86" font-size="24"
        font-family="Noto Sans SC, Microsoft YaHei, sans-serif">{escaped_sub}</text>

  <line x1="104" y1="318" x2="540" y2="318" stroke="{accent}" stroke-opacity="0.45" stroke-width="1.5" />
  <text x="104" y="392" fill="#efe2d4" fill-opacity="0.92" font-size="30"
        font-family="Noto Serif SC, Songti SC, serif">{line1}</text>
  <text x="104" y="444" fill="#efe2d4" fill-opacity="0.82" font-size="30"
        font-family="Noto Serif SC, Songti SC, serif">{line2}</text>

  {"".join(chips)}

  <text x="104" y="812" fill="#c9b49f" fill-opacity="0.62" font-size="18"
        font-family="Noto Sans SC, Microsoft YaHei, sans-serif">视觉锚点：{palette_note}</text>
  <text x="1496" y="812" text-anchor="end" fill="{accent}" fill-opacity="0.68" font-size="18"
        font-family="Noto Sans SC, Microsoft YaHei, sans-serif">TaiJianICU Theater</text>
</svg>
"""


class MediaGenerationEngine:
    def __init__(
        self,
        settings: AppSettings,
        *,
        http_client: httpx.AsyncClient | None = None,
    ):
        self.settings = settings
        self._http_client = http_client

    def _effective_image_config(self, override: MediaRuntimeOverride | None) -> tuple[str, str, str | None, str | None, str]:
        media = self.settings.media
        provider = (override.image_provider if override and override.image_provider else media.image_provider).strip().lower()
        model = (override.image_model if override and override.image_model else media.image_model).strip()
        base_url = (
            override.image_api_base_url
            if override and override.image_api_base_url
            else media.image_api_base_url
        )
        api_key = (
            override.image_api_key
            if override and override.image_api_key
            else media.image_api_key
        )
        size = (override.image_size if override and override.image_size else media.image_size).strip() or "1536x1024"

        if provider == "auto":
            if override and override.libtv_access_key or media.libtv_access_key:
                provider = "libtv"
                api_key = (override.libtv_access_key if override else None) or media.libtv_access_key
                base_url = (override.libtv_base_url if override else None) or media.libtv_base_url
                model = (override.libtv_model if override else None) or media.libtv_model
            elif base_url or api_key or self.settings.openai_api_key:
                provider = "openai"
                api_key = api_key or self.settings.openai_api_key or self.settings.runtime_api_key
            elif (override and override.gemini_api_key) or self.settings.gemini_api_key:
                provider = "gemini"
                api_key = (override.gemini_api_key if override else None) or self.settings.gemini_api_key
            else:
                provider = "storyboard_svg"
        elif provider == "openai":
            api_key = api_key or self.settings.openai_api_key or self.settings.runtime_api_key
        elif provider == "gemini":
            api_key = api_key or (override.gemini_api_key if override else None) or self.settings.gemini_api_key
        elif provider == "libtv":
            api_key = api_key or (override.libtv_access_key if override else None) or media.libtv_access_key
            base_url = base_url or (override.libtv_base_url if override else None) or media.libtv_base_url
            model = (override.libtv_model if override and override.libtv_model else None) or model or media.libtv_model

        return provider, model, base_url, api_key, size

    def _effective_video_config(self, override: MediaRuntimeOverride | None) -> tuple[str, str, str | None, str | None, int]:
        media = self.settings.media
        provider = (override.video_provider if override and override.video_provider else media.video_provider).strip().lower()
        model = (override.video_model if override and override.video_model else media.video_model).strip()
        base_url = (
            override.video_api_base_url
            if override and override.video_api_base_url
            else media.video_api_base_url
        )
        api_key = (
            override.video_api_key
            if override and override.video_api_key
            else media.video_api_key
        )
        duration = int(
            override.video_duration_seconds
            if override and override.video_duration_seconds
            else media.video_duration_seconds
        )
        libtv_key = (override.libtv_access_key if override and override.libtv_access_key else media.libtv_access_key)
        metaso_key = (override.metaso_api_key if override and override.metaso_api_key else media.metaso_api_key)
        gemini_key = (override.gemini_api_key if override and override.gemini_api_key else self.settings.gemini_api_key)

        if provider == "auto":
            if libtv_key:
                provider = "libtv"
            elif metaso_key:
                provider = "metaso"
            elif gemini_key:
                provider = "gemini_flow"
            elif base_url and (api_key or self.settings.openai_api_key or self.settings.runtime_api_key):
                provider = "openai_compat"
                api_key = api_key or self.settings.openai_api_key or self.settings.runtime_api_key
            else:
                provider = "disabled"

        if provider == "libtv":
            api_key = libtv_key or api_key
            base_url = (override.libtv_base_url if override and override.libtv_base_url else None) or base_url or media.libtv_base_url
            model = (override.libtv_model if override and override.libtv_model else None) or media.libtv_model or model
        elif provider == "metaso":
            api_key = metaso_key or api_key
            base_url = (override.metaso_base_url if override and override.metaso_base_url else None) or base_url or media.metaso_base_url
            model = (override.metaso_model if override and override.metaso_model else None) or media.metaso_model or model
        elif provider == "gemini_flow":
            api_key = gemini_key or api_key
            base_url = base_url or "https://generativelanguage.googleapis.com/v1beta"
            model = (override.gemini_video_model if override and override.gemini_video_model else None) or media.gemini_video_model or model
        elif provider == "openai_compat":
            api_key = api_key or self.settings.openai_api_key or self.settings.runtime_api_key
        return provider, model, base_url, api_key, max(2, min(duration, 15))

    def _comfyui_url(self, override: MediaRuntimeOverride | None) -> str:
        raw = override.comfyui_base_url if override and override.comfyui_base_url else self.settings.media.comfyui_base_url
        return _normalize_base_url(raw or "http://127.0.0.1:8188")

    async def _request_client(self) -> tuple[httpx.AsyncClient, bool]:
        if self._http_client is not None:
            return self._http_client, False
        return httpx.AsyncClient(timeout=self.settings.media.timeout_seconds), True

    def render_storyboard_svg_file(
        self,
        *,
        output_dir: Path,
        filename_stem: str,
        prompt: str,
        visual_bible: VisualBible,
        work_title: str,
        title: str,
        subtitle: str = "",
        excerpt: str = "",
        focus_characters: list[str] | None = None,
    ) -> MediaGenerationResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = _safe_stem(filename_stem)
        svg_text = _render_storyboard_svg(
            work_title=work_title,
            title=title,
            subtitle=subtitle,
            excerpt=excerpt,
            focus_characters=focus_characters or [],
            visual_bible=visual_bible,
        )
        filename = f"{stem}.svg"
        path = output_dir / filename
        path.write_text(svg_text, encoding="utf-8")
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider="storyboard_svg",
            is_placeholder=True,
        )

    async def generate_scene_image(
        self,
        *,
        output_dir: Path,
        filename_stem: str,
        prompt: str,
        visual_bible: VisualBible,
        work_title: str,
        title: str,
        subtitle: str = "",
        excerpt: str = "",
        focus_characters: list[str] | None = None,
        override: MediaRuntimeOverride | None = None,
    ) -> MediaGenerationResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = _safe_stem(filename_stem)
        provider, model, base_url, api_key, size = self._effective_image_config(override)

        if provider == "disabled":
            raise RuntimeError("生图功能已在配置中关闭。")

        if provider == "storyboard_svg":
            svg_text = _render_storyboard_svg(
                work_title=work_title,
                title=title,
                subtitle=subtitle,
                excerpt=excerpt,
                focus_characters=focus_characters or [],
                visual_bible=visual_bible,
            )
            filename = f"{stem}.svg"
            path = output_dir / filename
            path.write_text(svg_text, encoding="utf-8")
            return MediaGenerationResult(
                filename=filename,
                path=path,
                prompt=prompt,
                provider="storyboard_svg",
                is_placeholder=True,
            )

        if provider == "openai":
            if not api_key and not base_url:
                raise RuntimeError("请先配置生图 API Key 或兼容 Endpoint（例如 OpenAI / 即梦 / Flux 代理）。")
            return await self._generate_openai_image(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                model=model or "gpt-image-1",
                base_url=base_url or "https://api.openai.com/v1",
                api_key=api_key or "",
                size=size,
            )

        if provider == "gemini":
            if not api_key:
                raise RuntimeError("使用 Gemini 生图需要填写 GEMINI_API_KEY 或生图 API Key。")
            return await self._generate_gemini_image(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                model=model if "imagen" in model.lower() or "gemini" in model.lower() else "gemini-2.5-flash-image-preview",
                base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
                api_key=api_key,
            )

        if provider == "libtv":
            if not api_key:
                raise RuntimeError("使用 LibTV 生图需要填写 LIBTV_ACCESS_KEY（在 liblib.tv 账户设置获取）。")
            return await self._generate_libtv_image(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                model=model or self.settings.media.libtv_model,
                base_url=base_url or self.settings.media.libtv_base_url,
                access_key=api_key,
            )

        if provider == "comfyui":
            return await self._generate_comfyui_image(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                negative_prompt=visual_bible.negative_prompt,
                model=model,
                comfyui_url=self._comfyui_url(override),
            )

        raise RuntimeError(f"不支持的生图提供方：{provider}")

    async def _generate_openai_image(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        model: str,
        base_url: str,
        api_key: str,
        size: str,
    ) -> MediaGenerationResult:
        endpoint = _normalize_base_url(base_url)
        if not endpoint.endswith("/images/generations"):
            endpoint = f"{endpoint}/images/generations"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "n": 1,
            "size": size,
        }
        client, should_close = await self._request_client()
        try:
            response = await client.post(endpoint, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            items = data.get("data") or []
            if not items:
                raise RuntimeError("生图接口返回为空，未包含图像数据。")
            first = items[0]
            if first.get("b64_json"):
                raw_bytes = base64.b64decode(first["b64_json"])
                ext = ".png"
            elif first.get("url"):
                asset_resp = await client.get(first["url"])
                asset_resp.raise_for_status()
                raw_bytes = asset_resp.content
                content_type = asset_resp.headers.get("content-type", "image/png").split(";")[0].strip()
                ext = mimetypes.guess_extension(content_type) or ".png"
            else:
                raise RuntimeError("生图接口既未返回 b64_json，也未返回图片 URL。")
        finally:
            if should_close:
                await client.aclose()

        filename = f"{stem}{ext}"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"openai:{model}",
            is_placeholder=False,
        )

    async def _generate_gemini_image(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        model: str,
        base_url: str,
        api_key: str,
    ) -> MediaGenerationResult:
        endpoint = f"{_normalize_base_url(base_url)}/models/{model}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }
        client, should_close = await self._request_client()
        try:
            response = await client.post(endpoint, params={"key": api_key}, json=payload)
            response.raise_for_status()
            data = response.json()
        finally:
            if should_close:
                await client.aclose()

        raw_bytes: bytes | None = None
        ext = ".png"
        for candidate in data.get("candidates", []):
            for part in candidate.get("content", {}).get("parts", []):
                inline = part.get("inlineData") or part.get("inline_data")
                if inline and inline.get("data"):
                    raw_bytes = base64.b64decode(inline["data"])
                    mime = inline.get("mimeType") or inline.get("mime_type") or "image/png"
                    ext = mimetypes.guess_extension(mime) or ".png"
                    break
            if raw_bytes:
                break
        if not raw_bytes:
            raise RuntimeError("Gemini 生图返回中未找到 inlineData 图像内容。")

        filename = f"{stem}{ext}"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"gemini:{model}",
            is_placeholder=False,
        )

    async def _generate_comfyui_image(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        negative_prompt: str,
        model: str,
        comfyui_url: str,
    ) -> MediaGenerationResult:
        checkpoint = model if model.endswith((".safetensors", ".ckpt")) else "v1-5-pruned-emaonly.safetensors"
        workflow = {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": int(hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:8], 16),
                    "steps": 24,
                    "cfg": 6.5,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1.0,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": checkpoint}},
            "5": {"class_type": "EmptyLatentImage", "inputs": {"width": 1280, "height": 720, "batch_size": 1}},
            "6": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["4", 1]}},
            "7": {"class_type": "CLIPTextEncode", "inputs": {"text": negative_prompt, "clip": ["4", 1]}},
            "8": {"class_type": "VAEDecode", "inputs": {"samples": ["3", 0], "vae": ["4", 2]}},
            "9": {"class_type": "SaveImage", "inputs": {"filename_prefix": stem, "images": ["8", 0]}},
        }
        client, should_close = await self._request_client()
        try:
            submit = await client.post(f"{comfyui_url}/prompt", json={"prompt": workflow})
            submit.raise_for_status()
            prompt_id = submit.json().get("prompt_id")
            if not prompt_id:
                raise RuntimeError("ComfyUI 未返回 prompt_id。")

            image_meta: dict[str, Any] | None = None
            for _ in range(45):
                history = await client.get(f"{comfyui_url}/history/{prompt_id}")
                history.raise_for_status()
                payload = history.json().get(prompt_id, {})
                for node_output in payload.get("outputs", {}).values():
                    images = node_output.get("images") or []
                    if images:
                        image_meta = images[0]
                        break
                if image_meta:
                    break
                await asyncio.sleep(0.5)

            if not image_meta:
                raise RuntimeError("ComfyUI 出图超时，请检查本地 ComfyUI 服务状态与模型名称。")

            view = await client.get(
                f"{comfyui_url}/view",
                params={
                    "filename": image_meta["filename"],
                    "subfolder": image_meta.get("subfolder", ""),
                    "type": image_meta.get("type", "output"),
                },
            )
            view.raise_for_status()
            raw_bytes = view.content
        finally:
            if should_close:
                await client.aclose()

        ext = Path(image_meta["filename"]).suffix or ".png"
        filename = f"{stem}{ext}"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"comfyui:{checkpoint}",
            is_placeholder=False,
        )

    async def generate_motion_video(
        self,
        *,
        output_dir: Path,
        filename_stem: str,
        prompt: str,
        image_path: Path | None = None,
        override: MediaRuntimeOverride | None = None,
    ) -> MediaGenerationResult:
        output_dir.mkdir(parents=True, exist_ok=True)
        stem = _safe_stem(filename_stem)
        provider, model, base_url, api_key, duration = self._effective_video_config(override)

        if provider == "disabled":
            raise RuntimeError(
                "尚未配置视频模型凭据（支持 LibTV、秘塔、Google Flow / Gemini 或 OpenAI 兼容视频接口）。"
                "你可以在右侧「制片工坊」直接复制导演分镜卡去网页端出片，再把 MP4 拖回舞台绑定！"
            )

        if provider == "libtv":
            if not api_key:
                raise RuntimeError("使用 LibTV 生成视频需要填写 LIBTV_ACCESS_KEY。")
            return await self._generate_libtv_video(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                model=model or self.settings.media.libtv_model,
                base_url=base_url or self.settings.media.libtv_base_url,
                access_key=api_key,
                duration=duration,
                image_path=image_path,
            )

        if provider == "gemini_flow":
            if not api_key:
                raise RuntimeError("使用 Google Flow / Gemini 视频直连需要填写 GEMINI_API_KEY；或使用分镜卡导出配合 Flow 网页端。")
            with_audio = (
                override.gemini_video_with_audio
                if override and override.gemini_video_with_audio is not None
                else self.settings.media.gemini_video_with_audio
            )
            return await self._generate_gemini_flow_video(
                output_dir=output_dir,
                stem=stem,
                prompt=prompt,
                model=model or self.settings.media.gemini_video_model,
                base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
                api_key=api_key,
                duration=max(4, min(duration, 8)),
                with_audio=with_audio,
                image_path=image_path,
            )

        if provider not in {"openai_compat", "metaso"}:
            raise RuntimeError(f"当前视频提供方 {provider} 暂不支持直连，请改用 libtv / metaso / gemini_flow / openai_compat。")

        if provider == "metaso" and not api_key:
            raise RuntimeError("使用秘塔（MiniMax H3）直连视频需要填写 METASO_API_KEY。")

        if not base_url:
            raise RuntimeError("请填写视频模型 API Endpoint。")

        return await self._generate_openai_compat_video(
            output_dir=output_dir,
            stem=stem,
            prompt=prompt,
            provider_prefix="metaso" if provider == "metaso" else "video",
            model=model or ("minimax-h3" if provider == "metaso" else "sora-2"),
            base_url=base_url,
            api_key=api_key or "",
            duration=duration,
            image_path=image_path,
        )

    async def _generate_libtv_image(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        model: str,
        base_url: str,
        access_key: str,
    ) -> MediaGenerationResult:
        endpoint = f"{_normalize_base_url(base_url)}/api/v1/image/generations"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_key}",
        }
        payload = {"model": model, "prompt": prompt, "aspect_ratio": "16:9"}
        client, should_close = await self._request_client()
        try:
            resp = await client.post(endpoint, json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()
            image_url = self._extract_image_url(body)
            if not image_url:
                task_id = body.get("task_id") or body.get("id") or (body.get("data") or {}).get("task_id")
                if not task_id:
                    raise RuntimeError("LibTV 生图未返回图片链接或任务 ID。")
                poll_url = f"{_normalize_base_url(base_url)}/api/v1/tasks/{task_id}"
                for _ in range(60):
                    await asyncio.sleep(0.5)
                    poll = await client.get(poll_url, headers=headers)
                    poll.raise_for_status()
                    pbody = poll.json()
                    status = str(pbody.get("status") or (pbody.get("data") or {}).get("status") or "").lower()
                    if status in {"failed", "error", "cancelled"}:
                        raise RuntimeError(f"LibTV 生图失败：{pbody.get('message') or status}")
                    image_url = self._extract_image_url(pbody)
                    if image_url:
                        break
            if not image_url:
                raise RuntimeError("LibTV 生图轮询超时，未获取到成品图片。")
            dl = await client.get(image_url)
            dl.raise_for_status()
            raw_bytes = dl.content
            ext = mimetypes.guess_extension(dl.headers.get("content-type", "image/png").split(";")[0].strip()) or ".png"
        finally:
            if should_close:
                await client.aclose()

        filename = f"{stem}{ext}"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"libtv:{model}",
            is_placeholder=False,
        )

    async def _generate_libtv_video(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        model: str,
        base_url: str,
        access_key: str,
        duration: int,
        image_path: Path | None = None,
    ) -> MediaGenerationResult:
        endpoint = f"{_normalize_base_url(base_url)}/api/v1/video/generations"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {access_key}",
        }
        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "duration": duration,
            "aspect_ratio": "16:9",
        }
        if image_path and image_path.is_file() and image_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
            payload["ref_image"] = f"data:{mime};base64,{base64.b64encode(image_path.read_bytes()).decode('ascii')}"

        client, should_close = await self._request_client()
        try:
            resp = await client.post(endpoint, json=payload, headers=headers)
            resp.raise_for_status()
            body = resp.json()
            video_url = self._extract_video_url(body)
            if not video_url:
                task_id = body.get("task_id") or body.get("id") or (body.get("data") or {}).get("task_id")
                if not task_id:
                    raise RuntimeError("LibTV 视频接口未返回视频链接或任务 ID。")
                poll_url = f"{_normalize_base_url(base_url)}/api/v1/tasks/{task_id}"
                for _ in range(90):
                    await asyncio.sleep(0.5)
                    poll = await client.get(poll_url, headers=headers)
                    poll.raise_for_status()
                    pbody = poll.json()
                    status = str(pbody.get("status") or (pbody.get("data") or {}).get("status") or "").lower()
                    if status in {"failed", "error", "cancelled"}:
                        raise RuntimeError(f"LibTV 视频生成失败：{pbody.get('message') or status}")
                    video_url = self._extract_video_url(pbody)
                    if video_url:
                        break
            if not video_url:
                raise RuntimeError("LibTV 视频生成超时。")
            dl = await client.get(video_url)
            dl.raise_for_status()
            raw_bytes = dl.content
        finally:
            if should_close:
                await client.aclose()

        filename = f"{stem}.mp4"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"libtv:{model}",
            is_placeholder=False,
            has_audio=True,
        )

    async def _generate_gemini_flow_video(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        model: str,
        base_url: str,
        api_key: str,
        duration: int,
        with_audio: bool,
        image_path: Path | None = None,
    ) -> MediaGenerationResult:
        root = _normalize_base_url(base_url)
        endpoint = f"{root}/models/{model}:predictLongRunning"
        headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
        instance: dict[str, Any] = {"prompt": prompt}
        if image_path and image_path.is_file() and image_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            mime = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
            instance["image"] = {
                "bytesBase64Encoded": base64.b64encode(image_path.read_bytes()).decode("ascii"),
                "mimeType": mime,
            }
        payload = {
            "instances": [instance],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": "16:9",
                "durationSeconds": duration,
                "generateAudio": with_audio,
            },
        }
        client, should_close = await self._request_client()
        try:
            resp = await client.post(endpoint, json=payload, headers=headers)
            resp.raise_for_status()
            op = resp.json()
            op_name = op.get("name")
            if not op_name:
                raise RuntimeError("Gemini Flow / Veo 接口未返回异步 Operation 名称。")
            poll_url = op_name if str(op_name).startswith("http") else f"{root}/{str(op_name).lstrip('/')}"
            final_op = op
            for _ in range(90):
                if final_op.get("done"):
                    break
                await asyncio.sleep(0.5)
                poll = await client.get(poll_url, headers=headers)
                poll.raise_for_status()
                final_op = poll.json()
            if final_op.get("error"):
                raise RuntimeError(f"Gemini Flow / Veo 生成失败：{final_op['error']}")

            raw_bytes: bytes | None = None
            video_uri: str | None = None
            response_obj = final_op.get("response") or {}
            samples = (
                response_obj.get("generateVideoResponse", {}).get("generatedSamples")
                or response_obj.get("videos")
                or []
            )
            if samples:
                first = samples[0]
                video_obj = first.get("video", first) if isinstance(first, dict) else {}
                if isinstance(video_obj, dict):
                    if video_obj.get("bytesBase64Encoded"):
                        raw_bytes = base64.b64decode(video_obj["bytesBase64Encoded"])
                    else:
                        video_uri = video_obj.get("uri") or video_obj.get("url")
            if raw_bytes is None and video_uri:
                dl = await client.get(video_uri, headers={"x-goog-api-key": api_key})
                dl.raise_for_status()
                raw_bytes = dl.content
            if raw_bytes is None:
                raise RuntimeError("Gemini Flow / Veo 已完成但未返回视频文件流。")
        finally:
            if should_close:
                await client.aclose()

        filename = f"{stem}.mp4"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"gemini_flow:{model}",
            is_placeholder=False,
            has_audio=with_audio,
        )

    async def _generate_openai_compat_video(
        self,
        *,
        output_dir: Path,
        stem: str,
        prompt: str,
        provider_prefix: str,
        model: str,
        base_url: str,
        api_key: str,
        duration: int,
        image_path: Path | None = None,
    ) -> MediaGenerationResult:
        endpoint = _normalize_base_url(base_url)
        if not endpoint.endswith(("/videos", "/videos/generations")):
            endpoint = f"{endpoint}/videos/generations"
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"

        payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "duration": duration,
        }
        if image_path and image_path.is_file() and image_path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}:
            mime = mimetypes.guess_type(str(image_path))[0] or "image/png"
            encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
            payload["image"] = f"data:{mime};base64,{encoded}"

        client, should_close = await self._request_client()
        try:
            response = await client.post(endpoint, json=payload, headers=headers)
            response.raise_for_status()
            body = response.json()

            video_url = self._extract_video_url(body)
            video_b64 = self._extract_video_b64(body)

            if not video_url and not video_b64:
                task_id = body.get("id") or body.get("task_id")
                if not task_id:
                    raise RuntimeError("视频接口未返回视频地址或异步任务 ID。")
                poll_base = endpoint.rsplit("/generations", 1)[0]
                poll_url = f"{poll_base}/{task_id}"
                for _ in range(60):
                    await asyncio.sleep(0.5)
                    poll = await client.get(poll_url, headers=headers)
                    poll.raise_for_status()
                    poll_body = poll.json()
                    status = str(poll_body.get("status", "")).lower()
                    if status in {"failed", "error", "cancelled"}:
                        raise RuntimeError(f"视频生成失败：{poll_body.get('error') or status}")
                    video_url = self._extract_video_url(poll_body)
                    video_b64 = self._extract_video_b64(poll_body)
                    if video_url or video_b64 or status in {"succeeded", "completed"}:
                        break
                if not video_url and not video_b64:
                    raise RuntimeError("视频生成超时，未获取到成品视频链接。")

            if video_b64:
                raw_bytes = base64.b64decode(video_b64)
            else:
                download = await client.get(video_url)  # type: ignore[arg-type]
                download.raise_for_status()
                raw_bytes = download.content
        finally:
            if should_close:
                await client.aclose()

        filename = f"{stem}.mp4"
        path = output_dir / filename
        path.write_bytes(raw_bytes)
        return MediaGenerationResult(
            filename=filename,
            path=path,
            prompt=prompt,
            provider=f"{provider_prefix}:{model}",
            is_placeholder=False,
            has_audio=True,
        )

    @staticmethod
    def _extract_image_url(payload: dict[str, Any]) -> str | None:
        if isinstance(payload.get("image_url"), str) and payload["image_url"]:
            return payload["image_url"]
        if isinstance(payload.get("url"), str) and payload["url"]:
            return payload["url"]
        data = payload.get("data")
        if isinstance(data, dict):
            url = data.get("image_url") or data.get("url")
            if isinstance(url, str) and url:
                return url
            images = data.get("images")
            if isinstance(images, list) and images:
                first = images[0]
                return first.get("url") if isinstance(first, dict) else (first if isinstance(first, str) else None)
        if isinstance(data, list) and data and isinstance(data[0], dict):
            url = data[0].get("url") or data[0].get("image_url")
            if isinstance(url, str) and url:
                return url
        return None

    @staticmethod
    def _extract_video_url(payload: dict[str, Any]) -> str | None:
        if isinstance(payload.get("video_url"), str) and payload["video_url"]:
            return payload["video_url"]
        if isinstance(payload.get("url"), str) and payload["url"]:
            return payload["url"]
        data = payload.get("data")
        if isinstance(data, list) and data and isinstance(data[0], dict):
            url = data[0].get("url") or data[0].get("video_url")
            if isinstance(url, str) and url:
                return url
        output = payload.get("output")
        if isinstance(output, dict):
            url = output.get("video_url") or output.get("url")
            if isinstance(url, str) and url:
                return url
        return None

    @staticmethod
    def _extract_video_b64(payload: dict[str, Any]) -> str | None:
        if isinstance(payload.get("b64_json"), str) and payload["b64_json"]:
            return payload["b64_json"]
        data = payload.get("data")
        if isinstance(data, list) and data and isinstance(data[0], dict):
            b64 = data[0].get("b64_json")
            if isinstance(b64, str) and b64:
                return b64
        return None
