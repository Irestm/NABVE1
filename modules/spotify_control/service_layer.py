from __future__ import annotations

from core.i18n import t
from modules.media_control import messages as media_msg
from modules.spotify_control import api_client
from modules.spotify_control import messages as msg


async def search_and_play(query: str) -> str:
    track = await api_client.search_track(query)
    if track is None:
        return t(msg.NOT_FOUND, query=query)
    await api_client.play(track.uri)
    return t(msg.PLAYING_TRACK, artist=track.artist, track=track.name)


async def pause() -> str:
    await api_client.pause()
    return t(media_msg.PAUSED)


async def resume() -> str:
    await api_client.resume()
    return t(media_msg.RESUMED)


async def next_track() -> str:
    await api_client.next_track()
    return t(msg.NEXT_TRACK)


async def previous_track() -> str:
    await api_client.previous_track()
    return t(msg.PREVIOUS_TRACK)


async def set_volume(percent: int) -> str:
    await api_client.set_volume(percent)
    return t(media_msg.VOLUME, percent=percent)


async def now_playing() -> str:
    state = await api_client.get_playback_state()
    if state is None:
        return t(media_msg.NOTHING_PLAYING)
    current = msg.NOW_PLAYING if state.is_playing else msg.NOW_PAUSED
    return t(current, artist=state.artist, track=state.track_name)


async def has_session() -> bool:
    """Whether Spotify has anything loaded at all (playing or paused) —
    used by modules.media_control to decide whether a bare "продолжи"/
    "следующее" should act on Spotify. Best-effort: any failure (not
    connected, expired token, network) just means "nothing here", not an
    error the coordinator needs to surface."""
    try:
        state = await api_client.get_playback_state()
    except Exception:
        return False
    return state is not None


async def is_active() -> bool:
    """Whether Spotify is actually making sound right now — used by
    modules.media_control to decide which service a bare "пауза" should
    act on. Same best-effort-false-on-any-failure reasoning as
    has_session()."""
    try:
        state = await api_client.get_playback_state()
    except Exception:
        return False
    return state is not None and state.is_playing
