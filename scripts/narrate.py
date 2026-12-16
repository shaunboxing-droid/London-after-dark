"""Build the optional London After Dark recordings from the app's own script."""

import http.client
import json
import os
from pathlib import Path
import re
import sys

VOICE = "auq43ws1oslv0tO4BDa7"  # Adam Stone
BATCH = "Batch 01-19"
CHECK = "Check only"
OUTPUT = Path("recordings")


def scripts():
    html = Path("index.html").read_text(encoding="utf-8")
    raw = html.split('<script type="application/json" id="walk">', 1)[1].split("</script>", 1)[0]
    walk = json.loads(raw)
    if len(walk) != 20:
        raise ValueError("Expected a welcome, 18 stops and an ending.")
    chapters = {}
    for i, entry in enumerate(walk):
        text = entry["script"]
        if not isinstance(text, str) or not text.strip() or len(text) > 4500:
            raise ValueError(f"Track {i:02} needs 1 to 4500 characters.")
        if entry["words"] != len(text.split()):
            raise ValueError(f"Check the word count for track {i:02}.")
        chapters[f"{i:02}"] = text
    return chapters


def settings():
    model = os.environ.get("MODEL", "eleven_v4_turbo")
    if model not in {"eleven_v4_turbo", "eleven_v4"}:
        raise ValueError("Choose one of the listed models.")
    data = {"model_id": model, "language_code": "en"}
    voice = {}
    for field, param in (("STABILITY", "stability"), ("SIMILARITY", "similarity_boost"),
                         ("STRENGTH", "clone_strength")):
        value = os.getenv(field, "").strip()
        if value:
            if not re.fullmatch(r"[0-9]{1,3}", value) or int(value) > 100:
                raise ValueError(f"Enter a whole number from 0 to 100 for {field}, or leave blank.")
            voice[param] = int(value) / 100
    if voice:
        data["voice_settings"] = voice
    return data


def request_track(key, data):
    api = http.client.HTTPSConnection("api.elevenlabs.io", timeout=120)
    path = "/v1/text-to-speech/" + VOICE + "?output_format=mp3_44100_128"
    try:
        api.request("POST", path, body=json.dumps(data).encode("utf-8"),
                    headers={"xi-api-key": key, "Accept": "audio/mpeg",
                             "Content-Type": "application/json"})
        reply = api.getresponse()
        if reply.status != 200:
            detail = reply.read(8192).decode("utf-8", errors="replace").replace(key, "[REDACTED]")
            print("ElevenLabs response:", repr(detail))
            hint = {
                400: "Check the key, voice, model and optional settings.",
                401: "Check the Actions secret, Text to Speech permission and quota.",
                402: "Check your ElevenLabs balance and subscription.",
                403: "Check the plan and access to Adam Stone and Text to Speech.",
                404: "Check that Adam Stone is in My Voices for this workspace.",
                422: "Check the model and voice settings. Try a blank clone strength.",
                429: "Check rate limits and usage before trying again.",
            }.get(reply.status, "Check ElevenLabs history and usage.")
            raise RuntimeError(f"ElevenLabs returned HTTP {reply.status}. {hint}")
        cost = reply.getheader("character-cost") or ""
        mp3 = reply.read()
    except (http.client.HTTPException, OSError) as error:
        raise RuntimeError("Connection interrupted. The track may already be billed.") from error
    finally:
        api.close()
    if len(mp3) < 4096 or not (mp3.startswith(b"ID3") or
                              (mp3[0] == 255 and mp3[1] & 224 == 224)):
        raise RuntimeError("No usable MP3 returned.")
    return mp3, cost if re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", cost) else "Unreported"


def summary(line):
    print(line, flush=True)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            print(line, file=out)


def main():
    key = os.environ.pop("XI_KEY", "").strip()
    chapter = os.getenv("CHAPTER", CHECK)
    chapters = scripts()
    if chapter == CHECK:
        summary("## London After Dark · Script check\n\nNo request sent. No credits used.\n")
        summary("| Track | Words | Characters |\n| --- | ---: | ---: |")
        for number, text in chapters.items():
            summary(f"| {number} | {len(text.split())} | {len(text)} |")
        total = sum(map(len, chapters.values()))
        summary(f"\nAll tracks: {total:,} characters. Batch 01–19: {total-len(chapters['00']):,}.")
        return
    if os.getenv("GITHUB_RUN_ATTEMPT", "1") != "1":
        raise ValueError("Re-run disabled to avoid repeat charges. Start a new run for missing tracks.")
    if chapter == BATCH:
        start = os.getenv("START_AT", "").strip() or "01"
        if not re.fullmatch(r"(?:0?[1-9]|1[0-9])", start):
            raise ValueError("Start the batch at a track from 01 through 19.")
        selected = [f"{i:02}" for i in range(int(start), 20)]
    elif chapter in chapters:
        selected = [chapter]
    else:
        raise ValueError("Select a track, batch or script check.")

    payload = settings()
    if not re.fullmatch(r"[!-~]+", key):
        raise ValueError("Check the repository Actions secret ELEVENLABS_API_KEY.")
    OUTPUT.mkdir(exist_ok=True)
    if any(OUTPUT.glob("*.mp3")):
        raise ValueError("Use an empty recordings directory to avoid overwriting previous tracks.")
    summary(f"## Adam Stone · {payload['model_id']}\n")
    summary(f"Tracks {selected[0]} to {selected[-1]} · {sum(len(chapters[n]) for n in selected):,} characters")
    summary("\n| MP3 | Characters | Reported cost |\n| --- | ---: | ---: |")
    for number in selected:
        text = chapters[number]
        try:
            audio, cost = request_track(key, {**payload, "text": text})
            temporary = OUTPUT / (number + ".part")
            temporary.write_bytes(audio)
            temporary.rename(OUTPUT / (number + ".mp3"))
        except (RuntimeError, OSError) as error:
            summary(f"\n**Stopped at {number}.** No automatic retries. Check ElevenLabs history "
                    "and usage first. Download any completed tracks under Artifacts. "
                    "Start a new run at the first missing track to avoid paying twice.")
            raise RuntimeError(f"Track {number}. {error}") from error
        summary(f"| {number}.mp3 | {len(text)} | {cost} |")
    summary("\nDownload the recordings under **Artifacts** within seven days. "
            "Check ElevenLabs usage for the actual charge.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError, IndexError) as exc:
        sys.exit(f"::error::{exc}")
