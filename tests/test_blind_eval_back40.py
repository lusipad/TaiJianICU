from scripts.blind_eval_back40 import read_normalized_text


def test_read_normalized_text_removes_script_mismatch(tmp_path) -> None:
    source = tmp_path / "chapter.md"
    source.write_text("第八十一回\n話說寶玉進了門。", encoding="utf-8")

    normalized = read_normalized_text(source)

    assert "话说宝玉进了门" in normalized
