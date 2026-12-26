# Indoor model replay on a comma 3X or four

[Interactive results](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-results.html) · [Download the replay kit (ZIP, 218 MB)](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-replay.zip) · [Listen to the 25-second voice preview](https://wheelchair-bot.github.io/Wheelchair-Bot/Recorded-cues.mp3)

**Recorded test only. Keep the device on a stationary bench away from vehicles and powered chairs. Never follow these predictions for travel.** No hardware has been validated. This test does not open a camera, connect to the chair or run a service. It uses six selected examples from comma's office recording.

Transfer `Indoor-replay.zip` once to a compatible development device with AGNOS, openpilot, CPython 3.11 or 3.12, NumPy, and sounddevice or aplay. Use a verified device and [comma's SSH guide](https://docs.comma.ai/how-to/connect-to-comma/). Keep at least 600 MB free for the transfer and extraction. Use a fresh folder. Start at a comfortable speaker volume.

```sh
python3 -m zipfile -e Indoor-replay.zip indoor-test
cd indoor-test/Indoor-replay
sh run.sh
```

The launcher checks the device identity and offroad flag. Stop with Ctrl+C. If the checks fail, leave the device disconnected. Run `sh run.sh --count 1` for just the first example. No network, laptop or additional sensor is needed during replay. No files are uploaded. To compare runtimes save the printed timings, device model, software version and whether each cue was audible. Keep identifiers out of any shared results.

Both models run locally on resized recorded frames. The model timings exclude camera capture, image resize, I/O and speech. The six examples were chosen to exercise the clips. A depth band takes priority. Otherwise a predicted direction is voiced only when it matches the stored movement category, and the last mismatch plays an uncertainty cue. A live system would lack both the future goal frame and that comparison. This playback cannot establish obstacle distance, clearance, direction accuracy or real-time performance.

With a desktop Python 3.11 environment containing NumPy and ONNX Runtime, run `python replay.py` in the extracted directory to print the results silently. Use `python replay.py --render test.wav` to write a new preview.
