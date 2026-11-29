from shorts_engine.youtube import _video_metadata


def test_metadata_is_sent_exactly_as_planned():
    metadata = _video_metadata("A title", "A description #Shorts", "public", ["apple", "Shorts"])

    assert metadata["snippet"]["title"] == "A title"
    assert metadata["snippet"]["description"] == "A description #Shorts"
    assert metadata["snippet"]["tags"] == ["apple", "Shorts"]
    assert metadata["status"]["selfDeclaredMadeForKids"] is True


def test_no_channel_wide_text_is_appended():
    first = _video_metadata("t", "one", "public", ["a"])["snippet"]
    second = _video_metadata("t", "two", "public", ["b"])["snippet"]

    assert first["description"] != second["description"]
    assert first["tags"] != second["tags"]
