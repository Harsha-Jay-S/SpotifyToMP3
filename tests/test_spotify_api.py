from __future__ import annotations

import time
from pathlib import Path
from typing import Generator

import pytest
import requests_mock as rm

from core import (
    parse_spotify_url,
    _norm_text,
    _is_unknown_genre,
    fetch_oembed,
    spotify_credentials,
    fetch_spotify_token,
    _spotify_get,
    fetch_itunes_genre,
    _track_info_from_api,
    fetch_spotify_track_info,
    fetch_spotify_search_tracks,
    spotify_type_label,
    _TOKEN_CACHE,
)


@pytest.fixture(autouse=True)
def reset_token_cache() -> Generator[None, None, None]:
    _TOKEN_CACHE["value"] = ""
    _TOKEN_CACHE["expires_at"] = 0.0
    yield


@pytest.fixture
def mock_token(mock_requests: rm.Mocker) -> str:
    mock_requests.post(
        "https://accounts.spotify.com/api/token",
        json={"access_token": "fake_token_abc", "expires_in": 3600},
    )
    return "fake_token_abc"


class TestParseSpotifyUrl:
    def test_valid_track_url(self) -> None:
        result = parse_spotify_url("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT")
        assert result == ("track", "4cOdK2wGLETKBW3PvgPWqT")

    def test_valid_album_url(self) -> None:
        result = parse_spotify_url("https://open.spotify.com/album/1q2x0OoD7FCnp4cXxRs6EF")
        assert result == ("album", "1q2x0OoD7FCnp4cXxRs6EF")

    def test_valid_playlist_url(self) -> None:
        result = parse_spotify_url("https://open.spotify.com/playlist/37i9dQZF1DXcBWIGoYBM5M")
        assert result == ("playlist", "37i9dQZF1DXcBWIGoYBM5M")

    def test_valid_artist_url(self) -> None:
        result = parse_spotify_url("https://open.spotify.com/artist/1dfeR4HaWDbWqFHLkxsg1d")
        assert result == ("artist", "1dfeR4HaWDbWqFHLkxsg1d")

    def test_with_query_params(self) -> None:
        result = parse_spotify_url("https://open.spotify.com/track/4cOdK2wGLETKBW3PvgPWqT?si=abc123")
        assert result == ("track", "4cOdK2wGLETKBW3PvgPWqT")

    def test_invalid_url(self) -> None:
        assert parse_spotify_url("https://example.com/track/abc") is None

    def test_garbage_string(self) -> None:
        assert parse_spotify_url("not a url") is None

    def test_empty_string(self) -> None:
        assert parse_spotify_url("") is None


class TestNormText:
    def test_lowercases_and_strips_non_alphanumeric(self) -> None:
        assert _norm_text("Hello, World!") == "helloworld"

    def test_numbers_preserved(self) -> None:
        assert _norm_text("Song 123") == "song123"

    def test_unicode_stripped(self) -> None:
        assert _norm_text("Café-Füße") == "caffe"


class TestIsUnknownGenre:
    def test_none_is_unknown(self) -> None:
        assert _is_unknown_genre(None)

    def test_empty_string_is_unknown(self) -> None:
        assert _is_unknown_genre("")

    def test_dash_genre(self) -> None:
        assert _is_unknown_genre("—")

    def test_literal_unknown(self) -> None:
        assert _is_unknown_genre("unknown")

    def test_literal_none_lowercase(self) -> None:
        assert _is_unknown_genre("none")

    def test_valid_genre(self) -> None:
        assert not _is_unknown_genre("Pop")

    def test_case_insensitive(self) -> None:
        assert _is_unknown_genre("UNKNOWN")


