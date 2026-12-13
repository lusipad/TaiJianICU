from __future__ import annotations

import base64
import json
from pathlib import Path

import httpx
import pytest

from config.settings import AppSettings
from core.media.visual_engine import (
    DirectorStoryboardPackBuilder,
    MediaGenerationEngine,
    MediaRuntimeOverride,
    VisualPromptComposer,
)
from core.models.story_tree import CharacterVisualAnchor, VisualBible


def _sample_bible() -> VisualBible:
    return VisualBible(
        art_style="东方雨夜武侠电影写实插画",
        palette="青灰与暗铜金",
        lighting="冷月侧逆光与灯火暖橙",
        character_anchors=[
            CharacterVisualAnchor(
                name="沈照",
                appearance="清瘦警觉，手提旧风灯",
                costume="深青短氅",
                color_accent="暗铜金",
            )
        ],
    )


def test_visual_prompt_composer_includes_character_anchors_and_style() -> None:
    prompt = VisualPromptComposer.compose_scene_prompt(
        visual_bible=_sample_bible(),
        work_title="雨夜追魂",
        node_title="旧货栈暗会",
        scene_text="沈照推开虚掩木门，雨停后的月光照在湿润石板上。",
        focus_characters=["沈照"],
        custom_prompt="突出灯火反光",
    )
    assert "东方雨夜武侠电影写实插画" in prompt
    assert "沈照" in prompt
    assert "深青短氅" in prompt
    assert "突出灯火反光" in prompt

    motion = VisualPromptComposer.compose_motion_prompt(
        visual_bible=_sample_bible(),
        node_title="旧货栈暗会",
        scene_text="门缝透出豆大灯火，雨雾流动。",
    )
    assert "微动态循环镜头" in motion
    assert "不切镜" in motion


@pytest.mark.asyncio
async def test_storyboard_svg_fallback_renders_clean_visual_without_keys(tmp_path: Path) -> None:
    settings = AppSettings(work_dir=tmp_path)
    settings.openai_api_key = None
    settings.gemini_api_key = None
    settings.media.image_provider = "auto"

    engine = MediaGenerationEngine(settings)
    result = await engine.generate_scene_image(
        output_dir=tmp_path / "media",
        filename_stem="scene_root",
        prompt="test prompt",
        visual_bible=_sample_bible(),
        work_title="雨夜追魂",
        title="义庄夜雨",
        excerpt="沈照提着旧灯站在城南义庄门口。",
        focus_characters=["沈照"],
    )
    assert result.is_placeholder is True
    assert result.provider == "storyboard_svg"
    assert result.path.is_file()
    svg = result.path.read_text(encoding="utf-8")
    assert "<svg" in svg
    assert "义庄夜雨" in svg
    assert "沈照" in svg


