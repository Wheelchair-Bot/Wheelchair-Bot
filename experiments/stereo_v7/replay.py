"""Compare each complete v7 camera-clock replay to the published v6 session."""

from __future__ import annotations

import json
import wave
from pathlib import Path

from experiments.stereo_v4 import replay as v4
from experiments.stereo_v5 import replay as v5
from experiments.stereo_v6 import replay as v6
from wheelchair.live import stereo
from wheelchair.live.speech import RATE, load_clip

HERE = Path(__file__).resolve().parent
ROOT = Path("dist/stereo-v7")
RESULTS = HERE / "results"
ARCHIVE = HERE.parents[1] / "media/stereo-v6/audio"


def warnings(scene):
    return [e for e in scene["events"] if "index" in e]


def preview(root, before, after):
    """Copy the first warning from each newly speaking replay, preserving the opening once."""
    silent = {s["name"] for s in before if not warnings(s)}
    gained = [s for s in after if s["name"] in silent and warnings(s)]
    gained.sort(key=lambda s: warnings(s)[0]["start"])
    transcript = []
    with wave.open(str(root / "new-warnings.wav"), "wb") as output:
        output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for scene in gained:
            name = scene["name"]
            event = warnings(scene)[0]
            if not event["complete"]:
                raise ValueError(f"Interrupted first warning in {name}")
            with wave.open(str(root / "audio" / f"{name}.wav")) as source:
                pcm = source.readframes(source.getnframes())
            # Event times are rounded to 0.1 ms. Find the exact rendered sample.
            cue = event["cue"]
            clip = load_clip(stereo.StereoAlerts.CLIP_NAMES.get(cue, cue))
            start = round(RATE * event["start"])
            sample = next(
                i
                for i in range(max(0, start - 3), start + 4)
                if pcm[2 * i : 2 * i + len(clip)] == clip
            )
            words = stereo.WORDS[event["cue"]]
            first_sample = sample
            if not transcript:
                opening = load_clip(stereo.OPENING)
                if not pcm.startswith(opening) or any(pcm[len(opening) : 2 * sample]):
                    raise ValueError(
                        "Expected the test notice and silence before the first warning"
                    )
                first_sample = 0
                words = stereo.WORDS[stereo.OPENING] + " " + words
            else:
                output.writeframes(bytes(RATE))  # Half a second between separate scenes.
            transcript.append(
                dict(
                    name=name,
                    title=scene["title"],
                    start=round(output.tell() / RATE, 4),
                    words=words,
                    source_s=event["start"],
                )
            )
            output.writeframes(pcm[2 * first_sample : 2 * sample + len(clip)])
    (root / "preview.json").write_text(json.dumps(transcript, indent=2) + "\n")
    return transcript


def run(folder=RESULTS, root=ROOT):
    before, old = v5.baseline(root, folder=v6.RESULTS, archive=ARCHIVE, scheduler=v4.V6Alerts)
    data = {name: v4.load(name, folder) for name in v5.SCENES}
    v5.compare(old, data)
    after = [
        v5.trace(name, rows, root / "audio", scheduler=stereo.StereoAlerts)
        for name, rows in data.items()
    ]
    groups, diagnoses = v5.save_comparison(folder, ("v6", before, old), ("v7", after, data))
    return groups, diagnoses, preview(root, before, after)


if __name__ == "__main__":
    groups, diagnoses, transcript = run()
    for version, report in groups["all"].items():
        print(version, report["speech"], report["close_errors"])
        print(report["edge_outcomes"])
    print(transcript)
