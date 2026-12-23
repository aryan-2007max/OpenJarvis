import os
import time
from pathlib import Path

import spotipy
from spotipy.oauth2 import SpotifyPKCE


def client():
    auth = SpotifyPKCE(
        client_id=os.environ["SPOTIFY_CLIENT_ID"],
        redirect_uri="http://127.0.0.1:8888/callback",
        scope="user-read-playback-state user-modify-playback-state",
        cache_path=str(Path.home() / ".openjarvis" / "spotify_token.json"))
    return spotipy.Spotify(auth_manager=auth)


def play_song(query):
    sp = client()
    from difflib import SequenceMatcher

    title, by, artist = query.rpartition(" by ")
    if not by:
        title, artist = query, ""
    tracks = sp.search(q=title, type="track", limit=10)["tracks"]["items"]

    def like(a, b):
        return SequenceMatcher(None, a.lower(), b.lower()).ratio()

    def score(track):
        name = track["name"].split(" (")[0].split(" - ")[0]
        best = max(like(artist, a["name"]) for a in track["artists"]) if artist else 0
        return 2 * like(title, name) + best

    tracks.sort(key=score, reverse=True)
    if not tracks:
        return f"I could not find {query} on Spotify, sir."
    devices = sp.devices()["devices"]
    if not devices:
        os.startfile("spotify:")
        time.sleep(8)
        devices = sp.devices()["devices"]
    if not devices:
        return "Please open Spotify and ask again, sir."
    pcs = [d for d in devices if d["type"] == "Computer"] or devices
    sp.start_playback(device_id=pcs[0]["id"], uris=[tracks[0]["uri"]])
    return f"Playing {tracks[0]['name']} by {tracks[0]['artists'][0]['name']}, sir."