@pytest.mark.asyncio
async def test_openai_compatible_image_generation_writes_png(tmp_path: Path) -> None:
    png_bytes = b"\x89PNG\r\n\x1a\nfake-image-payload"
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={"data": [{"b64_json": base64.b64encode(png_bytes).decode("ascii")}]},
        )

    settings = AppSettings(work_dir=tmp_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        engine = MediaGenerationEngine(settings, http_client=client)
        result = await engine.generate_scene_image(
            output_dir=tmp_path / "media",
            filename_stem="node_ch3",
            prompt="rainy night lantern scene",
            visual_bible=_sample_bible(),
            work_title="雨夜追魂",
            title="旧货栈",
            override=MediaRuntimeOverride(
                image_provider="openai",
                image_model="flux-pro",
                image_api_base_url="https://media.example/v1",
                image_api_key="sk-img-test",
                image_size="1280x720",
            ),
        )

    assert result.is_placeholder is False
    assert result.provider == "openai:flux-pro"
    assert result.path.read_bytes() == png_bytes
    assert captured["url"] == "https://media.example/v1/images/generations"
    assert captured["auth"] == "Bearer sk-img-test"
    assert captured["body"]["model"] == "flux-pro"


@pytest.mark.asyncio
async def test_video_generation_supports_async_polling_and_i2v_reference(tmp_path: Path) -> None:
    mp4_bytes = b"\x00\x00\x00\x18ftypmp42fake-video"
    ref_image = tmp_path / "ref.png"
    ref_image.write_bytes(b"\x89PNG\r\n\x1a\nref")
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(f"{request.method} {request.url}")
        if request.method == "POST" and str(request.url).endswith("/videos/generations"):
            body = json.loads(request.content.decode("utf-8"))
            assert body["image"].startswith("data:image/png;base64,")
            return httpx.Response(200, json={"id": "vid-task-1", "status": "queued"})
        if request.method == "GET" and str(request.url).endswith("/videos/vid-task-1"):
            return httpx.Response(
                200,
                json={"id": "vid-task-1", "status": "succeeded", "video_url": "https://cdn.example/clip.mp4"},
            )
        if request.method == "GET" and str(request.url) == "https://cdn.example/clip.mp4":
            return httpx.Response(200, content=mp4_bytes)
        return httpx.Response(404)

    settings = AppSettings(work_dir=tmp_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        engine = MediaGenerationEngine(settings, http_client=client)
        result = await engine.generate_motion_video(
            output_dir=tmp_path / "media",
            filename_stem="clip_ch3",
            prompt="slow push in rain",
            image_path=ref_image,
            override=MediaRuntimeOverride(
                video_provider="openai_compat",
                video_model="kling-v2-i2v",
                video_api_base_url="https://video.example/v1",
                video_api_key="sk-vid-test",
                video_duration_seconds=5,
            ),
        )

    assert result.path.read_bytes() == mp4_bytes
    assert result.provider == "video:kling-v2-i2v"
    assert any("/videos/vid-task-1" in call for call in calls)


@pytest.mark.asyncio
async def test_video_generation_without_endpoint_returns_clear_guidance(tmp_path: Path) -> None:
    settings = AppSettings(work_dir=tmp_path)
    settings.media.video_provider = "auto"
    settings.media.video_api_base_url = None
    settings.media.video_api_key = None

    engine = MediaGenerationEngine(settings)
    with pytest.raises(RuntimeError, match="尚未配置视频模型凭据"):
        await engine.generate_motion_video(
            output_dir=tmp_path / "media",
            filename_stem="clip_none",
            prompt="slow push",
        )


@pytest.mark.asyncio
async def test_libtv_metaso_and_gemini_flow_video_adapters(tmp_path: Path) -> None:
    mp4_bytes = b"\x00\x00\x00\x18ftypmp42three-platform-clip"

    # 1. LibTV adapter (im.liblib.tv + Bearer LIBTV_ACCESS_KEY)
    def libtv_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and str(request.url).endswith("/api/v1/video/generations"):
            assert request.headers.get("authorization") == "Bearer libtv-secret"
            return httpx.Response(200, json={"task_id": "ltv-1"})
        if request.method == "GET" and str(request.url).endswith("/api/v1/tasks/ltv-1"):
            return httpx.Response(200, json={"status": "succeeded", "video_url": "https://cdn.liblib.tv/v1.mp4"})
        if str(request.url) == "https://cdn.liblib.tv/v1.mp4":
            return httpx.Response(200, content=mp4_bytes)
        return httpx.Response(404)

    settings = AppSettings(work_dir=tmp_path)
    async with httpx.AsyncClient(transport=httpx.MockTransport(libtv_handler)) as client:
        engine = MediaGenerationEngine(settings, http_client=client)
        res = await engine.generate_motion_video(
            output_dir=tmp_path / "media",
            filename_stem="libtv_clip",
            prompt="雨夜推镜",
            override=MediaRuntimeOverride(
                video_provider="libtv",
                libtv_access_key="libtv-secret",
                libtv_model="seedance-pro",
            ),
        )
        assert res.provider == "libtv:seedance-pro"
        assert res.path.read_bytes() == mp4_bytes

    # 2. Metaso (MiniMax H3) adapter
    def metaso_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and "/videos/generations" in str(request.url):
            assert request.headers.get("authorization") == "Bearer metaso-secret"
            return httpx.Response(200, json={"video_url": "https://cdn.metaso.cn/h3.mp4"})
        if str(request.url) == "https://cdn.metaso.cn/h3.mp4":
            return httpx.Response(200, content=mp4_bytes)
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(metaso_handler)) as client:
        engine = MediaGenerationEngine(settings, http_client=client)
        res = await engine.generate_motion_video(
            output_dir=tmp_path / "media",
            filename_stem="metaso_clip",
            prompt="15秒长镜头",
            override=MediaRuntimeOverride(
                video_provider="metaso",
                metaso_api_key="metaso-secret",
                metaso_model="minimax-h3",
                video_duration_seconds=15,
            ),
        )
        assert res.provider == "metaso:minimax-h3"
        assert res.path.read_bytes() == mp4_bytes

    # 3. Google Flow / Gemini Veo (:predictLongRunning + native audio)
    def gemini_handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST" and ":predictLongRunning" in str(request.url):
            assert request.headers.get("x-goog-api-key") == "gem-key"
            body = json.loads(request.content.decode("utf-8"))
            assert body["parameters"]["generateAudio"] is True
            return httpx.Response(200, json={"name": "operations/veo-op-9", "done": False})
        if request.method == "GET" and str(request.url).endswith("/operations/veo-op-9"):
            return httpx.Response(
                200,
                json={
                    "name": "operations/veo-op-9",
                    "done": True,
                    "response": {
                        "generateVideoResponse": {
                            "generatedSamples": [
                                {"video": {"bytesBase64Encoded": base64.b64encode(mp4_bytes).decode("ascii")}}
                            ]
                        }
                    },
                },
            )
        return httpx.Response(404)

    async with httpx.AsyncClient(transport=httpx.MockTransport(gemini_handler)) as client:
        engine = MediaGenerationEngine(settings, http_client=client)
        res = await engine.generate_motion_video(
            output_dir=tmp_path / "media",
            filename_stem="flow_clip",
            prompt="Cinematic rain shot",
            override=MediaRuntimeOverride(
                video_provider="gemini_flow",
                gemini_api_key="gem-key",
                gemini_video_model="veo-3.1-generate-preview",
                gemini_video_with_audio=True,
            ),
        )
        assert res.provider == "gemini_flow:veo-3.1-generate-preview"
        assert res.has_audio is True
        assert res.path.read_bytes() == mp4_bytes


def test_director_storyboard_pack_covers_libtv_metaso_and_google_flow() -> None:
    pack = DirectorStoryboardPackBuilder.build(
        work_title="雨夜追魂",
        node_id="node_ch3_warehouse",
        node_title="旧货栈暗会",
        scene_text="雨停后沈照推开虚掩木门，屋内豆灯摇曳。",
        visual_bible=_sample_bible(),
        focus_characters=["沈照"],
        reference_image_url="/static/theater/scene-warehouse.jpg",
    )
    ids = [card.platform_id for card in pack.cards]
    assert ids == ["libtv", "metaso", "gemini_flow"]
    assert all(card.prompt for card in pack.cards)
    assert "Ambient soundscape" in pack.cards[2].prompt
