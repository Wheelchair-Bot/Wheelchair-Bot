# Practice demo and film

- [Wheelchair-Bot.html](Wheelchair-Bot.html) is a standalone offline build. Download and open the file in a browser. [Source](../sim/app.js) and [build instructions](../README.md#development) are included.
- [Wheelchair-Bot.mp4](Wheelchair-Bot.mp4) is a 38-second, 1920 × 1080 film at 24 frames per second with stereo narration, example cues, original music and visible captions. A separate [SRT transcript](Wheelchair-Bot.srt) is available. Avoid displaying both sets of captions at once.
- [The preview](practice.png) shows the browser app at the start of the living room demo.
- [Indoor stereo recordings and speech](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3) include the uncut replay audio, original ETH3D still pairs and a [12-second preview](indoor-stereo/Indoor-stereo-preview.mp3). These assets and the derived report in `indoor-stereo/` are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). See [source credits and rebuild steps](../experiments/indoor_stereo/README.md#publish-a-reviewed-web-report).
- [Road stereo replay results (v2)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html) include a second-by-second exposure comparison and [seven spoken warning previews](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings). The [offline report](stereo/Stereo-replay.html) embeds all audio. The [MP3](stereo/Stereo-replay.mp3) and [WAV](stereo/Stereo-replay.wav) start with the test notice and preserve each updated clip in order. The report also compares the original interrupted warning with the new playback.
- [Standalone stereo testing kit v3](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.zip?v=3) uses both forward cameras on an isolated comma 3X or four. [Print the calibration board](../examples/stereo/board.svg), [hear the prompts](stereo/Stereo-voice.mp3) and [read the bench guide](../docs/stereo.md).
- [Standalone comma testing kit](Wheelchair-Bot-comma.zip) includes the detector, ARM64 runtimes and [bench guide](../docs/standalone.md). The [14-second voice preview](Comma-camera-prompts.wav) plays all six camera prompts, including both possible endings.
- [Interactive indoor results](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-results.html) compare recorded turns and depth estimates. The [25-second replay preview](indoor/Recorded-cues.mp3) is also available in [WAV](indoor/Recorded-cues.wav). See the [replay guide](../experiments/indoor/README.md) for the separate 218 MB offline kit.
- [Spoken warning preview](bench-warnings.wav) plays the five bench cues, ending with a simulated loss of camera data.
- [Linux testing kit](Wheelchair-Bot-bench.zip) includes the same recording, the Python receiver, dependencies list, setup guide and blank measurement templates for both chairs. See [stationary testing limits](../docs/live-depth.md).

The 3D room, furnishings, chair and camera animation are generated in code. The video uses the simulator's motion engine with selected viewpoints, time compression and enlarged controls for legibility. It depicts simulated behavior. The spoken clips, narration and instrumental backing were generated with OpenAI Sound. The browser contains the English cue clips and no music. Three.js license information is embedded in the standalone HTML.

## GitHub Pages

[The live simulator and video](https://wheelchair-bot.github.io/Wheelchair-Bot/) share a page. The hosted build adds a video dialog, a transcript and the **P** shortcut. The video loads on demand. Opening it pauses simulation and voice guidance.

From the repository root, run `npm --prefix sim run pages` after installing the dependencies below. Run `npm --prefix sim run smoke:pages` to check the hosted build locally. Append `-- https://wheelchair-bot.github.io/Wheelchair-Bot/` to test the public site instead.

Publish the contents of `dist/pages/` to the separate `gh-pages` branch, including the generated `.github/workflows/pages.yml`. The [Pages workflow](../.github/workflows/pages.yml) retrieves the [indoor replay](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/indoor-replay-v1) and [stereo kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v3) from GitHub releases. It checks both archives and their SHA-256 digests before publishing them alongside the static files. Only `gh-pages` deploys. All previews, transcripts and download links are available in **Help**.

For the paired camera replay, follow the [stereo experiment instructions](../experiments/stereo/README.md#reproduce-from-the-repository-root). Copy only `Stereo-replay.html`, `Stereo-replay.mp3` and `Stereo-replay.wav` from the experiment output to `media/stereo/` and rebuild Pages. Leave all recording files, device logs and image caches out of the public build.

For a stereo kit update, [build the kit](../docs/stereo.md#implementation-and-rebuild), publish the ZIP in a new versioned release and update the tag in the workflow. Copy the WAV and matching MP3 to `media/stereo/`. Update `media/stereo/Wheelchair-Bot-stereo.sha256` with the ZIP, board, prompt audio, replay report and both replay audio files using their published filenames. Refresh the same checksums whenever replay files change. The build copies `examples/stereo/board.svg` as `Stereo-checkerboard.svg`. Deployment checks that the public board and WAV match the ones in the ZIP.

For a replay update, follow the [reproduction guide](../experiments/indoor/REPRODUCE.md). Copy the report and both audio formats to `media/indoor/`. Publish the ZIP as `Indoor-replay.zip` in a new versioned release. Update the release tag in the workflow and the digest in `media/indoor/Indoor-replay.sha256` together before building Pages. Keep the large ZIP out of Git.

To update the standalone kit, follow the [build instructions](../docs/navigation-models.md#build-the-offline-package), copy `Wheelchair-Bot-comma.zip` and `Comma-camera-prompts.wav` from `dist/` to `media/` together, then rebuild and check Pages.

## Rebuilding the visuals

With Node 22, Chromium installed through Playwright, and FFmpeg available, start in the repository root.

```sh
npm --prefix sim ci
cd sim
npx playwright install chromium
cd ..
npm --prefix sim run film -- --preview
npm --prefix sim run film
```

Previews go to `dist/thumbs`. The full run writes 912 JPEG frames to `dist/frames` and updates the SRT. Set `WORKERS=1` on constrained machines. The renderer can resume a partial run. When changing shots, move the prior frames directory aside before rendering again.

The delivered film includes the finished audio mix. The following command keeps it intact when rebuilding the visuals. If you retime a scene, adjust both the audio and captions.

```sh
ffmpeg -framerate 24 -i dist/frames/%04d.jpg -i media/Wheelchair-Bot.mp4 \
  -map 0:v:0 -map 1:a:0 -t 38 \
  -vf scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
  -c:v libx264 -crf 17 -preset medium -c:a copy -movflags +faststart dist/new-film.mp4
```
