# My Jarvis setup
1. Install: uv sync --extra desktop --extra voice --group desktop-native
2. Spotify: uv pip install spotipy, then set SPOTIFY_CLIENT_ID to your own app's ID
3. Model: ollama pull qwen3.5:4b
4. Speech: jarvis config set speech.language en / speech.model small / speech.compute_type int8
5. Talk-over: set JARVIS_BARGE=100000 to turn it off when using speakers
6. Run: uv run jarvis chat -e ollama -m qwen3.5:4b --agent simple --voice
