# Package layout

| Location | Purpose |
| --- | --- |
| [sim](../sim) | Offline browser practice app, scene, cues, tests and promo source |
| [media](../media) | Finished HTML, video, captions, preview and reproduction notes |
| [src/wheelchair](../src/wheelchair) | Python emulator, camera timing adapter and command line |
| [src/wheelchair/live](../src/wheelchair/live) | [Stationary depth and speech prototype](live-depth.md) for a laptop or a comma receiver |
| [wheelchair/wheelchairs/profiles.json](../src/wheelchair/wheelchairs/profiles.json) | Shared chair sizes, provenance and group examples |
| [src/tests](../src/tests) | Emulator, timing and profile tests |
| [tests](../tests) | Compatibility and WebRTC tests |
| [wheelchair_controller](../wheelchair_controller) | Older motor interface and mock keyboard launcher |
| [wheelchair_bot](../wheelchair_bot) | Older controller and motor abstractions with compatibility imports |
| [packages](../packages) | Separate sample API, shared types and React frontend |

Use `wheelchair` for new Python simulation work. The original `wheelchair.wheelchairs.REGISTRY` holds four legacy motor examples with aliases. The broader `wheelchair.wheelchairs.profiles.PROFILES` holds geometry. Never infer a motor rating or control protocol from a footprint.

The sample API under `packages/backend` has its own package named `wheelchair_bot`. Avoid installing that package alongside the root package in the same environment. The [test runner](../scripts/run_tests.py) launches the suites separately so each finds its intended package.

The older [WebSocket viewer](../simulator.html), [WebRTC interface](../index.html), Android project, Docker experiments and mock keyboard launcher are separate from the [current offline simulator](../media/Wheelchair-Bot.html). Do not connect the experiments to a wheelchair. Earlier audit documents describe proposals and historical issues.
