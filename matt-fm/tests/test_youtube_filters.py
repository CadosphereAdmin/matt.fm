import os
import sys
from unittest.mock import MagicMock

import pytest

MATT_FM_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if MATT_FM_DIR not in sys.path:
    sys.path.insert(0, MATT_FM_DIR)

import datatypes  # noqa: E402
import youtube  # noqa: E402


def _make_video_response(
    title="Valid Indie Song",
    duration="PT3M30S",
    view_count="1234",
    video_id="abc123",
):
    return {
        "items": [
            {
                "id": video_id,
                "snippet": {
                    "publishedAt": "2024-01-01T00:00:00Z",
                    "title": title,
                    "description": "Test description",
                    "channelTitle": "Test Artist",
                    "channelId": "UCtest123",
                    "thumbnails": {
                        "default": {"url": "https://i.ytimg.com/vi/abc123/default.jpg"}
                    },
                },
                "topicDetails": {
                    "topicCategories": ["https://en.wikipedia.org/wiki/Music"]
                },
                "contentDetails": {"duration": duration},
                "statistics": {"viewCount": view_count},
            }
        ]
    }


def _mock_youtube_client(monkeypatch, response):
    client = MagicMock()
    client.videos.return_value.list.return_value.execute.return_value = response
    monkeypatch.setattr(youtube, "get_authenticated_service", lambda _last_auth: client)
    monkeypatch.setattr(youtube.utils, "logPrint", lambda *_args, **_kwargs: None)


def test_default_filters_file_exists_and_loads_expected_filters():
    assert os.path.isfile(youtube.DEFAULT_FILTERS_FILE)
    assert os.path.basename(youtube.DEFAULT_FILTERS_FILE) == "filters.txt"

    filters = youtube.load_song_filters()
    assert filters == ["[free]", "type beat", "ost", "#ai", "ai cover"]


def test_load_song_filters_handles_whitespace_blank_lines_and_case(tmp_path):
    filters_file = tmp_path / "filters.txt"
    filters_file.write_text("\n  [FREE]  \n\nType Beat\n  #AI\n", encoding="utf-8")

    assert youtube.load_song_filters(str(filters_file)) == [
        "[free]",
        "type beat",
        "#ai",
    ]


@pytest.mark.parametrize(
    "filtered_title",
    [
        "[FREE] Chill Lo-Fi Instrumental",
        "Dark Trap Type Beat 2024",
        "Cool Game OST - Main Theme",
        "Synthetic Dreams #AI",
        "Classic Hit (AI Cover)",
    ],
)
def test_get_video_rejects_titles_matching_default_filters(monkeypatch, filtered_title):
    _mock_youtube_client(monkeypatch, _make_video_response(title=filtered_title))
    assert youtube.get_video("abc123") is None


def test_get_video_uses_filters_from_file(monkeypatch, tmp_path):
    custom_filters = tmp_path / "custom_filters.txt"
    custom_filters.write_text("nightcore\n", encoding="utf-8")

    _mock_youtube_client(
        monkeypatch, _make_video_response(title="Some Nightcore Remix")
    )
    assert youtube.get_video("abc123", filters_file=str(custom_filters)) is None

    # Removing the entry from the file allows the song without code changes.
    custom_filters.write_text("", encoding="utf-8")
    _mock_youtube_client(
        monkeypatch, _make_video_response(title="Some Nightcore Remix")
    )
    song = youtube.get_video("abc123", filters_file=str(custom_filters))
    assert isinstance(song, datatypes.Song)
    assert song.title == "Some Nightcore Remix"


def test_get_video_enforces_duration_and_view_count_bounds(monkeypatch):
    _mock_youtube_client(monkeypatch, _make_video_response(duration="PT45S"))
    assert youtube.get_video("abc123") is None

    _mock_youtube_client(monkeypatch, _make_video_response(duration="PT10M1S"))
    assert youtube.get_video("abc123") is None

    _mock_youtube_client(monkeypatch, _make_video_response(view_count="50001"))
    assert youtube.get_video("abc123") is None

    _mock_youtube_client(
        monkeypatch,
        _make_video_response(title="Clean Indie Track", duration="PT3M0S", view_count="50000"),
    )
    song = youtube.get_video("abc123")
    assert isinstance(song, datatypes.Song)
    assert song.title == "Clean Indie Track"
    assert song.duration == 180