class TestFetchOembed:
    def test_returns_json_on_success(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get(
            "https://open.spotify.com/oembed",
            json={"title": "Test Song", "author_name": "Test Artist"},
        )
        result = fetch_oembed("https://open.spotify.com/track/abc")
        assert result is not None
        assert result["title"] == "Test Song"

    def test_returns_none_on_http_error(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get("https://open.spotify.com/oembed", status_code=404)
        assert fetch_oembed("https://open.spotify.com/track/abc") is None

    def test_returns_none_on_exception(self) -> None:
        assert fetch_oembed("https://open.spotify.com/track/abc") is None


class TestSpotifyCredentials:
    def test_returns_tuple_when_both_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SPOTIPY_CLIENT_ID", "my_id")
        monkeypatch.setenv("SPOTIPY_CLIENT_SECRET", "my_secret")
        creds = spotify_credentials()
        assert creds == ("my_id", "my_secret")

    def test_returns_none_when_missing(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("SPOTIPY_CLIENT_ID", raising=False)
        monkeypatch.delenv("SPOTIPY_CLIENT_SECRET", raising=False)
        assert spotify_credentials() is None

    def test_returns_none_when_only_one_set(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("SPOTIPY_CLIENT_ID", "my_id")
        monkeypatch.delenv("SPOTIPY_CLIENT_SECRET", raising=False)
        assert spotify_credentials() is None


class TestFetchSpotifyToken:
    def test_uses_cache_when_valid(self, mock_requests: rm.Mocker) -> None:
        _TOKEN_CACHE["value"] = "cached_token"
        _TOKEN_CACHE["expires_at"] = time.time() + 3600
        token = fetch_spotify_token()
        assert token == "cached_token"

    def test_fetches_new_when_cache_expired(self, mock_spotify_creds: None, mock_requests: rm.Mocker) -> None:
        _TOKEN_CACHE["value"] = ""
        _TOKEN_CACHE["expires_at"] = 0.0
        mock_requests.post(
            "https://accounts.spotify.com/api/token",
            json={"access_token": "new_token", "expires_in": 3600},
        )
        token = fetch_spotify_token()
        assert token == "new_token"

    def test_returns_none_when_no_creds(self) -> None:
        assert fetch_spotify_token() is None

    def test_returns_none_on_api_error(self, mock_spotify_creds: None, mock_requests: rm.Mocker) -> None:
        mock_requests.post("https://accounts.spotify.com/api/token", status_code=401)
        assert fetch_spotify_token() is None


class TestSpotifyGet:
    def test_returns_json_on_success(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get(
            "https://api.spotify.com/v1/tracks/abc",
            json={"id": "abc", "name": "Test Track"},
        )
        result = _spotify_get("/v1/tracks/abc", "fake_token")
        assert result == {"id": "abc", "name": "Test Track"}

    def test_returns_none_on_error(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get("https://api.spotify.com/v1/tracks/abc", status_code=500)
        assert _spotify_get("/v1/tracks/abc", "fake_token") is None


class TestFetchItunesGenre:
    def test_returns_genre_on_match(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get(
            "https://itunes.apple.com/search",
            json={
                "results": [
                    {"trackName": "Test Song", "artistName": "Test Artist", "primaryGenreName": "Pop"},
                ]
            },
        )
        result = fetch_itunes_genre("Test Song", "Test Artist")
        assert result == "Pop"

    def test_returns_none_on_no_results(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get(
            "https://itunes.apple.com/search",
            json={"results": []},
        )
        assert fetch_itunes_genre("Unknown Song") is None

    def test_returns_none_on_api_failure(self, mock_requests: rm.Mocker) -> None:
        mock_requests.get("https://itunes.apple.com/search", status_code=503)
        assert fetch_itunes_genre("Test Song") is None

    def test_returns_none_for_empty_title(self) -> None:
        assert fetch_itunes_genre("") is None


class TestTrackInfoFromApi:
    def test_full_track_data(self) -> None:
        track = {
            "name": "Test Song",
            "artists": [{"name": "Test Artist"}],
            "album": {
                "name": "Test Album",
                "images": [{"url": "https://example.com/art.jpg"}],
                "release_date": "2024-01-15",
            },
            "duration_ms": 240000,
            "popularity": 75,
            "explicit": True,
            "track_number": 3,
            "disc_number": 1,
            "external_urls": {"spotify": "https://open.spotify.com/track/abc"},
        }
        info = _track_info_from_api(track, "Pop")
        assert info["title"] == "Test Song"
        assert info["artist"] == "Test Artist"
        assert info["album"] == "Test Album"
        assert info["year"] == "2024"
        assert info["genre"] == "Pop"
        assert info["duration"] == "4:00"
        assert info["popularity"] == "75"
        assert info["explicit"] == "Yes"
        assert info["art"] == "https://example.com/art.jpg"
        assert info["track_number"] == "3"
        assert info["spotify_url"] == "https://open.spotify.com/track/abc"

    def test_minimal_data(self) -> None:
        track = {"name": "Minimal"}
        info = _track_info_from_api(track)
        assert info["title"] == "Minimal"
        assert info["artist"] == "—"
        assert info["year"] == "—"
        assert info["genre"] == "—"
        assert info["duration"] == "—"


class TestFetchSpotifyTrackInfo:
    def test_full_flow(self, mock_spotify_creds: None, mock_requests: rm.Mocker) -> None:
        mock_requests.post(
            "https://accounts.spotify.com/api/token",
            json={"access_token": "track_token", "expires_in": 3600},
        )
        mock_requests.get(
            "https://api.spotify.com/v1/tracks/test123",
            json={
                "name": "Track One",
                "artists": [{"name": "Artist One", "id": "artist_1"}],
                "album": {"name": "Album One", "release_date": "2023"},
                "duration_ms": 200000,
            },
        )
        mock_requests.get(
            "https://api.spotify.com/v1/artists/artist_1",
            json={"genres": ["Pop", "Dance"]},
        )
        info = fetch_spotify_track_info("test123")
        assert info is not None
        assert info["title"] == "Track One"
        assert info["genre"] == "Pop, Dance"

    def test_returns_none_without_creds(self, mock_requests: rm.Mocker) -> None:
        assert fetch_spotify_track_info("test123") is None


class TestFetchSpotifySearchTracks:
    def test_returns_results(self, mock_spotify_creds: None, mock_requests: rm.Mocker) -> None:
        mock_requests.post(
            "https://accounts.spotify.com/api/token",
            json={"access_token": "search_token", "expires_in": 3600},
        )
        mock_requests.get(
            "https://api.spotify.com/v1/search",
            json={
                "tracks": {
                    "items": [
                        {"name": "Result 1", "artists": [{"name": "A"}], "album": {"name": "Al"},"duration_ms": 180000},
                        {"name": "Result 2", "artists": [{"name": "B"}], "album": {"name": "Al2"},"duration_ms": 200000},
                    ]
                }
            },
        )
        results = fetch_spotify_search_tracks("test query")
        assert len(results) == 2
        assert results[0]["title"] == "Result 1"

    def test_empty_no_creds(self) -> None:
        assert fetch_spotify_search_tracks("query") == []


class TestSpotifyTypeLabel:
    def test_track_label(self) -> None:
        assert "Track" in spotify_type_label("track")

    def test_album_label(self) -> None:
        assert "Album" in spotify_type_label("album")

    def test_unknown_type(self) -> None:
        assert spotify_type_label("unknown") == "Unknown"
