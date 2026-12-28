# Practice demo and film

- [Compare all 36 v7 replays](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v7/) or open [the local viewer](stereo-v7/index.html) from the checkout. [Hear the four new warnings](stereo-v7/warnings-preview.mp3) or read the [timed transcript](stereo-v7/warnings-preview.txt). See the [methods and ETH3D credits](../experiments/stereo_v7/README.md). The derived comparison is shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The original tracks come from `stereo-v6/audio/`. After the v7 replay and stress tests, run `python -m experiments.stereo_v7.publish` with FFmpeg installed to refresh the viewer, public assets and checksums. [Mac quick start](../docs/mac.md)
- [Camera and LiDAR comparison](stereo-comparison.html) contains the interactive review, analysis code and findings in one offline file. To refresh it, install Markdown and Beautiful Soup with `python -m pip install markdown beautifulsoup4` and run `python -m experiments.fusion_review.report` from the repository root.

- [Wheelchair-Bot.html](Wheelchair-Bot.html) is a standalone offline build. Download and open the file in a browser. [Source](../sim/app.js) and [build instructions](../README.md#development) are included.
- [Wheelchair-Bot.mp4](Wheelchair-Bot.mp4) is a 38-second, 1920 × 1080 film at 24 frames per second with stereo narration, example cues, original music and visible captions. A separate [SRT transcript](Wheelchair-Bot.srt) is available. Avoid displaying both sets of captions at once.
- [The preview](practice.png) shows the browser app at the start of the living room demo.
- [The v6 comparison](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/) pairs all 36 v5 and v6 replays and explains [why 17 had no distance warning](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v6/#why). Hear [five spoken warnings](stereo-v6/warnings-preview.mp3) or read the [timed transcript](stereo-v6/warnings-preview.txt). The [methods and build instructions](../experiments/stereo_v6/README.md) cover data from ETH3D. The derived comparison is shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- [The v5 comparison](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v5/) pairs all 36 original and updated replays with the reason each warning was started or held. Listen to the [five new warnings](stereo-v5/warnings-preview.mp3) or read the [timed transcript](stereo-v5/warnings-preview.txt). The [methods and build instructions](../experiments/stereo_v5/README.md) cover data from ETH3D. The derived comparison is shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- [The v4 comparison](https://wheelchair-bot.github.io/Wheelchair-Bot/stereo-v4/) includes the original and updated replay tracks, a [12-second preview](stereo-v4/warnings-preview.mp3) and [timed transcript](stereo-v4/warnings-preview.txt). The [source credits and rebuild steps](../experiments/stereo_v4/README.md) cover the 32 infrared and four laser sessions. The derived comparison is shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- [The 22-recording study](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/) includes 22 software audio tracks, 30 original ETH3D stereo pairs, a [captioned replay](https://wheelchair-bot.github.io/Wheelchair-Bot/#replay) and [three excerpts](https://wheelchair-bot.github.io/Wheelchair-Bot/edge-bench/warnings-preview.mp3). See [credits and reproduction steps](../experiments/edge_bench/README.md). The imagery, annotated replay and derived data in `edge-bench/` are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
- [Earlier indoor stereo recordings and speech](https://wheelchair-bot.github.io/Wheelchair-Bot/indoor-stereo/?v=3) include the uncut replay audio, original ETH3D still pairs and a [12-second preview](indoor-stereo/Indoor-stereo-preview.mp3). These assets and the derived report in `indoor-stereo/` are shared under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). See [source credits and rebuild steps](../experiments/indoor_stereo/README.md#publish-a-reviewed-web-report).
- [Road stereo replay results (v2)](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html) include a second-by-second exposure comparison and [seven spoken warning previews](https://wheelchair-bot.github.io/Wheelchair-Bot/Stereo-replay.html#warnings). The [offline report](stereo/Stereo-replay.html) embeds all audio. The [MP3](stereo/Stereo-replay.mp3) and [WAV](stereo/Stereo-replay.wav) start with the test notice and preserve each updated clip in order. The report also compares the original interrupted warning with the new playback.
- [Standalone stereo testing kit v7](https://wheelchair-bot.github.io/Wheelchair-Bot/Wheelchair-Bot-stereo.zip?v=7) uses both forward cameras on an isolated comma 3X or four. [Print the calibration board](../examples/stereo/board.svg), [hear the prompts](stereo/Stereo-voice.mp3) and [read the bench guide](../docs/stereo.md).
- [Standalone comma testing kit](Wheelchair-Bot-comma.zip) includes the detector, ARM64 runtimes and [bench guide](../docs/standalone.md). The [14-second voice preview](Comma-camera-prompts.wav) plays all six camera prompts, including both possible endings.
- [Interactive indoor results](https://wheelchair-bot.github.io/Wheelchair-Bot/Indoor-results.html) compare recorded turns and depth estimates. The [25-second replay preview](indoor/Recorded-cues.mp3) is also available in [WAV](indoor/Recorded-cues.wav). See the [replay guide](../experiments/indoor/README.md) for the separate 218 MB offline kit.
- [Spoken warning preview](bench-warnings.wav) plays the five bench cues, ending with a simulated loss of camera data.
- [Linux testing kit](Wheelchair-Bot-bench.zip) includes the same recording, the Python receiver, dependencies list, setup guide and blank measurement templates for both chairs. See [stationary testing limits](../docs/live-depth.md).

The 3D room, furnishings, chair and camera animation are generated in code. The video uses the simulator's motion engine with selected viewpoints, time compression and enlarged controls for legibility. It depicts simulated behavior. The spoken clips, narration and instrumental backing were generated with OpenAI Sound. The browser contains the English cue clips and no music. Three.js license information is embedded in the standalone HTML.

## GitHub Pages

[The homepage](https://wheelchair-bot.github.io/Wheelchair-Bot/) is built from `sim/home/` and `sim/home.mjs`. It links to the simulator at `simulator.html`, the 36-recording comparison at `stereo-v7/`, previous comparisons at `stereo-v6/`, `stereo-v5/` and `stereo-v4/`, the v3 report at `edge-bench/` and the earlier reports at their existing addresses. The local build uses only the reviewed media under version control. DM Sans and its OFL license ship with the site.

[The live simulator and video](https://wheelchair-bot.github.io/Wheelchair-Bot/simulator.html) share a page. The hosted build adds a video dialog, a transcript and the **P** shortcut. The video loads on demand. Opening it pauses simulation and voice guidance.

From the repository root, run `npm --prefix sim run pages` after installing the dependencies below. Run `npm --prefix sim run smoke:pages` to check the hosted build locally. Append `-- https://wheelchair-bot.github.io/Wheelchair-Bot/` to test the public site instead.

Publish the contents of `dist/pages/` to the separate `gh-pages` branch, including the generated `.github/workflows/pages.yml`. The [Pages workflow](../.github/workflows/pages.yml) retrieves the [indoor replay](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/indoor-replay-v1) and [stereo kit](https://github.com/Wheelchair-Bot/Wheelchair-Bot/releases/tag/stereo-bench-v7) from GitHub releases. It checks both archives and their SHA-256 digests before publishing them alongside the static files. Only `gh-pages` deploys. All previews, transcripts and download links are available in **Help**.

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

## Homepage illustration

The [power chair illustration](../sim/home/power-chair.webp) is a concept image, separate from all test imagery and measurements. It was generated with OpenAI’s built-in image generation tool and encoded as WebP for the site. The play button uses the kit’s original “Close” sample.

<details>
<summary>Illustration prompt</summary>

Create a polished hero artwork for an accessibility research project, horizontal 3:2 image, no text. Exquisite stylized 3D product illustration rendered in Cinema 4D, clean minimalist matte surfaces, delightful tactile details, soft diffused ambient occlusion and realistic grounded shadows, delicate highlights. Background and ground plane are continuous near-white very pale cool lavender (#f6f6fe), no horizon. Seen from a slightly elevated three-quarter angle. An empty modern power wheelchair is the unmistakable largest subject, beautifully crafted: thick upholstered deep midnight navy seat and back, subtly stitched, tubular satin METALLIC VIOLET lightweight structural chassis, charcoal padded armrests, a single little black joystick on the armrest, two big robust dark rubber power drive wheels with gorgeous indigo-purple rims and five chunky spokes, two small swiveling front caster wheels and folding dark footplate, accurate mechanical features. Whole chair fully in frame, turned toward the viewer's lower RIGHT, its large rear wheel toward the left. Place the chair centered slightly LEFT (40% of image width), taking up about 75% of image height. On the floor IN FRONT of it to the lower RIGHT at 83% width, a single smaller closed light tan cardboard shipping box with a strip of brown packing tape, no text or logos. In the gap between chair and box place three very clean thin concentric purple sonar arcs lying flat on the floor growing toward the box, like a wireless signal emitted by the chair. A subtle, thin, pale lavender perspective grid fades into the background along the floor. One small houseplant with rounded sage and deep green leaves in a white ribbed ceramic pot in the BACK right behind the box for depth. Clean and spacious art direction with a premium modern industrial design feel. Soft lighting from upper left. No people, no writing, no arrows, no interface or symbols, no decorative background walls, no other furniture or objects. Leave a clean pale buffer on all edges, no clipping. Illustration alone, no webpage mockup.

</details>
