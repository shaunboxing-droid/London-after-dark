"""Check or record The Lost City of Londinium."""
import http.client
import json
import os
from pathlib import Path
import re
import sys

VOICE = "auq43ws1oslv0tO4BDa7"  # Adam Stone
OUTPUT = Path("londinium-mp3")
CHECK = "Check only"
SETTINGS = {'model_id': 'eleven_v4_turbo', 'language_code': 'en', 'voice_settings': {'stability': 0.5, 'similarity_boost': 0.75, 'clone_strength': 0.0}}


def destination(name):
    # Script numbers 01..38 are separate from app chapter numbers 00..19.
    if name == "01_Introduction":
        return Path("00.mp3")
    if name == "38_Closing":
        return Path("19.mp3")
    _, _, chapter, kind = name.split("_")
    return (Path("directions") if kind == "Directions" else Path(".")) / (chapter + ".mp3")


def scripts():
    items = json.loads(Path("londinium/recordings.json").read_text(encoding="utf-8"))
    names = ["01_Introduction"]
    for stop in range(1, 19):
        names.extend([f"{2*stop:02}_Stop_{stop:02}_Directions",
                      f"{2*stop+1:02}_Stop_{stop:02}_Narration"])
    names.append("38_Closing")
    if [item["name"] for item in items] != names:
        raise ValueError("Expected the 38 Londinium tracks in recording order.")
    tracks = {}
    for item in items:
        name, text = item["name"], item["script"]
        if not isinstance(text, str) or not text.strip() or len(text) > 6500:
            raise ValueError(f"Invalid text or character limit exceeded in {name}.")
        if len(text.split()) != item["words"]:
            raise ValueError(f"Word count mismatch in {name}.")
        tracks[name] = text
    if len(set(tracks.values())) != 38 or len(set(map(destination, tracks))) != 38:
        raise ValueError("Duplicate scripts or destinations.")
    return tracks


def request_track(key, data):
    api = http.client.HTTPSConnection("api.elevenlabs.io", timeout=420)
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
    tracks = scripts()
    mode = os.getenv("MODE", CHECK)
    if mode == CHECK:
        summary("## Londinium · Free script check")
        for name, text in tracks.items():
            summary(f"- {name} → {destination(name)} · {len(text)} characters")
        summary(f"Total: {sum(map(len, tracks.values())):,} characters")
        return
    if mode != "Record" or os.getenv("GITHUB_RUN_ATTEMPT", "1") != "1":
        raise ValueError("Use a new manual run for missing tracks.")
    selection = os.getenv("TRACKS", "").strip()
    match = re.fullmatch(r"([0-9]{1,2})(?:-([0-9]{1,2}))?", selection)
    if not match:
        raise ValueError("Choose a track or range, for example 01 or 02-38.")
    start = int(match[1])
    end = int(match[2] or match[1])
    if not 1 <= start <= end <= 38:
        raise ValueError("Choose an ascending range within 01–38.")
    selected = list(tracks)[start-1:end]
    payload = SETTINGS
    if not re.fullmatch(r"[!-~]+", key):
        raise ValueError("Check the repository Actions secret ELEVENLABS_API_KEY.")
    OUTPUT.mkdir(exist_ok=True)
    if any(OUTPUT.rglob("*.mp3")):
        raise ValueError("Use an empty recordings directory to avoid overwriting previous tracks.")
    (OUTPUT / "directions").mkdir(exist_ok=True)
    summary(f"## Adam Stone · {payload['model_id']}\n")
    summary(f"Tracks {selected[0]} to {selected[-1]} · {sum(len(tracks[n]) for n in selected):,} characters")
    summary("\n| MP3 | Characters | Reported cost |\n| --- | ---: | ---: |")
    for number in selected:
        text = tracks[number]
        try:
            audio, cost = request_track(key, {**payload, "text": text})
            final = OUTPUT / destination(number)
            temporary = final.with_suffix(".part")
            temporary.write_bytes(audio)
            temporary.rename(final)
        except (RuntimeError, OSError) as error:
            summary(f"\n**Stopped at {number}.** No automatic retries. Check ElevenLabs history "
                    "and usage first. Download any completed tracks under Artifacts. "
                    "Start a new run for missing tracks to avoid paying twice.")
            raise RuntimeError(f"Track {number}. {error}") from error
        summary(f"| {destination(number)} | {len(text)} | {cost} |")
    summary("\nDownload the recordings under **Artifacts** within seven days. "
            "Check ElevenLabs usage for the actual charge.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError, OSError, KeyError, IndexError) as exc:
        sys.exit(f"::error::{exc}")

