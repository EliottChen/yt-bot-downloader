# Music bot

A local bot that downloads songs from YouTube based on a list. An LLM running on llama.cpp finds the right video (function calling), then yt-dlp downloads the audio as mp3.

Only use it for music you have the rights to and for personal use.

## Dependencies

| Dependency | Purpose | Link |
|---|---|---|
| Python 3.9+ | Runs the script | https://www.python.org/downloads/ |
| `openai` | Client for the llama-server API | https://pypi.org/project/openai/ |
| `yt-dlp` | Search and download | https://github.com/yt-dlp/yt-dlp |
| ffmpeg | mp3 conversion | https://ffmpeg.org/download.html |
| deno | JS runtime required by yt-dlp for YouTube | https://deno.com/ |
| llama.cpp | Local model server | https://github.com/ggml-org/llama.cpp |
| An *instruct* GGUF model with tool support | Picks the video and calls the functions | https://huggingface.co/bartowski/Qwen2.5-7B-Instruct-GGUF (Q4_K_M, ~4.5 GB) |

Install these tools for your system. The Python packages (`openai`, `yt-dlp`) are installed with pip, see the venv section below.

## Usage

### Launch via bash scripts
Feel free to use songs.txt as parameter or something else, or let it empty to input your songs list directly to the command line

#### MacOS
```bash
# Run chmode once if you got a permission denied log
chmod +x run.sh 
./run.sh songs.txt
```

#### Windows
```bash
.\run.ps1 songs.txt
```

### Launch manually
**1. Start the server (terminal 1)**

```bash
# -hf downloads the model on first run, --jinja is required for tool calling
llama-server -hf bartowski/Qwen2.5-7B-Instruct-GGUF:Q4_K_M --jinja -c 8192 --port 8080
```

Wait for "server is listening" (or run `curl http://localhost:8080/health`).

**2. Start the bot (terminal 2)**

```bash
python music_bot.py songs.txt   # one song per line, e.g. "Daft Punk - Veridis Quo"
python music_bot.py             # or paste a list, finish with an empty line
```

The mp3 files are saved in the `music/` folder. Each line is handled in an independent conversation, and a failure doesn't interrupt the batch. Ctrl+C stops cleanly.

## macOS: virtual environment (`.venv`)

With a brew-installed Python, a global `pip install` is refused (`externally-managed-environment`), so a venv is required.

```bash
# Once, in the project folder
python3 -m venv .venv
source .venv/bin/activate
pip install openai yt-dlp
```

In every new terminal, reactivate it before running the bot:

```bash
source .venv/bin/activate   # prompt shows (.venv)
python music_bot.py songs.txt
```

Shortcut without activating: `.venv/bin/python music_bot.py songs.txt`. To leave the venv: `deactivate`.

## Troubleshooting

- **`ModuleNotFoundError`**: the venv isn't activated, or the packages were installed elsewhere. Use `python3 -m pip install openai yt-dlp`.
- **"No supported JavaScript runtime" warning**: install deno (https://deno.com/).
- **Wrong video downloaded**: check the `music/` folder. A small model can make mistakes; try a larger model or make the line more precise (artist + title).
- **"no API key is set" warning** when starting the server: harmless as long as the server stays local (`127.0.0.1`).
