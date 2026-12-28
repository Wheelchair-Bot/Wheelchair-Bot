"""Compare input ranges and inspect coverage using archived v7 observations.

The fresh sessions below are a separate offline sensitivity check.
They use the original matcher output, never affect the primary run, and make
no change to any camera, fault handling or production speech code.
"""

import json
from collections import Counter
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory

from experiments.edge_bench.replay import close, eligible, located, supported
from experiments.stereo_v4 import replay as v4
from experiments.stereo_v7.replay import RESULTS, warnings
from wheelchair.live import stereo


def separate_session(name, rows, settle_ms, folder):
    """One fresh scheduler per stopped replay, after sustained valid exposure.

    The start uses only timestamps and frame quality. Do not select a start
    from ground truth, depth estimates or later warning success.
    """
    stopped = next(r["index"] for r in rows if r["gate"] == "stop")
    since = stamp_previous = None
    for r in rows[stopped + 1 :]:
        if stamp_previous is not None and r["stamp_ns"] - stamp_previous > 120_000_000:
            since = None
        stamp_previous = r["stamp_ns"]
        if not r["exposed"]:
            since = None
            continue
        stamp = r["stamp_ns"]
        if since is None:
            since = stamp
        if stamp - since < settle_ms * 1_000_000:
            continue
        start = r["index"]
        tail = [
            dict(item, index=i, elapsed_ns=item["stamp_ns"] - stamp)
            for i, item in enumerate(rows[start:])
        ]
        if len(tail) < 2:
            return None
        result = v4.scene(name, tail, folder, alerts_factory=stereo.StereoAlerts)
        events = warnings(result)
        return {
            "second_session_at_s": round(r["elapsed_ns"] / 1e9, 4),
            "stopped_again": result["stop_s"] is not None,
            "started": len(events),
            "completed": sum(e["complete"] for e in events),
            "matched_whole": sum(e["complete"] and e["same_band_throughout"] for e in events),
            "source_indices": [start + e["index"] for e in events],
            "cues": [e["cue"] for e in events],
        }
    return None


def close_runs(rows, events):
    """Consecutive close reference samples. A run need not track a single object."""
    first = None
    for index in range(len(rows) + 1):
        valid = index < len(rows) and close(rows[index]["nearest_mm"])
        if first is not None and (
            not valid or rows[index]["stamp_ns"] - rows[index - 1]["stamp_ns"] > 120_000_000
        ):
            start = rows[first]["elapsed_ns"]
            end = rows[index - 1]["elapsed_ns"]
            cues = [e for e in events if e["band"] == "stereoNear" and first <= e["index"] < index]
            yield {
                "span_ns": end - start,
                "live": any(r["gate"] == "live" for r in rows[first:index]),
                "confirmed": any(close(r["stable_mm"]) for r in rows[first:index]),
                "onset_ms": (rows[cues[0]["index"]]["elapsed_ns"] - start) / 1e6 if cues else None,
                "finished": any(e["complete"] and e["stop"] <= end / 1e9 for e in cues),
            }
            first = None
        if valid and first is None:
            first = index


def run_summary(runs, ms):
    selected = [r for r in runs if r["span_ns"] >= ms * 1_000_000]
    delays = [r["onset_ms"] for r in selected if r["onset_ms"] is not None]
    return {
        "intervals": len(selected),
        "some_live_measurement_time": sum(r["live"] for r in selected),
        "stable_close": sum(r["confirmed"] for r in selected),
        "close_started": len(delays),
        "close_finished_within_interval": sum(r["finished"] for r in selected),
        "median_start_ms_if_spoken": round(median(delays), 1) if delays else None,
    }


def inspect(folder):
    scenes = json.loads((RESULTS / "summary.json").read_text())["scenes"]
    data = {s["name"]: v4.load(s["name"], RESULTS) for s in scenes}
    v4.restore_sessions(data, RESULTS)
    counts = Counter()
    runs = []
    silent_gates, outcomes, new_sessions, edge_onsets = {}, Counter(), {}, []
    for scene in scenes:
        name = scene["name"]
        rows, events = data[name], warnings(scene)
        runs.extend(close_runs(rows, events))
        counts["recordings"] += 1
        counts["pairs"] += len(rows)
        counts["with_speech"] += int(bool(events))
        counts["with_close_reference"] += int(any(close(r["nearest_mm"]) for r in rows))
        counts["with_close_speech"] += int(any(e["band"] == "stereoNear" for e in events))
        gates = Counter()
        for r in rows:
            mm = r["nearest_mm"]
            if mm is None or not 250 <= mm <= 2000:
                continue
            counts["in_range"] += 1
            counts["under_1000"] += int(mm < 1000)
            counts["at_1000"] += int(mm == 1000)
            if events or not close(mm):
                continue
            counts["close_pairs_in_silent"] += 1
            gates[r["gate"]] += 1
            if r["gate"] != "live":
                outcome = r["gate"]
            elif r["raw_mm"] is None:
                outcome = "no_match"
            elif r["stable_mm"] is None:
                outcome = "no_consensus"
            else:
                outcome = "correct_close" if close(r["stable_mm"]) else "farther"
            outcomes[outcome] += 1
        if gates:
            silent_gates[name] = dict(gates)
        for event in events:
            r = rows[event["index"]]
            counts["onsets"] += 1
            counts["below_1m_both"] += int(r["nearest_mm"] < 1000 and r["stable_mm"] < 1000)
            counts[event["band"]] += 1
            sides = [s for s in ("left", "right") if r["dim"] and eligible(r, s)]
            if sides:
                edge_onsets.append(
                    {
                        "name": name,
                        "index": r["index"],
                        "measured_sides": sides,
                        "same_side": any(located(r, s) for s in sides),
                        "local_match": any(supported(r, s) for s in sides),
                    }
                )
        if scene["stop_s"] is not None:
            new_sessions[name] = {
                str(ms): separate_session(name, rows, ms, folder) for ms in (500, 1000, 2000)
            }
    return {
        "primary": dict(counts),
        "continuous_close_intervals_min_ms": {
            str(ms): run_summary(runs, ms) for ms in (500, 1000, 2000)
        },
        "silent_close_outcomes": dict(outcomes),
        "silent_close_gates_by_recording": silent_gates,
        "dim_close_edge_at_warning_start": edge_onsets,
        "separate_session_after_exposure_ms": new_sessions,
    }


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(inspect(Path(tmp)), indent=2, allow_nan=False))
