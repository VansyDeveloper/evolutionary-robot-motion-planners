# Motion replay

[![Franka Panda in the simulated workspace](cover.jpg)](Panda.mp4)

[Two-minute film](Panda.mp4) · [English subtitles](Panda.en.srt) · [Twelve original episode records](raw/index.json) · [Interactive playback](../Lab.html)

The film illustrates the three-task comparison. The cameras, colours, lighting and soundtrack belong to the presentation. The rigid bodies follow the 20 Hz poses logged by ManiSkill. Slow motion repeats measured poses. An insertion can satisfy the simulator before the tip reaches the centre of the aperture. An illustration alone cannot establish a success.

| Time | Sequence | Evidence |
|---|---|---|
| 00:00 | Three tasks and the sensing interface | [Camera model](../study/vision.py) |
| 00:25 | Eight proposals for retrieval, followed by the selected program | [Retrieval run 0](../lab/history.json) |
| 00:45 | Six contact probes around the preset, validation leaders | [Search rule](../experiment/calibration.py) |
| 01:05 | Side insertion on scene 4100001 | [Uniform](raw/peg-win-uniform.mp4) and [Calibrated](raw/peg-win-calibrated.mp4) |
| 01:17 | Hook retrieval | [Trajectory](raw/tool-win-calibrated.json) |
| 01:29 | Rod push | [Trajectory](raw/poke-win-calibrated.json) |
| 01:40 | Three-task aggregate and the increment over the preset | [Numerical results](../experiment/tables/results.json) |

The split view matches the final 42 control intervals of each insertion, so the two clocks start at different ticks. Both programs ran on the same configuration. The terminal axial coordinates are −94.0 and −0.9 mm. The ranking reverses on scene 4100056 ([Uniform](raw/peg-miss-uniform.mp4), [Calibrated](raw/peg-miss-calibrated.mp4)). Run `python film/measure.py` for the full three-dimensional tip coordinates in the socket frame.

For each task, the episode selector scans trials and scene indices in ascending order for the first completed-stroke disagreement in either direction. If none exists for a direction, it falls back to the requested Calibrated outcome. The words *win* and *miss* in filenames describe Calibrated. The statistics include all test episodes.

## Editable scenes

Open [the hook scene](tool-win-calibrated.blend) in Blender 4.5. The five BLEND files preserve robot links, trajectories, camera positions and event markers. Units are metres. Quaternions use w, x, y, z order. Each [geometry and pose report](qa/) links a scene to its raw trace using SHA-256. The [camera script](render.py) adds tracking views for the film. These display views never enter the policy.

Use a separate working copy for rendering. Run the following commands at project root with Blender 4.5, FFmpeg, ffprobe, Python, NumPy, OpenCV, Pillow and the Segoe UI and Consolas font files. Set BLENDER_BIN to the Blender executable and FILM_FONTS to the font folder if needed. The last command replaces the film in that copy.

```bash
python film/cameras.py
python film/music.py work/music.wav
python film/direct.py work --check
python film/direct.py work
```

To regenerate geometry, set PANDA_MESHES to the visual mesh directory under mani_skill/assets/robots/panda/franka_description/meshes and run `python film/cameras.py --rebuild`. This writes scenes to work/scenes. Render appearance and compression can vary with drivers. The supplied soundtrack is synthesised locally by [music.py](music.py).

## Offline viewer

[Lab.html](../Lab.html) contains three models and six motion traces. It displays one pair of programs per task and the validation histories of the 72 Calibrated searches. To rebuild the viewer from the project root, run the following commands in a working copy.

```bash
python film/cameras.py --models
python lab/history.py
cd experiment
python ../lab/data.py
cd ../lab
npm ci
npm run build
```

See the [viewer dependencies](../lab/package.json), [mesh licences](../study/cinema/) and [viewer notices](../lab/NOTICE.txt).
