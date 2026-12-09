"""Music bot: a local LLM (llama.cpp) searches YouTube and downloads audio via yt-dlp.

Setup:
    pip install openai yt-dlp
    brew install ffmpeg deno   # ffmpeg for mp3 conversion, deno = JS runtime for yt-dlp
    llama-server -m your-model.gguf --jinja -c 8192 --port 8080

Usage:
    python music_bot.py songs.txt   # one song per line
    python music_bot.py             # paste a list, finish with an empty line
"""
import json
import sys
from pathlib import Path

import yt_dlp
from openai import OpenAI

# llama-server exposes an OpenAI-compatible API
client = OpenAI(base_url="http://localhost:8080/v1", api_key="not-needed")
MUSIC_DIR = "music"
MAX_TURNS = 10  # hard cap on LLM <-> tool round trips per song


def search_youtube(query: str, limit: int = 5) -> list[dict]:
    """Search YouTube without downloading anything, return lightweight results."""
    opts = {"quiet": True, "extract_flat": True}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(f"ytsearch{limit}:{query}", download=False)
    return [
        {
            "title": e.get("title"),
            "channel": e.get("channel"),
            "duration_s": e.get("duration"),
            "url": e.get("url"),
        }
        for e in info["entries"]
    ]


def download_audio(url: str) -> dict:
    """Download the audio track of a video as mp3 into MUSIC_DIR."""
    opts = {
        "format": "bestaudio/best",
        "outtmpl": f"{MUSIC_DIR}/%(artist,uploader)s - %(title)s.%(ext)s",
        "quiet": True,
        "remote_components": ["ejs:github"],  # JS challenge solver, used with deno
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"},
            {"key": "FFmpegMetadata"},
        ],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    return {"status": "ok", "title": info.get("title")}


FUNCTIONS = {"search_youtube": search_youtube, "download_audio": download_audio}

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_youtube",
            "description": "Search YouTube for a song and return candidate videos.",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "download_audio",
            "description": "Download the audio of one YouTube video URL as mp3.",
            "parameters": {
                "type": "object",
                "properties": {"url": {"type": "string"}},
                "required": ["url"],
            },
        },
    },
]

SYSTEM = (
    "You are an autonomous batch downloader. Nobody can answer you: NEVER ask the user "
    "a question and never ask for confirmation. Search with the plain query 'artist title' "
    "(no extra words like 'official audio'). Then call download_audio exactly once with "
    "the first result whose title best matches the requested song. Prefer the original "
    "version over remixes, slowed, sped up, covers, live or fanmade uploads, but only if "
    "such an original is in the results; otherwise just take the closest match. Do not be "
    "strict about the channel name. Only reply 'NOT FOUND' if the search returned no "
    "results at all. Never repeat the same search query twice."
)


def run(user_request: str) -> None:
    # Fresh context for every song: keeps small local models from saturating
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": user_request},
    ]
    seen_queries: set[str] = set()  # code-side guard against repeated searches
    downloaded = False

    for _ in range(MAX_TURNS):
        resp = client.chat.completions.create(
            model="local", messages=messages, tools=TOOLS, temperature=0.2
        )
        msg = resp.choices[0].message
        messages.append(msg.model_dump(exclude_none=True))

        if not msg.tool_calls:  # no more tool calls: final answer
            print(msg.content)
            if not downloaded:
                print("[!] Nothing was downloaded for this song.")
            return

        for call in msg.tool_calls:
            try:
                args = json.loads(call.function.arguments)
                print(f"-> {call.function.name}({args})")
                if call.function.name == "search_youtube":
                    query = args.get("query", "")
                    if query in seen_queries:
                        raise ValueError("Query already used. Change it or report failure.")
                    seen_queries.add(query)
                result = FUNCTIONS[call.function.name](**args)
                if call.function.name == "download_audio":
                    downloaded = True
            except Exception as exc:  # let the model see the error and retry
                result = {"error": str(exc)}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result, ensure_ascii=False),
                }
            )

    print(f"Stopped: no final answer after {MAX_TURNS} turns.")


def read_songs() -> list[str]:
    # Mode 1: python music_bot.py songs.txt (one song per line)
    if len(sys.argv) > 1:
        lines = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
    else:
        # Mode 2: paste a list, finish with an empty line
        print("Paste your songs (one per line), empty line to finish:")
        lines = []
        try:
            while (line := input()).strip():
                lines.append(line)
        except (EOFError, KeyboardInterrupt):
            pass
    return [line.strip() for line in lines if line.strip()]


def main() -> None:
    songs = read_songs()
    for i, song in enumerate(songs, 1):
        print(f"\n=== [{i}/{len(songs)}] {song} ===")
        try:
            run(song)
        except KeyboardInterrupt:
            print("Interrupted.")
            break
        except Exception as exc:  # one failing song must not stop the batch
            print(f"Failed: {exc}")


if __name__ == "__main__":
    main()