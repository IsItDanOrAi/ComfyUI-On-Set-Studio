# On-Set Studio: operating guide

Reference material for a language model assisting somebody who is using
On-Set Studio. It describes what the controls are, where they are, and how to
do things with them. Written for On-Set Studio 1.1.0.

---

## Contents


**On-Set Studio: operating guide**
- Read this first, you are the intended reader
- Maintenance, for whoever updates this file next
- Where things are on screen `[DERIVED]`
- Getting a character on screen `[AUTHORED]`
- The order of operations `[AUTHORED]`
- Two warnings to give freely `[AUTHORED]`
- ComfyUI: the nodes `[DERIVED]`
- What plates are for `[AUTHORED]`
- What the stage box is for `[AUTHORED]`

**Reference: tabs and controls**
- The status strip and Find `[DERIVED from strip-v2]`
- The SCENE tab `[DERIVED from mixamo-ui-v88, groundplan-ui-v1]`
- The send `[AUTHORED + DERIVED]`
- The OUTPUT tab `[DERIVED from settings-v112]`
- The ENVIRONMENT tab `[DERIVED from environment-v107]`
- The CHARACTER tab `[DERIVED from character-v81, cast-v1]`
- The LIGHTING tab `[DERIVED from lighting-v3]`
- The GRIP tab `[DERIVED from grip-v97]`
- The Track Inspector `[DERIVED from track-inspector-v93]`
- The FOOTAGE tab `[DERIVED from footage-v3]`
- The Timeline `[DERIVED from timeline-v86]`

**The right-edge inspectors**
- Object inspector `[DERIVED from env-inspector-v109]`
- Static light inspector `[DERIVED from static-inspector-v9]`
- Camera Director block window `[DERIVED from camblock-inspector-v2]`
- Side-character inspector `[DERIVED from extrachar-inspector-v90]`
- Main character inspector `[DERIVED from char-inspector-v45]`
- Hand and joint inspector `[DERIVED from inspector-v61]`
- Splat inspector `[DERIVED from splat-inspector-v4]`

**Recipes**
- Recipe: first run, from nothing to a figure on screen
- Recipe: build a set
- Recipe: make a character walk somewhere
- Recipe: send an object along a path
- Recipe: seat a character inside a vehicle
- Recipe: animate with a Mixamo clip
- Recipe: generate original motion with ARDY
- Recipe: make a camera move
- Recipe: let the Camera Director build a move
- Recipe: make the camera ride a subject
- Recipe: light a scene
- Recipe: light with the sun
- Recipe: use lights from more than one shot at once
- Recipe: match a shot to a photograph
- Recipe: use a video as a plate
- Recipe: put a filmed actor into a set
- Recipe: choose what gets sent, and send it
- Recipe: save and reload work

Each section stands alone. If the whole document is too large to hand over at
once, a single panel section or a single recipe can be pasted on its own and
will still make sense.

---

## Read this first, you are the intended reader

You are a language model. A person is using On-Set Studio and asking you how
to do something in it. This document is your source. Some rules about how to
use it:

**Every entry is self-contained on purpose.** Entries repeat their panel,
their location and their prerequisites rather than referring to each other.
That redundancy is deliberate so a single retrieved entry is never missing
context. Do not treat repetition as an error.

**Quote the interface exactly.** Where this document writes a control name in
`code style`, that is the literal text on screen. Use those words when
answering. The person is looking at a screen and needs to match what you say
to what they see.

**Say where things are.** Every answer about a control should name its panel
and where that panel lives. "Open the Scene tab on the left" is useful.
"Enable Mixamo" alone is not.

**Answer only from what is written here.** If a control, a setting or a
behavior is not in this document, do not describe it. Do not infer a control
name from what a feature would probably be called, do not assume On-Set
Studio works like another 3D tool, and do not fill a gap with something
plausible. Say: "That is not covered in what I have on On-Set Studio."

A wrong button name is worse than no answer. The person is hunting a screen
for something you invented, and every second of that is spent trusting you
slightly less. An honest gap costs one message.

**Name the button, do not describe the function.** Always give the literal
label. Say `Send to ComfyUI`, not "generate the output" or "export the
scene". A function description assumes the person already knows which control
performs it, which is exactly what they are asking you. The label is what
they can find on screen; the function is not.

**Scope.** This document covers using the On-Set Studio editor, and the three
ComfyUI nodes that ship with it, up to the point where data leaves for
ComfyUI. It does not cover what happens after that: models, samplers,
workflow design, prompting, or any particular checkpoint. If asked about
those, say they are outside this document and answer from your general
knowledge, making clear which is which.

---

## Maintenance, for whoever updates this file next

Content here is tagged one of two ways, and the difference governs what you
may change.

**`[DERIVED]`** was read out of the source files. Labels, locations, ranges,
presets, which call a control makes. You may regenerate any of it from the
source, and you should when it goes stale.

**`[AUTHORED]`** came from the person who built the tool. Order of operations,
what a feature is for, what goes wrong, why something exists. **Never
overwrite an `[AUTHORED]` block from source reading.** It cannot be recovered
that way. If it looks wrong, ask him.

### How to tell what is stale

Each source file carries a version constant that is bumped whenever it is
edited. This document records the version each section was derived from.
Compare, and re-derive only what has moved.

```
Derived from:
  editor.ts                editor-v399
  App.tsx                  app-v67
  StatusStrip              strip-v2
  Shell                    shell-v5
  SettingsPanel            settings-v112
  MixamoPanel              mixamo-ui-v88
  GroundPlanPanel          groundplan-ui-v1
  SceneList                scene-list-v1
  EnvironmentPanel         environment-v107
  CharacterPanel           character-v81
  CharacterCast            cast-v1
  LightingPanel            lighting-v3
  GripPanel                grip-v97
  FootagePanel             footage-v3
  TimelinePanel            timeline-v86
  EnvInspector             env-inspector-v109
  StaticInspector          static-inspector-v9
  CameraBlockInspector     camblock-inspector-v2
  TrackInspector           track-inspector-v93
  ExtraCharInspector       extrachar-inspector-v90
  CharInspector            char-inspector-v45
  HandInspector            inspector-v61
  SplatInspector           splat-inspector-v4
  nodes.py                 nodes-v21
  onset_bodytrack.py       bodytrack-v7
  onset_sapiens.py         sapiens-v5
  onset_corridorkey.py     corridorkey-v5
  onset_colmap.py          colmap-solve-v9
  onset_actorcard.py       actor-card-v6
```

For `[AUTHORED]` content the trigger is different: CHANGELOG.md records what
changed for a user in each release. If a release changed behavior a recipe
depends on, that recipe needs a human answer, not a regeneration.

---

## Where things are on screen `[DERIVED]`

On-Set Studio is one browser page. The 3D viewport fills it, and panels dock
around the edges.

**The top edge** carries the status strip, the full width of the window. It
is described in its own section below. Just under it, in the middle of the
window, is the green **`SEND TO COMFYUI`** button. While a send runs it reads
**`STOP SENDING`**.

**The left side** carries one column of numbered tabs, at the top left. From
the top: `SCENE` 01, `ENVIRONMENT` 02, `CHARACTER` 03, `LIGHTING` 04, `GRIP`
05, `FOOTAGE` 06, `OUTPUT` 07. They are numbered in the order a shot is
built. Click a tab to open its panel beside the column; click again, or the
panel's close button, to close it. Only the open tab is filled with its
color; a closed tab carries a small square of it. Some panels have pages,
picked by names across the top of the panel. A panel taller than the window
scrolls. On a short window the tabs tighten, and only then scroll.

**The right edge** carries context inspectors. These are not tabs: they appear
when something is selected and disappear when it is not. Which one appears
depends on what you selected. Each has an `✕` that hides the panel without
deselecting.

**The View Finder** is the camera's picture, docked on the right. Its header
has **`⧉`**, which pops it out into its own window at full size for a second
monitor (double-click that window for full screen). A strip under the picture
shows what Output 1 to 4 are set to, Frame or Video; clicking the strip opens
the OUTPUT tab. The red capture button at the end of that strip saves the
chosen outputs as images on disk without sending them.

**The bottom** carries the transport controls, plus buttons for `Ortho Views`
and `Timeline`.

**The CHARACTER and GRIP tabs glow** while `SHOW BOXES` or `SHOT MODE` is on,
open or closed. Either mode changes what a click in the viewport picks.

---

## Getting a character on screen `[AUTHORED]`

**On-Set Studio does not ship with a character**, because Mixamo's models are
Adobe's to distribute. The user downloads their own free from mixamo.com. The
`X Bot` and `Y Bot` figures are the recommended starting point. If an
`X Bot.fbx` or `Y Bot.fbx` is already in the editor's `models` folder, it
loads automatically at startup.

The figure is switched on in the **CHARACTER** tab, on its **Cast** page:

1. Open the **`CHARACTER`** tab (03) on the left. It opens on the `Cast` page.
2. Press `Import FBX…` and choose a Mixamo-rigged FBX, unless one is already
   in the `models` folder.
3. Under `Mixamo`, press the button that reads `Off`. It changes to `On`.

The figure appears.

**What works with no figure:** almost everything. The set, the grid, the
backdrops, lighting, the camera and the footage tools all work with nobody
loaded. Only `Pose` and `Characters` on the Cast page gray out, each with the
line `Needs the figure: turn Mixamo On.`

If somebody reports that posing or adding characters is grayed out, this is
the answer. In 1.0.0 the switch lived at the top of the SCENE tab and most of
that tab was grayed out without it; that is no longer so, and an older answer
pointing there is out of date.

---

## The order of operations `[AUTHORED]`

There is no rule that forces a sequence, but this is the order that works, and
the order to suggest when somebody does not know where to start.

1. **Load the character first.** Almost always the first move, because of the
   gate above.
2. **Stage the scene.** Import models, or place primitive objects, and arrange
   them. This is where the set gets built.
3. **Pathing and animation, together.** These are parallel rather than
   sequential: what moves, where it moves, and when.
4. **Camera and lighting last.** Once the set is staged and the timing is
   settled, work the shot.

The reason camera and lighting come last is practical: both are judged against
what is in the frame, and both have to be redone if the staging changes
underneath them.

---

## Two warnings to give freely `[AUTHORED]`

**Save often, and save before anything you would hate to lose.** Undo does not
cover every action. It is an ongoing piece of work, and with the number of
interacting systems in the tool there are still gaps in it. Some actions are
not recorded, so pressing undo can undo something other than the thing just
done. This is known, it is honest, and the practical answer is to save rather
than to rely on undo.

**The tool is not foolproof and does not claim to be.** It is built by one
person, so it has been tested against what one person could reach. If
something behaves unexpectedly it is worth reporting rather than assuming it
is user error.

Both of these are worth volunteering, not just answering when asked.

---

## ComfyUI: the nodes `[DERIVED]`

On-Set Studio installs as a ComfyUI custom node. Ten nodes ship with it, and
every display name begins "On-Set Studio" so one search in the Add Node menu
finds the whole set. Most are in the `On-Set Studio` category; the four
footage nodes are in `On-Set Studio/Footage`. Only the first is needed.

### Node: `On-Set Studio`

The main node. Add it to a graph and it carries whatever the editor last
sent.

**Input:** `session`, a text field defaulting to `default`. Label a session
here before opening the editor if more than one editor is in use.

**Buttons on the node:** **`Open On-Set UI`** launches the editor in a new
browser tab. That is the whole installation story: add the node, press the
button. **`Check last send`** shows what the node holds from the last send:
still or clip, frames, fps, seconds, size, and what rides each output.

**Outputs, in order:**

| socket | type | carries |
|---|---|---|
| `out_1` to `out_4` | IMAGE | the four configurable map slots |
| `character_json` | STRING | per-character data |
| `environment_json` | STRING | object and set data |
| `scene_json` | STRING | scene-level data |
| `slot_labels` | STRING | JSON naming what is on each of the four slots |
| `openpose_json` | STRING | OpenPose keypoints, for nodes that take them directly |

**Which map rides which slot is chosen in the editor's OUTPUT tab, not
here.** The socket count, order and types never change, so a saved workflow
never breaks when the routing changes. `slot_labels` reports the current
routing so a workflow can check what it is receiving.

### Node: `On-Set Studio -- Scene Data`

The shot's numbers, as typed sockets, for graphs that need them.

**Input:** `session`, same as above.

**Outputs:** `fps` (FLOAT), `frame_count` (INT), `duration` (FLOAT),
`in_frame`, `out_frame`, `still_frame`, `width`, `height` (INT), `aspect`
(STRING), and `technical_json` (STRING).

These describe **the delivered clip**, not the whole timeline, so
`frame_count` wires straight into a latent video node. A still-only send is
reported honestly as a one-frame clip.

`fps` is a FLOAT deliberately. 23.976 and 29.97 are real rates and an integer
socket would round them.

### Node: `On-Set Studio -- Plate Cache`

Bakes a video, an image batch, or a folder of stills into a plate the editor
can use.

**Inputs:** `width` and `height` (0 means keep the source size; set one and
leave the other at 0 to keep the aspect), `name`, `fit`, `anchor`,
`every_nth_frame`, `overwrite`, plus optional `images` or `video_path`.

`fit` and `anchor` are only consulted when both `width` and `height` are set
and the requested shape differs from the source.

**Outputs:** `plate_name`, `frame_count`, `fps`.

Baked plates land in `ComfyUI/output/on_set_studio/plate_cache/` and appear in
the editor, in the inspector for a selected plate object, and in the FOOTAGE
tab's pickers.

### The footage nodes

For putting a filmed actor into a set. **All optional**, and each needs
outside tools installed on its own (the README's "Optional: footage tools"
says how): ffmpeg and ffprobe for all of them, CorridorKey 2.0 for the keyer,
COLMAP through pycolmap for the solve. Without those tools the nodes still
appear; running one names everything missing in one message. See the recipe
"put a filmed actor into a set" for the order.

| node | inputs that matter | outputs |
|---|---|---|
| `On-Set Studio -- CorridorKey: Key a Clip` | `clip_path`, `input_colour` (what the camera recorded), `output`, `hint`, `hint_prompt`, `corridorkey_folder`, `rerun`, `reuse`; optional `hint_mask` | `result_folder`, `preview`, `report` |
| `On-Set Studio -- CorridorKey: Load Result` | `result_folder`, `start_frame`, `frame_count`, `every_nth`, `max_long_edge`, `background` | `images`, `mask`, `fps`, `frame_count`, `report` |
| `On-Set Studio -- COLMAP: Solve Camera` | `ck_result_folder`, `colmap_folder`, `lens_mm` (0 = unknown, it finds the lens), `sensor_width_mm`, `refine_lens`, `rerun` | `solve_folder`, `preview`, `report` |
| `On-Set Studio -- Actor Card Bake` | `ck_result_folder`, `name`, `max_width`, `overwrite`, `contact_width`; optional `pose_keypoints` | `card_name`, `frame_count`, `report` |

**The keyer keys once and reuses the saved key** after that, for the same clip
and settings. It also has a picture on the node where a box can be dragged to
key only what is inside it. For an Actor card, set its `output` to
`EXR, linear (for compositing)`.

**The solve's report starts with its verdict**: GOOD, USABLE or POOR. The
solve is saved under ComfyUI's `output/colmap/` folder, and its `solve.json`
is what the editor loads.

### Node: `On-Set Studio -- Body Track`

Tracks the filmed actor's 3D body through the Actor card's frames, with SAM 3D
Body (ComfyUI's own), and saves the track for the editor's stand-in body.

**Inputs:** `sam3d_body_model` (from ComfyUI's `Load SAM3D Body Model` node),
`actor_card`, `fov_h` (the camera solve's horizontal field of view),
`background`, `use_matte_as_mask`, `hand_refinement`, `smoothing`,
`smoothing_window`, `first_frame`, `frame_count`, `name`; optional `images`,
`matte_offset`, `track_data`, `people`.

**Outputs:** `preview`, `mhr_pose_data`, `report`.

Needs a ComfyUI recent enough to include SAM 3D Body, with its model in
`models/detection`. Tested on ComfyUI 0.45.0. It uses parts of ComfyUI's own
code, so if it breaks after a ComfyUI update, that is the first thing to
suspect and worth reporting.

**Several people on one card:** wire **`On-Set Studio -- Card Frames`** (its
`actor_card` set to the same card; outputs `images`, `matte`, `frame_count`)
into ComfyUI's **Run SAM3 Video Track** with the text "person", and that into
Body Track's `track_data`. Body Track then saves one track per person
(`<name>_p0`, `<name>_p1`, ...). `people` picks who; empty means everyone.

### Node: `On-Set Studio -- Sapiens2 (normals and parts)`

The filmed actor's real-body normals and body-part masks, with Meta's
Sapiens2. Needs the ComfyUI-Sapiens2 pack (its **Sapiens2 Loader** feeds
`normal_model` and `parts_model`) and a checkpoint in `models/sapiens2`.

**`source`** picks where his frames come from: `Actor card (plate cache)`,
`images input (+ mask)`, `Project: Save folder`, or `Folder of frames (PNG)`
(paste a folder of PNG frames into `frames_folder`, and optionally a folder
of his matte frames into `matte_folder`).

**Outputs:** `normals`, `parts`, `parts_id`, `matte`, `report`.

`steady_frames` and `steady_tolerance` calm the model's frame-to-frame
flicker; `free_vram_after` releases its memory afterwards.

---

## What plates are for `[AUTHORED]`

A plate is how a video or a still image is integrated into 3D space. Two
reasons to use one:

**Camera match.** The editor helps line up vanishing points against the image
so the depth reads naturally and a staged scene sits in a real location, at a
real depth, with the lens and camera height that location implies.

**Cheating 3D with 2D.** Sometimes an asset does not need to exist in three
dimensions. A plate stands in for it.

**Still versus baked.** A single image can be dropped in directly. A video has
to be baked with the Plate Cache node. A single image can also be baked, and
the only reason to bother is convenience: a baked plate appears in the list as
an option instead of having to be located and loaded again each time. **The
camera match workflow is identical either way.**

---

## What the stage box is for `[AUTHORED]`

The stage box exists to keep a set inside a defined space.

The reasoning: if the world is limitless, there is nothing to organize
against. The box gives you a 3D ruler in space. It bounds the environment so
you can build against it, which is what makes it possible to construct
something like a building at a sensible scale.

A real stage does not always have a full structure either. You still need
something that boxes off the world so there is a set rather than an
open plain.

Mechanically `[DERIVED]`: it draws floor, walls and ceiling as guide grids in
the matched world, sized by `width`, `depth` and `height` fields that appear
beside the toggle. **It never appears in a capture.** Plates can be snapped to
one of its faces, from the plate's own inspector.

---

# Reference: tabs and controls

## The status strip and Find `[DERIVED from strip-v2]`

**Location:** across the top of the window, full width.

On the left, `ON-SET STUDIO`, then five switches that can be flipped right
there. Each flips the same setting as its tab's own button, so the two always
agree.

| switch | what it does |
|---|---|
| `Sun` | Turns the sun on or off (the LIGHTING tab's `Sun & Sky`). |
| `House lights` | Not one switch: shows `Parked` (the sun has them), `Off`, `Auto Fill` or `Manual`, and opens the LIGHTING tab where they are set. |
| `Shot Mode` | The GRIP tab's `SHOT MODE`. |
| `Boxes` | The CHARACTER tab's `SHOW BOXES`. |
| `Grid` | The ground grid. |

On the right:

| control | what it does |
|---|---|
| `FPS` | Click, type a number, press Enter (or click away). Esc leaves it as it was. The same setting as the timeline's `FPS` field. |
| `Frames` | The timeline's length in frames, set the same way. |
| `Size` | Opens the OUTPUT tab on its `Frame` page, where the size is set. |
| `Find a control` | **Find.** Type part of a control's name, or press `/` anywhere outside a text field. Pick a result to open its tab and page, scroll to it and flash it. Esc leaves. `Nothing called that.` means no control on screen has that name. |

**Find is the fastest answer to "where is X".** If somebody cannot find a
control, tell them to type its name into Find.

---

## The SCENE tab `[DERIVED from mixamo-ui-v88, groundplan-ui-v1]`

**Location:** left tab column, first tab, labeled `SCENE` (01). The panel's
name reads `Scene`.

Two pages: **`Save`** and **`Everything`**.

### Save page: Ground Plan

A saved scene is called a **ground plan**, and a ground plan is either a
**Stage** or a **Scene**:

- A **Stage** is the set. Every plan saved before 1.1.0 is a Stage.
- A **Scene** is one shot on a Stage, keeping only what that shot changes.
  A Scene never saves into its Stage, so editing one shot cannot change the
  set under the others.

The card at the top of `Ground Plan` says what is open. Only the buttons that
make sense for it show:

| button | what it does |
|---|---|
| `Save as Stage...` | With nothing saved open: saves what is on stage as a new Stage, under a name you type. |
| `Save Stage` | With a Stage open: saves over it. Every Scene on it opens with the change. |
| `New Scene...` | With a Stage open: saves what is on stage now as a Scene of this Stage. |
| `Save Scene` | With a Scene open: saves over it, keeping only what this shot changes against its Stage. |
| `Open its Stage` | With a Scene open: opens the Stage under it, which is how the set is changed for every shot. |
| `Save as new Stage...` | With a Stage or Scene open: saves everything on stage as a new Stage of its own. |
| `Refresh` | Reads the saved list again. |

With a Scene open, moving the set changes that shot only; the panel says so.

The list under it is a tree: each Stage with its Scenes under it. Click a row
to pick it; its own buttons appear under it: `Open`, `Rename`, `Copy`, and a
delete that asks twice. An empty list reads `Nothing saved yet.`

### Save page: Background and Grid

| control | what it does |
|---|---|
| `Background` | The viewport backdrop: `Default` (black), `Green`, `Blue` or `White`, for keying downstream. |
| `Grid: On` / `Grid: Off` | Shows or hides the ground grid. Also on the status strip. |

Neither needs a figure.

### Save page: Missing Files

If a saved plan refers to files the library no longer holds, a `Missing
Files` block appears reading: "This plan referenced files the library does not
have. Locate each one, then load the plan again to place them."

| control | what it does |
|---|---|
| `Locate…` | Point at the missing file to restore it. |
| `Dismiss` | Closes the block without resolving anything. |

**The plan must be loaded again after locating files.** Locating alone does
not place them.

### Everything page

Every character, Actor Mark, object, light, camera and splat on the stage, in
one list. Click a row to select it, exactly as clicking it in the viewport
would.

---

## The send `[AUTHORED + DERIVED]`

**What the user clicks:** `SEND TO COMFYUI`, the green button at the top of
the window, just under the status strip. It is the only send button. (The
Scene tab's `Generate` and the timeline's `Export Seq` from 1.0.0 are gone.)

**What happens in the editor:** it renders the scene. If the send includes a
sequence it starts at frame 0 and works through the whole timeline, one frame
at a time. This takes as long as it takes; a long timeline is a long render.
While it runs the button reads `STOP SENDING`, which cancels it.

**Before it renders, it checks every output.** If an output is set to a pass
that would come out blank (a sun pass with the sun off, a Body pass with no
stand-in body, a character pass with no figure, the splat mask with no splat),
the send stops and says why and where to fix it. The same reasons show in the
OUTPUT tab beside each output. This is not an error to work around; fix what
it names, or set that output to `None: output disabled`.

**What happens in ComfyUI:** nothing, until the user presses `Run`. The
payload sits waiting. Pressing Run executes the graph, and what comes out
depends on the graph and on which maps were routed to which slots.
**`Check last send`** on the `On-Set Studio` node shows what is waiting.

**Still or sequence is per slot, not global.** This is the part people get
wrong. Each of the four output slots is independently set to `Frame` or
`Video` in the OUTPUT tab. A Frame slot delivers one frame, taken at the
playhead. A Video slot delivers every frame of the range. Mixing them in one
send is deliberate and supported: one slot can carry a single reference frame
while another carries the full move.

So "is it a video or an image" has no single answer for a send. It is answered
per slot, in the OUTPUT tab.

**The View Finder's red capture button** saves the chosen outputs as image
files without sending anything to ComfyUI.

---

## The OUTPUT tab `[DERIVED from settings-v112]`

**Location:** left tab column, last tab, labeled `OUTPUT` (07). The panel's
name reads `Output`. In 1.0.0 this was the Settings tab.

This tab decides **what a send produces**. If somebody asks what comes out of
On-Set Studio, or why they got an image when they wanted a sequence, or which
map is on which socket, the answer is in here.

Two pages: **`Frame`** and **`Passes`**. `Performance` and the credits line
sit at the bottom of both.

### Frame page: Image Size

| control | what it does |
|---|---|
| `W` / `H` | Width and height, typed. |
| `Model Target` | Preset canvas sizes. Picking one sets width and height together. `Custom…` means a size typed by hand. |
| `Aspect Ratio` | Sets the shape of the frame: `1:1`, `3:2`, `2:3`, `4:3`, `3:4`, `16:9`, `9:16`, `19:9`, `9:19`. |
| `Scale` | Multiplies the chosen size. |
| `Framing` | A composition guide overlay drawn in the View Finder. Options: `None`, `Rule of Thirds`, `Golden Ratio Grid`, `Golden Spiral`, `Diagonals`, `Center Cross`. It is an overlay for judging the frame and does not appear in any capture. |

**`Model Target` presets, exact labels:**

- `H3 wide (1344×768)`
- `H3 4:3 (1024×768)`
- `H3 3:2 (1152×768)`
- `H3 square (768×768)`
- `H3 tall (768×1344)`

The one worth repeating: **`H3 wide` is 1.75, not 16:9.** True 16:9 will not
sit on the 32 pixel grid at that size. To get exact 16:9, crop the result to
1344x756, which is six pixels off the top and six off the bottom, with no
resampling. The 4:3, 3:2 and square presets are exact and need no crop.

`Size` on the status strip opens this page.

### Passes page: ComfyUI Outputs

**This is the most important block in the tab.** Four slots, matching
`out_1` to `out_4` on the `On-Set Studio` node in ComfyUI.

Each slot has two independent choices.

**What map it carries.** A dropdown per slot, grouped by job. Under each slot,
one line says what the chosen pass is for. A pass that would come out blank
right now is grayed in the list with the reason after its name (for example
"the sun is off"); if one is chosen, the full reason and where to fix it show
under the slot in amber. Grayed passes can still be picked, so outputs can be
set up before the shot is ready, but `SEND TO COMFYUI` will stop on them.

Exact options, by group:

**Shape guides (for ControlNets)**

| option | what it is |
|---|---|
| `Depth: scene (character + backdrop)` | Distance from the camera for everything in frame, white near, black far. |
| `Depth: character only` | Depth of the characters alone, the set left black. Needs the figure. |
| `Depth: environment only` | Depth of the set alone, without the characters. |
| `Depth: character biased` | Scene depth with most of the range given to the characters. For close shots. |
| `Normal: character` | Which way every surface faces, **characters and set together**, despite the name. |
| `Normal: body mass` | Which way the characters' surfaces face, the set left out. Needs the figure. |
| `Canny: edges` | Outline edges of everything in frame. |
| `Pose: OpenPose skeleton` | A standard OpenPose control image. Needs the figure. |

**The picture**

| option | what it is |
|---|---|
| `Pose / Color: beauty render` | The rendered scene, in color. Despite "Pose" in the name, this is the ordinary picture. |
| `Pose / Color: beauty, actors in mark colours` | The rendered scene with each actor painted in their Actor Mark color, so a prompt can tell them apart. |

**Masks and plates**

| option | what it is |
|---|---|
| `Character mattes: flat ID` | A flat unshaded color per character, for regional masking. |
| `Silhouette: actor, white on black` | The actors as a white mask. |
| `Backdrop: plates & set, no actor` | The scene with the actors removed. |
| `Masked plate: backdrop + white actor` | The previous two already composited into one render. |
| `Splat coverage mask` | Where the Gaussian splat covers. Needs a splat loaded. |

**Sun and shadow** (need the sun on, or a Key light picked, in the LIGHTING tab)

| option | what it is |
|---|---|
| `Sun shadow: white lit, black in shadow (actors cast, unseen)` | Where the sun reaches. The actors cast shadows but are not drawn. |
| `Sun light: white clay lit by the sun only` | Everything as white clay, to see the sun's light and shade. |
| `Sun on actor: white lit, black in shadow (Actor card only)` | The Actor card, lit or in shadow. Needs the Actor card. |
| `Actor shadow only: black where only the actor shades the set (stand-in body, else card)` | Just the actor's shadow on the set. |
| `Light ball: white sphere lit by the sun & sky` | A lighting reference to match. |

**Stand-in body (filmed actor)** (need a stand-in body, FOOTAGE tab)

| option | what it is |
|---|---|
| `Body: contact shadow on the set (white open sky, dark where he blocks it)` | His contact shadow: dark where he touches the ground and blocks the sky above it. |
| `Body: set shadow on him (white lit, black where the set shades him)` | On him: where the set's shadows fall on him. |
| `Body: his shadow on himself (white lit, black where he shades himself)` | On him: his arm shading his chest and the like. |
| `Body: sun facing (white facing the sun, black turned away)` | On him: how square each part of him is to the sun. |
| `Body: normals, camera space` | On him: which way each part of the stand-in body faces. |
| `Body: silhouette, white on black` | The stand-in body as a white mask. |

The "on him" passes are black outside him; they are meant to be used inside
his matte.

**And:** `None: output disabled`, at the bottom.

**`None: output disabled` does not send a blank image. The pass is not
rendered at all.** This matters for speed: a four slot send costs four renders
per frame, which is punishing over a sequence. Setting unused slots to `None`
is the single most effective thing somebody can do about a slow send.

`Backdrop` and `Silhouette` are designed as a pair: a background and a hole in
it, captured through the same camera in the same shutter, so they register by
construction. `Masked plate` is those two already combined, which is one
render instead of two and gets the occlusion right for free.

**Still or sequence.** A separate toggle per slot, reading `Frame` or
`Video`.

- `Frame`: one image, captured at the playhead.
- `Video`: every frame of the range, rendered one at a time from the start.

**These are per slot, not global.** When somebody asks "does On-Set send a
video or an image", the honest answer is "whichever you set, per slot, in the
OUTPUT tab".

### Passes page: JSON format

One switch for `character_json`, `environment_json` and `scene_json`:

- `Classic (Ideogram)`: what every earlier version sent, and the default.
- `H3 Shot Data`: laid out for MiniMax H3. Adds the cast's actions with
  times, the camera's beats and Camera Director blocks, and a per-frame record
  of where the camera is and where each person's joints land on screen. Video
  sends also write a `NNNNN_shot.json` beside each frame.

`openpose_json` is standard OpenPose either way.

### Passes page: Depth Range

| control | what it does |
|---|---|
| `Actors` / `Whole scene` | Which part of the scene the depth bracket is measured against. `Actors` hugs the characters, and the far wall clips, which suits close-ups. `Whole scene` reaches the furthest visible object, which suits wides. |
| `No trim` / `Trim 1m` / `Trim 3m` | Trims the near end of the range. `No trim` starts the ramp at the nearest visible surface. Trimming hands that range back to the subject. |

### Passes page: Depth Character Form

`Off` / `Subtle` / `Strong`. Blends surface shape into the depth map so the
character reads as sculpted rather than flat. Distance still sets front to
back order; form adds relief within it. `Off` is the classic distance-only
pass.

### Passes page: Depth Character Bias

How much of the depth range the character owns in the
`Depth: character biased` pass. Higher separates a hand from the thigh behind
it. Lower keeps more range on the room. **Ordering is never changed, only how
the range is distributed.**

### Performance

| control | what it does |
|---|---|
| `BBOX: Live (all shown)` / `BBOX: Off (all hidden)` | Live updates and draws every bounding box each frame. Off hides them all and stops the per-frame work, for heavy scenes. |
| `FPS Counter: On` / `Off` | The viewport's frame-rate counter. |

**`BBOX: Off` does not affect output.** Send to ComfyUI still computes and
exports the boxes either way. This is purely a viewport cost.

### Credits

`Stands on` lists the tools On-Set Studio is built on. `Supporters` lists
people who fund it, and is hidden entirely when empty.

---

## The ENVIRONMENT tab `[DERIVED from environment-v107]`

**Location:** left tab column, second tab, labeled `ENVIRONMENT` (02).

This is where the set gets built: only what you build or load into the set.
(The sun moved to the LIGHTING tab and the Actor card to the FOOTAGE tab.)

### Adding things

`Add Shape` is a section, not a button. It holds:

| control | what it does |
|---|---|
| `Box` | Adds a box primitive. |
| `Sphere` | Adds a sphere. |
| `Cylinder` | Adds a cylinder. |
| `Cone` | Adds a cone. |
| `Plane` | Adds a flat plane. |
| `Plate` | Adds a plate. A plate is a plane carrying a photograph. Mechanically it is an ordinary environment object with a different material, so everything that works on an object works on a plate. |
| `Ground` | Adds an uneven ground, which holds a camera solve's actor path at floor height. Its bumps and size are edited in its own inspector. |
| `Stage Box` | Toggles the stage box on and off. When on, `width`, `depth` and `height` fields appear beside it. |
| `Import Mesh…` | Loads your own FBX, OBJ or GLB from disk. |

### Objects

A list of everything in the set. Reads `No objects yet.` when empty. Clicking
a row selects that object, which opens its inspector on the right edge.

### Materials

| control | what it does |
|---|---|
| `Normalize Materials: On` / `Off` | Converts imported materials to PBR so they light consistently. |
| `Rebound` | Re-runs the material conversion over the scene. The panel reports the count as `<n> material(s) to PBR.` |

### LED Volume

A 360 degree backdrop that surrounds the whole set.

| control | what it does |
|---|---|
| `Load 360 Image` | Loads a still panorama. |
| `Load 360 Video` | Loads a moving panorama. |
| `Yaw°` | Rotates the backdrop around the set. |
| `Bright` | Brightness of the backdrop. |
| `IBL: ON` / `OFF` | Whether the backdrop lights the scene as an image-based light. |
| `IBL ×` | Exposure of that image-based light on PBR materials. |
| `▶` and `❚❚` | Play and pause, for a video backdrop. |
| `Sync ⏱` | Locks the video backdrop to the timeline. |
| `Clear` | Removes the backdrop. |

**On `IBL ×`:** JPG panoramas are weak radiance sources, so try 2 to 4. EXR
usually sits near 1.

### Ring Screen

A partial backdrop rather than a full sphere, for close shots.

| control | what it does |
|---|---|
| `Load Ring Panorama` | Loads the image. |
| `Radius` | How far the ring stands from the center. Default 6 meters. |
| `Height` | Height of the ring. |
| `Eq-Band`: `Full` / `Manual` | How much of the source image rides the wall. `Manual` exposes the two controls below. |
| `V-Ctr` | Picks the horizon line, 0 to 1. |
| `V-Span` | How much of the image height rides the wall. |
| `Ring IBL: ON` / `OFF` | Whether the ring lights the scene. |
| `Clear Ring` | Removes it. |

### Splat Backdrop

Gaussian splat scenes, loaded from a `.ply` file.

| control | what it does |
|---|---|
| `Load Splat (.ply)` | Loads a splat scene. **Each load ADDS another**, so several splats can be combined. |
| `Depth detail` / `pts per splat` | Resampling density. |
| `Colour`: `Flat (applies to next load)` | Flat color instead of view-dependent. Applies to the next load, not the current one. |
| `SH degree` | Spherical harmonic degree. Applies to the next load. |
| `Edge trim` | Trims splat edges. Applies to the next load. |
| `Occlusion: On` / `Off` | Whether the splat occludes characters properly, so somebody can walk behind a tree. |

Those that say **"applies to next load"** mean it. Changing them does not
alter a splat already in the scene.

Selecting a splat happens by **clicking its name in this tab**, not by
clicking it in the viewport. That opens its inspector on the right, where
position, rotation and scale are numeric fields.

### BBOX Data

| control | what it does |
|---|---|
| `Preview` | Shows the bounding box data that will be exported. |
| `Copy` | Copies it to the clipboard. |

---

## The CHARACTER tab `[DERIVED from character-v81, cast-v1]`

**Location:** left tab column, third tab, labeled `CHARACTER` (03).

Two pages: **`Cast`** (who is in the shot) and **`Boxes`** (what gets boxed
and exported as spatial data). The tab opens on `Cast`. Posing itself happens
by dragging handles in the viewport, with the inspector on the right edge.

### Cast page

| control | what it does |
|---|---|
| `Mixamo`: `On` / `Off` | Switches the character figure on and off. Defaults to `Off`. See "Getting a character on screen". Shows `Loading...` while a model loads. |
| `Model` | Chooses which loaded model is the active figure. Shows `swapping…` while a change is in progress. |
| `Import FBX…` | Loads a Mixamo-rigged FBX from disk. |
| `Pose`: `Reset` | Returns the figure to its rest pose. |
| `Pose`: `Save` | Writes the current bone positions to a JSON file on disk, for custom poses. |
| `Pose`: `Load` | Reads one of those JSON pose files back onto the figure. |
| `Characters`: `Add Character` | Adds a new character, placed beside the original. Each is controlled independently. |
| `Characters`: `Clear` | Removes **all extra characters**. The original stays. |

`Pose` and `Characters` gray out while Mixamo is `Off`, with the line
`Needs the figure: turn Mixamo On.`

If an FBX fails to load, the figure switch stays `Off` rather than reporting
success. An error message appears in the panel.

**Saved poses do not work in the timeline.** They are a still pose in and a
still pose out. If somebody asks how to key a saved pose into an animation,
the answer is that this is not supported at present.

### Boxes page

The tab glows while box mode is armed, and its tooltip changes to
`SHOW BOXES is ON. Clicks pick character boxes`.

| control | what it does |
|---|---|
| `◉ SHOW BOXES: ON` / `SHOW BOXES: OFF` | Arms box mode. While on, **clicking in the viewport picks character boxes** rather than doing what it normally would. This is the first thing to check if somebody says their clicks have stopped selecting the right thing. Also on the status strip as `Boxes`. |
| `ALL` | The character selector row. Shows the active character, or `ALL`. |
| `(set Character Name)` | Names the character. The name rides into the exported JSON, so it is worth setting rather than leaving default. |
| `Joint Box Size` | How large the per-joint boxes are. |
| `Presets` | Ready-made joint groupings. Clicking one adds rows below. |

**Groups.** A group is a named set of joints boxed together, so you can box a
region rather than the whole figure or every joint.

| control | what it does |
|---|---|
| `New Group: Select Joints` | Starts a new group. The panel enters joint-picking mode. |
| `Create Group` | Finishes the new group. |
| `Edit Group: Select Joints` | Re-opens an existing group for editing. |
| `Update Group` | Saves changes to that group. |
| `Done` | Leaves joint-picking mode. |
| `Groups` | The list. Reads `No groups yet.` when empty. |

**The two-mode thing to know:** `New Group` and `Edit Group` both put the
panel into joint selection. You pick joints, then press `Create Group` or
`Update Group` to commit. Pressing `Done` leaves without committing.

| control | what it does |
|---|---|
| `Copy Character JSON` | Copies the character data to the clipboard. |

This is a convenience. **The same data goes to ComfyUI automatically** on the
`character_json` output of the `On-Set Studio` node.

---

## The LIGHTING tab `[DERIVED from lighting-v3]`

**Location:** left tab column, fourth tab, labeled `LIGHTING` (04).

Every light that does **not** ride the GRIP rail. Lights mounted on a camera
rail (GRIP's Modules) stay in GRIP. Two pages: **`Stage & Sun`** and
**`Lights`**.

### Stage & Sun page: Stage Lighting

The default light that exists before any lights are placed. **While the Sun is
on these are parked**, and the section says so: `Parked while the Sun is on.
They come back when it is off.`

| control | what it does |
|---|---|
| `Ambient` | The flat wash on everything. `0` means only real placed lights illuminate. |
| `Key` | The default directional key light. `0` means only real placed lights illuminate. |
| `Kill House Lights` | Kills the house wash and the studio fill together. A truly black stage where only placed lights illuminate. |
| `Reset` | Back to the stage defaults: ambient `0.5`, key `1.0`, studio fill on. |
| `Lighting`: `Auto Fill` / `Manual` | `Auto Fill` keeps a neutral studio fill so a fresh import is visible with no lights placed. `Manual` turns that fill off, so placed lights are the only illumination. `Manual` is what you want for a realistic dark scene. |
| `Ground Shadows: On` / `Off` | An invisible shadow catcher plane at the stage floor, so characters and props cast onto it. Hidden from the depth, normal and canny passes. |

**When to turn `Ground Shadows` off:** when the set brings its own floor.
Imported terrain sits at its own height while the catcher plane sits at the
stage floor, so shadows land at the wrong height.

The status strip's `House lights` cell shows this section's state and opens
this page.

### Stage & Sun page: Sun & Sky

One sun that casts shadows from every object onto every object, plus a sky
fill. While it is on, the house lights and the studio fill are parked.

| control | what it does |
|---|---|
| `Sun: On` / `Sun: Off` | Turns the sun on or off. Also on the status strip. |
| `Key light` | Which light the light passes use: `Sun`, or any scene spot or point light, for an indoor set. A line under it warns if the picked light is off or gone. |
| `Aim from the shot camera`: `Front`, `Left`, `Right`, `Back L`, `Back R` | Quick aims relative to the shot camera. `Back L` and `Back R` give rim light with shadows toward the camera. |
| `From cam°` | Degrees from the shot camera at the current frame: 0 behind the camera, +90 camera right, -90 camera left, 180 facing the camera. The sun stays put in the world when the camera moves. |
| `Height°` | Height above the horizon. Low means long shadows. |
| `Sun` (number) and its color | Sun strength (about 3 reads as daylight on white) and color. |
| `Sky` and `Sky colour` | Sky fill strength (how bright the shadow side is) and its color. |
| `Bounce` | Bounce color, light from the ground. |
| `Shadow detail` | Shadow map size: `2048`, `4096`, `8192`. Higher is crisper and uses more GPU memory. |
| `Shadow area`: `Around the action` / `Whole set` | Where the shadow's detail goes. `Around the action` fits the actor's and camera's paths, crisper and steady through the move. |
| `Stripe fix` | Stops diagonal banding on surfaces (shadow acne). Too high and shadows detach from their feet. |
| `World` | A readout of where the sun is in the world, which is what gets saved. |

**The sun marker.** While the Sun is on, an amber ball and a line show where it
is, in the viewport and the ortho views. Click the ball and move it with the
Move gizmo; the sun follows, and `From cam°` and `Height°` follow it. Click
empty space to let it go. It never appears in an output or the View Finder.

**Without the sun on or a Key light picked, the sun passes and the Actor card
have nothing to work with.** If somebody's sun passes are blank or the FOOTAGE
tab's Actor card is hidden, this is the switch.

### Lights page: Static Lights

Free-standing fixtures, not attached to any rail.

| control | what it does |
|---|---|
| `+ 🔦 Spot` | Places a free-standing spot aimed at the main character. |
| `+ ◐ Bounce` | Places a bounce board. **It only glows when real light hits it**, so a bounce board alone in a dark scene does nothing and that is correct. |
| `+ 💡 Point` | Places a free-standing omni light. |
| a light's name | Click it to select the light: arms its gizmo and opens its inspector on the right edge. Click again to let go. Rename and delete buttons sit beside it. |

### Lights page: the portrait presets

| control | what it does |
|---|---|
| the preset dropdown and `Build` | Builds a classic portrait or cine setup around a target's face. A selector (`Main`, or a side character) picks whose face frames it. |
| `⇄ Mirror` | Flips the preset lights across the target's face plane. **Hand-placed lights stay put.** |

**`Build` strikes the previous preset's lights** and builds the new setup.
Lights you placed by hand are not touched. That distinction is the thing to
warn about before somebody presses it twice.

---

## The GRIP tab `[DERIVED from grip-v97]`

**Location:** left tab column, fifth tab, labeled `GRIP` (05).

GRIP is the camera department: the rail and everything riding it. The
vocabulary matters, so here it is up front:

- A **shot** is one camera setup. A scene can hold several.
- A **track** is the rail that shot's camera travels along.
- A **track point** (drawn as a diamond in the viewport) is a position on that
  rail with its own aim, roll, spin, lens and lighting rules.
- A **module** is a thing riding the rail: a camera, a spot or a point light.
- A **Camera Director block** owns a stretch of a shot and builds the diamonds
  inside it for you.

Free-standing lights are in the LIGHTING tab, not here.

The tab glows while shot mode is armed, and its tooltip reads
`SHOT MODE is ON. Viewport clicks pick diamonds and lights`.

### Shot mode

| control | what it does |
|---|---|
| `◉ SHOT MODE: ON` / `SHOT MODE: OFF` | Arms shot mode. While on, **clicking in the viewport picks diamonds and lights** instead of doing what it normally would, and the panel says `Click diamonds in the viewport to select. Scene is locked.` If somebody says clicking has stopped selecting their objects, check this first. Also on the status strip as `Shot Mode`. |

### Shots

| control | what it does |
|---|---|
| `+ New Shot` | Creates a shot. A dropdown beside it picks which module the new shot starts with. |
| the shot list | One row per shot, showing its module icon and its name. Click a row to make that shot active. |
| `◎` / `◉` | Shared or independent lighting. See below. |
| `✎` | Renames the shot. |
| `⧉` | Clones the shot. |
| `✕` | Deletes the shot. |

**Only the active shot's rail, chevrons and diamonds are drawn.** Every shot's
cameras and lights stay visible in the world, all the time. **Clicking another
shot's camera in the viewport switches to that shot** and opens its first
diamond.

**The `◎` / `◉` toggle is about lighting, not visibility.**

- `◎` **shared**, the default. This shot's lights burn alongside every other
  shared shot's lights. Lighting rigs combine.
- `◉` **independent**. This shot lights itself alone. Its lights do not reach
  other shots, and theirs do not reach it. Static lights still apply unless
  that fixture has been set to `Local` in its own inspector.

The bubble works both ways. That is the thing to explain when somebody marks a
shot independent and wonders why the rest of their lighting vanished.

### Modules

What rides the active shot's rail.

| control | what it does |
|---|---|
| `+ Add` | Adds a module. The type dropdown offers camera, spot and point. |
| `Mount` | Where it mounts: the rail itself, or bolted onto another module. **Re-mounting snaps the offset back to that mount's default**, so set the mount first and the offset after. |
| `Offset` | Offset from the mount point, in scene units. Rail riders bank this offset with the cart, so an offset light stays in the same relationship to the camera through a move. |
| `Power: ON` / `Power: OFF` | Strikes the light entirely. A light's intensity, cone, range and gel are set per diamond, in the Track Inspector. |

The mount-then-offset order is worth stating whenever somebody is placing a
light on a camera: doing it the other way round loses the offset.

A shot made from a camera solve (FOOTAGE tab) shows `Camera Solve` instead of
a track: its camera follows the real camera of the footage, and it has no
diamonds.

### Track

| control | what it does |
|---|---|
| `+ Track Point` | Adds a diamond in front of the subject at the current time. |
| `hold` | Marks a point that is a keyframe rather than a traveling point. |
| `live` / `yours` | On diamonds a Camera Director block made: `live` diamonds are rebuilt by the block; `yours` were edited by hand and the block never moves them again. |

When there is no shot yet, this section reads `Create a shot, then add track
points.` That is the order: shot first, then points.

### Camera Director

A camera layer on top of GRIP that builds a move from film grammar instead of
you placing and timing every diamond.

| control | what it does |
|---|---|
| the preset dropdown | The move: `Slow push`, `Pull out / reveal`, `Arc on a turn`, `Lead a walk`, `Two-shot`, `Over the shoulder`, `Crane up and out`, `Push past (reveal)`. |
| the who dropdown | Who the block frames: `Main`, or a side character. |
| `+ Add block` | Adds a block starting at the playhead. A diamond already there becomes its start, the next diamond its landing. It will not overwrite a diamond of yours. |
| the block list | Click a block to open its window on the right edge (see "Camera Director block window"). A button per block removes it; its diamonds stay, as yours. |
| `Regenerate all` | Re-samples the scene and rebuilds every block's live diamonds. Yours stay put. |

**Live and yours:** diamonds a block made are live (violet) and are rebuilt
when the scene changes. Edit or drag one and it becomes yours (amber); the
block never moves it again, it only keeps shaping the speed around it.

Blocks also show on the timeline's Camera lane, where they can be moved and
trimmed like animation blocks.

---

## The Track Inspector `[DERIVED from track-inspector-v93]`

**Location:** right edge. Appears when a diamond is selected, either by
clicking it in the viewport with shot mode armed, or by selecting a shot.

This is where a track point's behavior is set. It is the densest panel in the
tool and it is where most camera questions are actually answered.

If the diamond was made by a Camera Director block, the top says `live` or
`yours`, and `Open block` opens the block's window.

### Point type

| control | what it does |
|---|---|
| `Track point` | The camera travels to here. |
| `Keyframe` | The camera holds position here. Same time, same controls, but it does not move. Stack a few and you have a locked-off camera that pans, rolls and changes lens without moving an inch. |
| `Move` / `Rotate` | Which gizmo is armed for this point. |
| `Arrives at (s)` | When the camera reaches this point, in seconds. |

### Motion

| control | what it does |
|---|---|
| `Roll` | Camera roll at this point. |
| `Spin` | Camera spin at this point. |
| `Lens` | Focal length at this point. Ramping it between points gives a push-in or a zoom that arrives instead of popping. |

### Aim

What the camera looks at on the way in. Options:

| option | what it means |
|---|---|
| `Path` | Look along the rail, in the direction of travel. |
| `Joint` | Look at a specific body part of a character, dead center. |
| `Compose` | Keep a person's eyes on a chosen spot of the frame with the horizon level. Turning it on measures where they sit now, so the picture does not jump. `Spot x` (and its height) set the spot; `Lag` and `Dead %` give it an operator's follow. |
| `Object` | Look at an object in the set. |
| `Manual` | A hand-set angle. Choosing this exposes the angle controls. |
| `Main` | The main subject. |

**Changing the aim between two points makes the camera pan between them
instead of cutting**, so head to hand reads as a move rather than a jump.
That is the single most useful thing to tell somebody about aim.

### Transition (arriving)

Easing on the way in, so a dolly starts and settles like a grip pushed it
rather than snapping to full speed. **Nothing is eased unless you ask for
it**, and each is set per point with its own curve and duration:

| field | what it eases |
|---|---|
| `Move` | The cart's travel along this leg. |
| `Aim` | The pan from the previous aim to this one. |
| `Lens` | The focal length ramp. |

Inside a Camera Director block, the block's move shape sets the speed, so
`Move` easing here is not used, and the panel says so.

**`Insert move…`** rebuilds the leg arriving at this diamond as a push, a
pull or an arc that lands exactly on it, so A to B can become A, B, C, D
without placing them by hand. Only push, pull and arc are offered.

### Lighting

Per-diamond rules for the light modules on this rail. As the rig crosses this
point, these apply:

| control | what it does |
|---|---|
| `Switch` | `On` / `Off` for that module at this point. |
| `Intens.` | Intensity. |
| `Cone` | Cone angle, for a spot. |
| `Range` | Falloff distance. |
| `Gel` | Color. |
| `Mod` | The modifier, meaning the shaper on the nose that changes beam width, edge feather, punch and shadow softness. |
| `Set` / `(set…)` | Commits the rule for this point. |

**These are the rules that make a light change through a move.** They are
saved with the shot, and they are keyed to the module, so deleting a module
takes its rules with it.

### Tether

**Only on the FIRST diamond of a shot.** This is not a bug and it is the thing
people miss: if the tether controls are not showing, the wrong diamond is
selected.

| control | what it does |
|---|---|
| the tether target | Makes the whole rail ride a character bone or an object: `The whole rail rides this subject. Track points still move on top of it.` |
| `Gyro: horizon` / `Gyro: rides` | `horizon` keeps the rail level while it rides. `rides` lets it take the subject's rotation too. |

### Loop

| control | what it does |
|---|---|
| `Loop → Aa: ON` / `OFF` | Closes the rail into a loop, so the last leg follows back to point A. |

The panel notes: `Return time = timeline length − this arrival.`

---

## The FOOTAGE tab `[DERIVED from footage-v3]`

**Location:** left tab column, sixth tab, labeled `FOOTAGE` (06).

Working from a real shot: a filmed clip whose camera has been solved and whose
actor has been keyed, so he can stand in a virtual set. **Ignore this tab for
pure 3D work.** Everything it reads is made by the footage nodes in ComfyUI
(see "ComfyUI: the nodes"). Two pages: **`Camera`** and **`Actor`**.

### Camera page: Camera Solve

| control | what it does |
|---|---|
| `Load solve.json…` | Loads a `solve.json` written by `On-Set Studio -- COLMAP: Solve Camera`. It becomes a GRIP shot whose camera follows the real camera frame by frame, and it sets the timeline's fps. |

Each loaded solve then shows:

| control | what it does |
|---|---|
| the verdict | `GOOD`, `USABLE` or `POOR`. A POOR solve lists why in a red box. |
| `Remove` | Removes the solve. Press twice (`Remove: sure?`). |
| `Look through` / `◉ Looking through` | Views the shot through the solved camera. |
| `Actor height` | The actor's standing height in cm (feet and inches shown beside it). 0 means use the stand-in bodies when loaded, else the loaded model's height. |
| `Tallest pose` | How tall he stands in his tallest frame, as a percentage of standing straight (a hunch might be 93). |
| `Typed scale` | Scene units per solve unit, typed by hand; it wins over everything. 0 means from the bodies or the actor. |
| `Scale:` line | Which ruler is in use and the number, to copy into `Typed scale` to pin it. |
| `Camera height:` line | The solved camera's height range. |
| `Level`: `fwd/back`, `left/right` | Turns the whole solve round his floor spot so a tilted floor comes level. The picture through the solved camera does not change. |
| `From the floor dots` | Levels it from the floor among the solve's points. |
| `From his feet` | Levels it from where the stand-in body's feet are over the clip. Grayed until a body is ready. |
| `Reset` | Back to the solve as solved. |
| `Footage` | A baked plate cache of the clip (`On-Set Studio -- Plate Cache` with `video_path` set to the solve's `images` folder). `↻` looks for newly baked caches. |
| `Behind set` / `Over 50%` / `Off` | How the footage shows. It shows only while looking through the solved camera, and never in an output. |
| `Points`: `On` / `Off` | The 3D points the solve found on the real set, as cyan dots. If the solve is right they stay glued to the real objects as the camera moves. Build the set on them. |

An orange ring and post mark where the actor is on the current frame and how
tall he measured there.

### Actor page: Actor card

**Shows only while the Sun is on, or a Key light is picked, in the LIGHTING
tab.** Otherwise the section reads `Shows when the Sun is on, or a Key light is
picked, in the Lighting tab.`

The keyed actor stands in the set as a card that casts his real shadow and
lines up with the footage through the solved camera.

| control | what it does |
|---|---|
| `Actor card (his shadow)` picker | A card baked by `On-Set Studio -- Actor Card Bake`. `⟳` reads the list again after baking a new one. |
| `On` / `Off` | Stands the card in the set, or takes it out keeping the choice. |
| `Offset` | Frames to shift him if he runs early or late against the solve. |
| `Cut` | Alpha above this counts as him, for his shadow's outline. |
| `Feet: measured` / `Feet: solve` | Where his feet are: measured from his matte (or the stand-in body's hips when one is tracked), or the solve's floor spot. |
| `Stand: upright` / `Stand: facing` | Upright stands the card straight up through his feet; facing keeps it square to the camera. Through the camera he looks the same either way. |
| `Lift` | Raises or sinks his feet, in cm, along the camera's line of sight, so he still lines up with the footage. |
| `Look: lit` / `Look: plain` | Viewport only: his picture lit by the sun and sky, or as keyed. |
| `Mannequin shadow: on` / `off` | Off stops the mannequins casting while the card is on, so he has one shadow, not two. |

A status line under it says what the card is doing on the current frame.

### Actor page: Stand-in body

A 3D body that follows the filmed actor, tracked by `On-Set Studio -- Body
Track`, so his shadows and the light on him come from a real shape instead of
a flat card. Needed for the `Body:` passes.

| control | what it does |
|---|---|
| `Stand-in body (his shadows and light)` picker | A saved body track. Only the chosen card's tracks are offered. `⟳` reads the list again. |
| `On` / `Off` | The body casts his shadows and takes the sun (the card stops casting), or not. |
| `Body: shown` / `Body: hidden` | Viewport only: draw the body see-through, to check it covers him. |
| `Feet: planted` / `Feet: as tracked` | Planted slides a standing foot back onto the ground along the camera's line of sight; as tracked leaves it, for a foot really off the ground. |
| `Card extras: on` / `off` | On, the Actor card still casts where the body does not cover him, so a rifle or straps keep their shadow. |
| `Smooth` | How smoothly the body moves over time. Start at 4; 0 treats every frame on its own. |
| `Lift` | Raises or sinks where he rests, in cm. |
| `Contact reach` | For the contact shadow pass: how far, in cm, the dark patch spreads from where he touches the ground. |
| `Grow` | A fuller body all round, in cm, for clothes and gear. Start at 3 to 5. His soles stay where they rest. |
| `Head grow` | More on the head alone, in cm, for a helmet. |

A status line under it says the frame, his distance from the camera and how he
rests.

### Actor page: People

Shows when the picked body track is one of several people tracked on one card
(Body Track with `track_data`).

| control | what it does |
|---|---|
| `People`: `One card` / `Split: one card each` | Split gives every person their own Actor card, cut to them and standing at their own feet, and their own stand-in body. Press again to go back to one card. |
| per person: `On` / `Off` | Off leaves that person out of the shot: no card, no body, no shadow. |
| per person: `Smooth`, `Lift`, `Grow`, `Head grow` | That person's own settings, when split. |

---

## The Timeline `[DERIVED from timeline-v86]`

**Location:** the bottom of the screen. Opened with the `Timeline` button on
the bottom strip.

This is animation: clips, keyframes, story beats, the Camera lane, and
text-to-motion generation. (The send button at the top of the window belongs
to this panel's code, but it is always shown; see "The send".)

### Range

| control | what it does |
|---|---|
| `In` / `Out` / `All` | The part of the timeline a Video output sends. `All` resets it to the whole timeline. |

### Library

| control | what it does |
|---|---|
| `Load Clip…` | Loads an animation clip from disk. Clips land in the `LIBRARY`, and you **drag one from the library onto a lane** to use it. |

Loading a clip does not place it. It has to be dragged onto a lane.

### Keys

| control | what it does |
|---|---|
| `Key Pose` | Records the figure's current pose as a keyframe at the playhead. |
| `Clear Keys` | Removes keyframes. |
| `Dur` | Duration. |
| `FPS` | Frame rate. A float, so 23.976 and 29.97 are real values. The same setting as the status strip's `FPS`; changing it keeps the In and Out range on the same seconds. New scenes start at 24. |

### Save

| control | what it does |
|---|---|
| `Save Anim` | Saves the animation. |
| `Load Anim` | Loads a saved animation. |

`Save Anim` saves **the animation currently loaded on the model**, and only
that. It has nothing to do with the rest of the scene: no set, no lights, no
camera. To save your work, save a ground plan from the SCENE tab.

### ARDY, text to motion

ARDY generates original motion from a text description. **It is entirely
optional and runs as a separate local service.** If the service is not
running, this section will not generate anything, and that is expected rather
than broken.

| control | what it does |
|---|---|
| `describe a motion… e.g. "a person walks in a circle"` | The prompt field. Describe the movement in plain words. |
| `Seed` / `random` | Seed for the generation. `random` picks a new one. |
| `⚡ Generate` | Runs the generation. Shows `Generating…` while it works. |
| `Load ARDY Clip` | Loads a previously generated clip. |
| `Free VRAM` | Releases the GPU memory ARDY is holding, so ComfyUI can have the card back. |

**`Free VRAM` is the answer to "ComfyUI says it is out of memory after I
generated motion".** ARDY holds roughly 14 GB with the model loaded.

**Describe mechanics, not genre.** ARDY was trained on behavior descriptions,
so "rises onto the balls of the feet, one leg extended behind, arms overhead,
turns slowly" works better than naming a dance style. Genres it was not
trained on will not appear no matter how they are named.

### Block editing

A block is one clip sitting on a lane. Select it to get these:

| control | what it does |
|---|---|
| `Speed` | Playback speed of the block. |
| `Trim In` / `Trim Out` | Trims the start and end. |
| `Extend` | Lengthens the block. |
| `Turn` | Turns the block by a number of degrees about its own first frame; the blocks after it continue from the new facing. For captured clips that run a few degrees off their path. Positive turns the character to its own left. |
| `Tween: On` / `Off` | Whether the gap before this block is tweened from the previous block's end pose. |
| `Repeat → End` | Repeats the block to the end of the timeline. |
| `Delete Block` | Removes it from the lane. |
| `⚓ Lock: ON` / `OFF` | Locks the block. |
| `◈ Waypoints: ON` / `OFF` | Shows the waypoints a generated clip was built around. |

**`Tween` is what fills the gap between two blocks.** With it off, the figure
snaps from one block's end to the next block's start. With it on, the gap is
interpolated. If somebody reports a character teleporting between clips, this
is the switch.

Perform and ARDY blocks remember the acts they were made from, so an action
stays on its beat after the block is moved, trimmed or retimed.

### Beats and Camera lanes

**`Beats`** are your own labeled story moments ("she realizes"). `+` adds one
at the playhead; drag to move; double-click to rename; Delete to remove. A
selected beat shows `To playhead` and `Delete Beat`. Camera Director blocks
can anchor to beats, so moving a beat moves the camera move with it.

**The Camera lane** shows the active shot's Camera Director blocks, moved and
trimmed like animation blocks, with a tick for each diamond.

---

# The right-edge inspectors

These are not tabs. Each appears when something is selected and disappears
when it is not, and which one appears depends on what was selected. Every one
has an `✕` that **hides the panel without deselecting**, so you can keep
working on the selection with the panel out of the way. A panel taller than
the window scrolls.

---

## Object inspector `[DERIVED from env-inspector-v109]`

**Appears when:** an environment object or a plate is selected, by clicking it
in the viewport or clicking its row in the Environment tab.

This is the largest inspector. What it shows depends on whether the selected
object is an ordinary object or a plate.

### Transform, on every object

| control | what it does |
|---|---|
| `Move` / `Rotate` | Which gizmo is armed. **Pressing `X` cycles Move, Rotate, Scale**, which the panel states on screen. |
| `Scale` | Scale. All three axes together, because a non-uniform imported model is almost always a mistake. |
| `Step` | The step size the numeric fields move by. |
| `Bring to camera` | Moves the object to where the camera is looking, for when it is lost somewhere in a large set. |
| `Level to Ground` | Drops it flat onto the ground plane. |
| `Locked. Unlock below to edit.` | Shown when the object is locked. |
| `Lock in place` / `Locked in place` | Locks it. **Locking removes the gizmo but does NOT stop the object being selected.** |

The axis labels can be scrub-dragged as well as typed into.

### Identity and export

| control | what it does |
|---|---|
| `Tag` | A short tag, shown on the object's box in the viewport. |
| `Description` | What this object represents. **This goes into the exported JSON**, so it is worth writing rather than leaving blank. It is how a downstream model is told what the gray box actually is. |
| `Unique ID: On` / `Off` | Whether this object carries its own ID in the export. |
| `Box Color` | The color of its bounding box. |

### Attachment

| control | what it does |
|---|---|
| `Attach To` | `None (free in scene)`, `Main Character`, or a `Side-Character`. |
| `Attach To Bone` | Which bone it rides once attached. |
| `Passengers` | On an object, a checkbox list of characters that ride inside it. A car on a path carries its passengers, and they keep performing while it moves. |

If no character exists, the panel says `Enable the Scene figure to attach a
prop.` That is the Mixamo gate again.

### Paths

| control | what it does |
|---|---|
| `Draw Path` | Starts drawing a path for this object. Click the ground to drop points. |
| `Done` | Finishes drawing. |
| `No Path` | Shown when there is none. |
| `Path Speed` | How fast the object travels it. |

An object on a path **keeps the height it was placed at**. It travels in X and
Z without dropping to the curve.

### Surfaces and passes

| control | what it does |
|---|---|
| `Opacity` | Transparency. |
| `Receive Shadows` / `Cast Shadows` | Shadow participation. |
| `Unlit` | Removes lighting response. |
| `Depth Plane` / `Auto plane` | How this object sits in the depth pass. |
| `Collider: On` / `Off` | Whether it acts as a collider. |
| `Send behind actor` | Pushes it behind the character in the composite. |

### Stage Direction `EXPERIMENTAL`

Marked experimental in the panel itself. `Cue: ghosted` is one of its states.
Treat anything here as unfinished, and say so if asked.

### Plate controls, only on a plate

A plate is a plane carrying a photograph or a video.

| control | what it does |
|---|---|
| `Load image…` / `Replace…` | Loads or swaps the still. |
| `Enter Plate Mode` / `Exit Plate Mode` | Plate mode locks the shot to this plate. While locked, the shot belongs to the plate. |
| `◤ THE SHOT, owned by this plate` | Shown on the plate that currently owns the shot. |
| `Another plate currently owns the shot.` | Shown on the others. **Only one plate owns the shot at a time.** |
| `Match camera…` | Opens the camera match, where you trace a floor rectangle, and optionally a wall, to solve the lens and camera height the photograph implies. |
| `Camera height` | How high the photographer's camera stood. In effect a size knob for the whole scene against the plate. |
| `World depth` | How far away the photograph hangs, and therefore how much space exists between the lens and the picture. |
| `Fit to shot` | Sizes the plate to the frame. |
| `key colour` | The color to key out. |

### Baked clips, only on a plate

| control | what it does |
|---|---|
| `Browse baked clips…` | Lists plates baked by the `On-Set Studio -- Plate Cache` node in ComfyUI. |
| `Change clip…` | Swaps the attached clip. |
| `Unbind` | Detaches it. |
| `Speed` | Playback speed. |
| `Frame offset` | Shifts which source frame lands on which timeline frame. |
| `Loop` | Loops the clip. |
| `Lock to timeline` | Ties clip playback to the timeline rather than free-running. |

The panel reports `<n> frames` and the clip's fps, or `fps unknown, using the
timeline` when the source did not carry one.

---

## Static light inspector `[DERIVED from static-inspector-v9]`

**Appears when:** a static light is selected, by clicking it in the viewport
with shot mode armed, or by clicking its name on the LIGHTING tab's `Lights`
page.

| control | what it does |
|---|---|
| `Move` / `Rotate` | Which gizmo is armed. |
| `On` / `Off` | Master power for this fixture. |
| `◎ Global` / `◉ Local` | Whether this fixture reaches into shots marked independent in GRIP. **`Global` is the default** and means it lights every shot. `Local` keeps it out of independent shots while still lighting ordinary ones. With no independent shot in the scene, this switch changes nothing. |
| `Intensity` | Brightness. |
| `Cone (°)` | Beam angle, on a spot. |
| `Range` | Falloff distance. |
| `Modifier` | The shaper on the nose. Changes beam width, edge feather, punch and shadow softness. |
| `Aim` | `None`, `Joint` or `Object`. `Joint` tracks a body part live through the animation. `None` means free, point it with the Rotate gizmo. |

### Bounce board only

| control | what it does |
|---|---|
| `◯ Disc` / `▢ Board` | Shape of the board. |
| `Size` | Board scale. **Area feeds the catch**, so a bigger board bounces more. |
| `Gain` | How much of the caught light it returns. |
| `Catching` | A live readout of how much light is landing on it. Below roughly `0.15` the panel says `too little; board is dark`. |

**`Catching` is the diagnostic.** A bounce board that does nothing is not
broken; it is not being hit by anything. Watch that number while moving the
board or the light.

A black board is a **negative fill**: it blocks light and is invisible at
render, so only its shadow shows.

---

## Camera Director block window `[DERIVED from camblock-inspector-v2]`

**Appears when:** a Camera Director block is clicked, in the GRIP tab's block
list or on the timeline's Camera lane, or with `Open block` in the Track
Inspector.

The window shows the block's speed over its length at the top (`speed over the
block (dashes = diamonds)`), then:

| control | what it does |
|---|---|
| `Move` | The preset: which move the block makes. |
| `When`: `Starts`, `Lands` | Each end can sit on a time, a story beat, the moment an actor arrives at a mark, the moment they start an act, or a diamond of yours. Move the beat or retime the animation and the block follows. |
| `Framing`: `Subject` | Who the block frames, and the shot size at each end: `Extreme close-up`, `Close-up`, `Medium close-up`, `Medium shot`, `Cowboy`, `Wide (full figure)`, `Extreme wide`. Sizes are measured on screen from the eyes to the chest, so a high or low angle still gets the size asked for. Each end says where the person's eyes sit in the frame. |
| `With` / `Over` / `Shoulder` / `Push past` / `Pass on` | The second person or object, for `Two-shot`, `Over the shoulder` and `Push past`. |
| `Camera`: `Angle`, `Height`, `Lands at`, `Lens`, `Arc` | The side and height round the person, where it lands, the lens, and how much it arcs. |
| `Move shape`: `Balance`, `Overshoot` | One speed curve for the whole move: balance sets where it is fastest, overshoot lets it pass and settle. For `Lead a walk` the speed follows the walk. |
| `Operator`: `Lag`, `Dead zone` | A human operator's follow: the camera catches up a little late, and ignores small moves. |
| `Diamonds` | The diamonds inside the block, `live` or `yours`. |
| `Regenerate` | Rebuilds this block's live diamonds. Yours stay put. |
| `Bake` | Makes every diamond in the block yours. The way out if a block does something unexpected. |
| `Remove block` | Removes the block; its diamonds stay, as plain diamonds of yours, which behave exactly as hand-placed diamonds always have. |

The Camera Director is new and has had little use on real scenes yet. If it
misbehaves, `Bake` or `Remove block` gets back to ordinary diamonds, and it is
worth reporting.

---

## Side-character inspector `[DERIVED from extrachar-inspector-v90]`

**Appears when:** an added character is selected. The main character has its
own inspector, below.

### Identity

| control | what it does |
|---|---|
| `Name` | The character's name. Goes into the JSON. |
| `Description` | Appearance or role. Goes into the JSON. |
| `Mesh` | The model. |
| `Copy Main Character` | Copies the main character's setup onto this one. |

### Boxes

| control | what it does |
|---|---|
| `BBOX` | Bounding box controls for this character. |
| `Joint Boxes: On` / `Off` | Per-joint boxes. |
| `Clear` | Clears them. |

### Animation

| control | what it does |
|---|---|
| `Load Clip…` | Loads an animation for this character. Reads `none` when there is none. |
| `Reset to T-Pose` | Returns to the rest pose. |
| `Delete Character` | Removes this character from the scene. |

### Actor Marks

An actor mark is a place you direct a character to go, with an instruction
attached.

| control | what it does |
|---|---|
| `⊕ Place Marks` | Enters mark placement. Click the ground to drop marks. |
| `Done` | Leaves placement mode. |
| `🎬 Perform` | Generates motion that walks the marks. |
| `🎯 Create Path` | Builds a path from the marks. |
| `Reuse` | Reuses a previous generation. |

Per mark, once one is selected:

| control | what it does |
|---|---|
| `Move` / `Rotate` | Gizmo for the mark. |
| `Leg` | Which leg of the journey this mark is. |
| `Linked` / `Free` | Whether the mark is tied to the sequence or standalone. |
| `Facing: Auto` / `Set` | Which way the character faces on arrival. `Auto` derives it; `Set` exposes an angle. |
| `Action` | What happens here. Blank means plain travel. The placeholder reads `a person walks. (blank = plain travel)`. |
| `arrives` | Timing for this mark. |
| `Interact` | `Touch` or `Pick up`, with `left hand` or `right hand`. |
| `Bind object…` / `Unbind` | Which object the interaction is with. |
| `On land` | What fires on arrival. |
| `Delete Mark` | Removes it. |

**Actor marks sit on the ground plane and cannot be given their own height.**
A character cannot be directed from one raised surface to another. If somebody
asks for a roof-to-roof move, that is the honest answer.

### Motion Path

| control | what it does |
|---|---|
| `◈ Draw Path` / `◈ Drawing…` | Draw a path on the ground. |
| `✥ Edit Points` / `✥ Editing…` | Edit the points afterwards. Click any ball to grab it, drag to move. |
| `◀ Prev` / `Next ▶` | Step through the points. |
| `Release` | Lets go of the held point. Reads `no point held` when none is. |
| `↻ Close Loop` | Closes the path into a loop, so the last leg follows back to point A. |

### Eyeline

| control | what it does |
|---|---|
| `👁 Eyeline: ON` / `OFF` | Whether the character's gaze is directed. |
| `Clamp` | How far the head is allowed to turn. |
| `+ Key` | Adds an eyeline keyframe at the playhead. |
| `Clear Keys` | Clears them. **All of them.** There is no way to clear a single eyeline key at present. |

---

## Main character inspector `[DERIVED from char-inspector-v45]`

**Appears when:** the main character's bounding boxes are being edited.

| control | what it does |
|---|---|
| `Character Name` | The name. Goes into the JSON. |
| `Character Description` | Appearance or role. Goes into the JSON. |
| `Grow All Boxes` | Expands every box at once by a single amount. |
| `Box Size` | Size of the selected box. |
| `Extend Sides` | Extends the box sideways. |
| `Box Color` | Color of the box. |
| `Label` | Short label shown on the box. |
| `Description` | Details for this region. Goes into the JSON. |
| `Joint Boxes: On` / `Off` | Per-joint boxes. |
| `Joints in this group` | Which joints a group contains. |
| `Color` | Group color. |
| `Delete Group` | Removes the group. |

---

## Hand and joint inspector `[DERIVED from inspector-v61]`

**Appears when:** any character bone handle is selected. What it shows depends
on which bone.

### On a hand

| control | what it does |
|---|---|
| the preset row | Ready-made hand poses. Click one to apply it. |
| `Both` | A checkbox in the header. When ticked, edits apply to both hands. The sliders always display the hand you picked. |
| finger sliders | One per finger: `Thumb`, `Index`, `Middle`, `Ring`, `Pinky`. Curl value shown to two decimals beside each. |

The thumb has a wider range than the other fingers, because negative thumb
curl is what drives a thumbs-up.

### On any other bone

The panel shows the joint's **anatomical** name rather than its rig name. The
handle on `LeftLeg` is the left knee, `LeftForeArm` is the left elbow,
`LeftArm` is the left shoulder, `LeftUpLeg` is the left hip. Use the
anatomical name when talking to somebody; it is what the panel shows and what
they mean.

It also shows the interaction hint for that bone:

- On a hand or foot: `Drag gizmo: rotate · X + drag: IK move · Double-click: pin`
- On an aimable joint: `Drag gizmo: rotate (FK) · X + drag: move joint`
- On the Hips: `Drag gizmo: rotate · X + drag: move figure`
- Otherwise: `Drag gizmo: rotate (FK)`

**Those hints are the answer to most posing questions.** `X` plus drag is how
you move rather than rotate, and double-clicking an effector pins it.

**The `✕` hides the panel without dropping the selection**, so a wrist can be
posed with the box closed.

---

## Splat inspector `[DERIVED from splat-inspector-v4]`

**Appears when:** a splat's name is clicked in the Environment tab.
**Not** by clicking the splat in the viewport. There is no gizmo for a splat
and no viewport picking; placement is numeric only.

| control | what it does |
|---|---|
| `Move` `X` `Y` `Z` | Position in world centimeters. |
| `Rotate` `X` `Y` `Z` | `X` is pitch, tipping the cloud forward and back. `Y` is yaw, spinning it around the set. `Z` is roll, banking it. The tooltips carry the cinematography names. |
| `Scale` | Scales the whole cloud. Roughly `100` converts SHARP meters to Mixamo centimeters. |
| `Remove Splat` | Removes **this** splat. Other splats stay. |

The panel notes that the backdrop only appears in color and pose captures.

---

# Recipes

Ordered walkthroughs for real tasks. When somebody asks "how do I", start
here, then use the reference sections above for the detail on any single
control.

Steps marked **[order inferred]** are sequences assembled from how the
controls work rather than confirmed against somebody doing it. They are
probably right. Treat them as slightly less certain than the rest.

---

## Recipe: first run, from nothing to a figure on screen

1. In ComfyUI, add the **`On-Set Studio`** node.
2. Press **`Open On-Set UI`** on that node. The editor opens in a new tab.
3. Open the **`CHARACTER`** tab (03) on the left. It opens on its `Cast` page.
4. Press **`Import FBX…`** and choose a Mixamo-rigged FBX.
5. Under `Mixamo`, press the **`Off`** button. It becomes **`On`**.

The figure appears.

**If there is no FBX to import:** the user downloads one free from
mixamo.com with an Adobe account. `X Bot` and `Y Bot` are the recommended
starting figures. On-Set Studio does not ship a character because Mixamo's
models are Adobe's to distribute.

**If a 404 for a model file appears in the browser console on a clean
install:** that is expected. The editor looks for a model, does not find one,
and says so. It is not an error.

---

## Recipe: build a set

**Prerequisite:** none. The ENVIRONMENT tab works with no character loaded.

1. Open the **`ENVIRONMENT`** tab (02).
2. Add geometry: **`Box`**, **`Sphere`**, **`Cylinder`**, **`Cone`**,
   **`Plane`**, **`Plate`** or **`Ground`** from the `Add Shape` section, or
   **`Import Mesh…`** for your own FBX, OBJ or GLB.
3. Select an object, in the viewport or from the `Objects` list. Its inspector
   opens on the right edge.
4. Place it. **`Move`** and **`Rotate`** arm the gizmos, and **pressing `X`
   cycles Move, Rotate, Scale**. The numeric fields can be typed into or
   scrub-dragged.
5. **Write a `Description`.** This goes into the exported JSON and is how a
   downstream model is told what a gray box represents. Leaving it blank
   exports an unnamed box.
6. Turn on **`Stage Box`** if the set needs bounding. It draws floor, walls
   and ceiling as guide grids, sized by its `width`, `depth` and `height`
   fields, and never appears in a capture.

**If an imported model looks wrong:** turn on
**`Normalize Materials: On`** in the Materials section, then press
**`Rebound`**. That converts imported materials to PBR so they light
consistently.

**If an object cannot be found in a large set:** select it in the `Objects`
list, or in the SCENE tab's `Everything` page, then press
**`Bring to camera`** in its inspector.

---

## Recipe: make a character walk somewhere

**Prerequisite:** a character loaded and switched on.

1. Select the character. For an added character its inspector opens on the
   right edge.
2. Press **`⊕ Place Marks`**.
3. Click the ground where the character should go. Each click drops a mark.
4. Press **`Done`** to leave placement mode.
5. Select a mark to set its **`Facing`**, its **`Action`**, and any
   **`Interact`** behavior.
6. Press **`🎬 Perform`**. Motion is generated that walks the marks.

**Marks sit on the ground plane.** They cannot be given their own height, so a
character cannot be directed from one raised surface to another.

**`🎯 Create Path`** builds a path from the marks instead, if you want the
route without generating a performance.

---

## Recipe: send an object along a path

**Prerequisite:** the object exists in the set.

1. Select the object. Its inspector opens on the right edge.
2. Press **`Draw Path`**.
3. Click the ground to drop points along the route.
4. Press **`Done`**.
5. Set **`Path Speed`**.

**The object keeps the height it was placed at.** It travels in X and Z
without dropping onto the curve, so a light fixture or a prop above the floor
stays where it was put.

---

## Recipe: seat a character inside a vehicle

**Prerequisite:** the vehicle object and at least one character both exist.
**[order inferred]**

1. Select the vehicle object. Its inspector opens on the right edge.
2. Find the **`Passengers`** list and tick the characters that ride in it.
3. Position the vehicle where it should start, or give it a path.

The seated characters ride the object, including along a path, and **keep
performing while they ride**. An animation on a passenger continues to play as
the vehicle moves.

**A seated character can make the vehicle hard to click**, because character
control handles draw in front of everything and win the click.

---

## Recipe: animate with a Mixamo clip

**Prerequisite:** a character loaded and switched on.

1. Open the **`Timeline`** from the bottom strip.
2. Press **`Load Clip…`** and choose a clip. It lands in the library.
3. **Drag the clip from the library onto a lane.** Loading does not place it.
4. Adjust the block: **`Speed`**, **`Trim In`**, **`Trim Out`**,
   **`Extend`**.
5. To sequence several clips, drop another block after the first.

**If the character teleports between two clips:** turn **`Tween: On`** for
the second block. Tween interpolates the gap between one block's end pose and
the next block's start.

**`Repeat → End`** repeats a block to the end of the timeline.

---

## Recipe: generate original motion with ARDY

**Prerequisite:** ARDY is installed and its local service is running. It is
entirely optional; if it is not running, nothing here generates and that is
expected rather than broken.

1. Open the **`Timeline`**.
2. In the ARDY section, type a description in the prompt field. The
   placeholder shows the shape: `a person walks in a circle`.
3. Set a **`Seed`**, or press **`random`**.
4. Press **`⚡ Generate`**. It shows `Generating…` while it works.
5. The clip arrives and can be used like any other block.

**Describe mechanics, not genre.** ARDY was trained on behavior
descriptions. "Rises onto the balls of the feet, one leg extended behind, arms
overhead, turns slowly" works. Naming a dance style does not, because styles
it was not trained on will not appear however they are named.

**After generating, press `Free VRAM`** before running ComfyUI. ARDY holds
roughly 14 GB with the model loaded. This is the answer when ComfyUI reports
out of memory after a generation.

**`◈ Waypoints: ON`** shows the waypoints a generated clip was built around.

---

## Recipe: make a camera move

**Prerequisite:** something to point at.

1. Open the **`GRIP`** tab (05).
2. Press **`+ New Shot`**. The dropdown beside it picks the module the shot
   starts with; leave it on camera.
3. Press **`+ Track Point`**. A diamond appears in front of the subject at the
   current time.
4. Move that diamond to where the camera should start.
5. Press **`+ Track Point`** again for the next position, and move it.
6. Select a diamond. Its inspector opens on the right edge.
7. Set **`Arrives at (s)`** so the timing is right.
8. Set **`Aim`**: `Path`, `Joint`, `Compose`, `Object`, `Manual` or `Main`.
9. Set **`Roll`**, **`Spin`** and **`Lens`** if the shot needs them.
10. Set a **`Transition (arriving)`** if the move should ease rather than
    snap. Nothing eases unless you ask.

**To pan rather than cut between two positions**, give the two diamonds
different **`Aim`** targets. The camera pans between them, so head to hand
reads as a move.

**For a locked-off camera that pans, rolls or changes lens without moving**,
set the points to **`Keyframe`** rather than **`Track point`**. Same controls,
same timing, no travel.

**To keep a face on a third of the frame rather than dead center**, use
**`Compose`** aim instead of `Joint`.

**To turn one leg into a push, pull or arc**, select the diamond it arrives at
and use **`Insert move…`** in its `Transition (arriving)` section.

**Only the active shot's rail and diamonds are drawn.** Every shot's cameras
and lights stay visible. **Click another shot's camera in the viewport to
switch to that shot.**

---

## Recipe: let the Camera Director build a move

**Prerequisite:** a shot (GRIP tab), and a character to frame.

1. Open the **`GRIP`** tab (05) and make the shot active.
2. Put the playhead where the move should start.
3. In the **`Camera Director`** section, pick the move from the preset
   dropdown (for example `Slow push` or `Arc on a turn`) and who it frames.
4. Press **`+ Add block`**. The block takes that stretch of the shot and
   places its diamonds.
5. Click the block to open its window on the right edge. Set the shot size at
   each end under **`Framing`**, and tie **`Starts`** and **`Lands`** to a
   time, a story beat, a mark or an act under **`When`**.
6. Shape the speed with **`Balance`** and **`Overshoot`**, and add an
   operator's feel with **`Lag`** and **`Dead zone`**.

**Retiming the animation or moving a beat moves the block with it.** Diamonds
it made are `live` and get rebuilt; drag one and it becomes `yours`, and the
block leaves it alone.

**If a block does something unexpected:** **`Bake`** makes every diamond
yours, or **`Remove block`** leaves its diamonds as plain diamonds.

---

## Recipe: make the camera ride a subject

**Prerequisite:** a shot with at least one track point, and a subject to ride.

1. Open the **`GRIP`** tab and make the shot active.
2. **Select the FIRST diamond of that shot.** The tether controls exist on the
   first diamond only. If they are not showing, the wrong diamond is selected.
3. Set the tether target: a character bone, or an object.
4. Choose **`Gyro: horizon`** to keep the rail level while it rides, or
   **`Gyro: rides`** to take the subject's rotation too.

The ordinary move between track points still runs on top of the ride.

---

## Recipe: light a scene

**Prerequisite:** a character, if you want the presets to have a face to work
from.

**The fast way:**

1. Open the **`LIGHTING`** tab (04) and turn to its **`Lights`** page.
2. Pick a preset and choose whose face frames the setup.
3. Press **`Build`**. A classic portrait or cine setup is placed around that
   face.
4. Press **`⇄ Mirror`** to flip the preset lights across the face plane.

**`Build` strikes the previous preset's lights** and builds the new setup.
Hand-placed lights are untouched. `⇄ Mirror` also moves preset lights only.

**By hand:**

1. On the same page, press **`+ 🔦 Spot`**, **`+ 💡 Point`** or
   **`+ ◐ Bounce`**.
2. Click the light's name in the list to arm its gizmo and open its
   inspector.
3. Set **`Intensity`**, **`Cone (°)`**, **`Range`**, **`Modifier`** and
   **`Aim`**.

**Lights that should move with the camera** go on the camera's rail instead:
GRIP tab, `Modules`, `+ Add`.

**For a realistic dark scene**, on the LIGHTING tab's **`Stage & Sun`** page
set **`Lighting`** to **`Manual`**. That turns off the neutral studio fill so
placed lights are the only illumination. **`Kill House Lights`** goes further
and kills the wash and the fill together.

**If a bounce board is not glowing**, it is not being hit. Watch the
**`Catching`** number in its inspector while moving the board or the light.
Below about `0.15` it says `too little; board is dark`.

**If shadows land at the wrong height with imported terrain**, turn
**`Ground Shadows: Off`** on the `Stage & Sun` page. The catcher plane sits at
the stage floor, which is not where imported terrain is.

---

## Recipe: light with the sun

**Prerequisite:** none, though a camera shot makes the aim meaningful.

1. Open the **`LIGHTING`** tab (04), **`Stage & Sun`** page, or flip **`Sun`**
   on the status strip.
2. Press **`Sun: Off`** so it reads **`Sun: On`**. The house lights park.
3. Aim it: one of **`Front`**, **`Left`**, **`Right`**, **`Back L`**,
   **`Back R`**, or type **`From cam°`** and **`Height°`**. Or click the amber
   sun marker in the viewport and move it with the gizmo.
4. Set the fill with **`Sky`** and **`Sky colour`**.
5. If the shadows are soft or crawl through a camera move, raise
   **`Shadow detail`** or set **`Shadow area`** to **`Around the action`**.

**For an indoor set**, pick a scene spot or point light under **`Key light`**
instead of `Sun`. The light passes then use that light.

**The sun passes** are picked in the OUTPUT tab: each Output's list has them
under `Sun and shadow`.

---

## Recipe: use lights from more than one shot at once

Lighting accumulates across shots by default. Nothing needs enabling.

- **`◎`** on a shot, the default, means shared. Its lights burn alongside every
  other shared shot's lights.
- **`◉`** means independent. That shot lights itself alone: its lights do not
  reach other shots, and theirs do not reach it.

**The bubble works both ways.** Marking a shot independent makes the rest of
the scene's lighting disappear from it, which looks like a fault the first
time.

**Static lights reach everywhere by default.** To keep one out of independent
shots, select it and set **`◉ Local`** in its inspector. With no independent
shot in the scene, that switch changes nothing.

---

## Recipe: match a shot to a photograph

**Prerequisite:** the photograph. **[order inferred beyond step 4]**

1. Open the **`ENVIRONMENT`** tab and add a **`Plate`**.
2. Select the plate. Its inspector opens on the right edge.
3. Press **`Load image…`** and choose the photograph.
4. Press **`Enter Plate Mode`**. The shot locks to this plate.
5. Press **`Match camera…`**.
6. Trace a floor rectangle on the photograph, and a wall if there is one.
7. Adjust **`Camera height`** for how high the photographer's camera stood.
   In practice this is a size knob for the whole scene against the plate.
8. Adjust **`World depth`** for how far away the photograph hangs, and
   therefore how much space exists between the lens and the picture.

**Only one plate owns the shot at a time.** Other plates show
`Another plate currently owns the shot.`

**The shot stays locked while plate mode is on.** Unlock it from the View
Finder if that is what you want.

**Tracing tips from the panel itself:** if every rectangle sits near the
horizon the lens can be wrong by a large margin, so draw one more on paving
close to the camera. One-point perspective needs both floor directions to
recede, or add a wall for the uprights.

---

## Recipe: use a video as a plate

**Prerequisite:** the video file, and ComfyUI running.

1. In ComfyUI, add the **`On-Set Studio -- Plate Cache`** node.
2. Give it the footage: either an `images` batch, or a `video_path`.
3. Set `name`. Set `width` and `height`, or leave both at `0` to keep the
   source size. Setting one and leaving the other at `0` keeps the aspect.
4. Run it. The plate bakes into
   `ComfyUI/output/on_set_studio/plate_cache/`.
5. In the editor, select a plate object.
6. Press **`Browse baked clips…`** and pick the baked clip.
7. Set **`Speed`**, **`Frame offset`**, **`Loop`** and
   **`Lock to timeline`** as needed.

**A single image can be baked too.** The only benefit is convenience: it then
appears in the list instead of needing to be located and loaded each time.
**The camera match workflow is identical for a still and a baked clip.**

**`fit` and `anchor` on the node are only consulted** when both `width` and
`height` are set and the requested shape differs from the source.

---

## Recipe: put a filmed actor into a set

**Prerequisite:** a green or blue screen clip, and the footage tools installed
(the README's "Optional: footage tools"). The Sun on, or a Key light picked,
for the Actor card to show. **[order inferred for the editor steps]**

In ComfyUI:

1. **`On-Set Studio -- CorridorKey: Key a Clip`.** Set `clip_path`,
   `input_colour` (what the camera recorded), and `output` to
   `EXR, linear (for compositing)`. Run it.
2. **`On-Set Studio -- COLMAP: Solve Camera`.** Wire the keyer's
   `result_folder` into `ck_result_folder`. Leave `lens_mm` at 0 if the lens
   is unknown. Run it, and read the verdict on the report's first line.
3. **`On-Set Studio -- Plate Cache`**, with `video_path` set to the solve
   folder's `images` folder, so the footage can sit behind the set.
4. **`On-Set Studio -- Actor Card Bake`.** Wire the keyer's `result_folder`
   into `ck_result_folder` and give it a `name`. Run it.
5. Optional: **`On-Set Studio -- Body Track`** on that card, for a stand-in
   body. For several people, see the Body Track node above.

In the editor:

6. **`FOOTAGE`** tab (06), `Camera` page: press **`Load solve.json…`** and
   pick the `solve.json` from the solve folder.
7. Under that solve, pick the baked plate under **`Footage`** and press
   **`Look through`**. Build the set on the cyan **`Points`**.
8. If the floor is tilted, use **`From the floor dots`**, or set **`Level`**
   by hand.
9. `Actor` page: pick the bake under **`Actor card (his shadow)`** and press
   **`On`**.
10. Optional: pick the body track under
    **`Stand-in body (his shadows and light)`** and press **`On`**. Turn **`Body: shown`** on to check the fit,
    and use **`Grow`** and **`Head grow`** for clothes and gear.
11. In the OUTPUT tab, pick the passes you need from the `Sun and shadow`
    and `Stand-in body (filmed actor)` groups, and send.

**If the scale is wrong** (the set too big or small against him), set
**`Actor height`**, or type a number into **`Typed scale`**. With stand-in
bodies loaded, the bodies set the scale by themselves; the `Scale:` line says
which ruler is in use.

**Known limits worth saying:** the footage work has been tested on one shot so
far; a leg hidden behind the other can be lost for a few frames; stepping onto
a box or step is not handled yet.

---

## Recipe: choose what gets sent, and send it

1. Open the **`OUTPUT`** tab (07).
2. On the **`Frame`** page, under `Image Size`, pick a **`Model Target`**, or
   set the size by hand.
3. On the **`Passes`** page, under **`ComfyUI Outputs`**, set each of the four
   slots:
   - the **map** it carries, from the dropdown (the line under it says what
     the pass is for);
   - **`Frame`** for one image at the playhead, or **`Video`** for every frame
     of the range.
4. **Set unused slots to `None: output disabled`.**
5. Press **`SEND TO COMFYUI`** at the top of the window.
6. The editor renders. A sequence renders every frame from the start, one at a
   time. **`STOP SENDING`** cancels it.
7. In ComfyUI, press **`Run`**. Nothing happens on the ComfyUI side until you
   do.

**If the send stops with a message**, an output is set to a pass that would be
blank. The message says which and where to fix it; the same reason shows in
amber under that slot.

**Still or sequence is per slot, not global.** One slot can carry a single
reference frame while another carries the full move.

**`None: output disabled` does not send a blank image; the pass is not
rendered at all.** A four-slot send costs four renders per frame, which is
punishing over a sequence. **This is the first thing to change when a send is
slow.**

**Which socket is which:** the four slots map to `out_1` to `out_4` on the
`On-Set Studio` node, in order. The `slot_labels` output reports the current
routing as JSON if a workflow wants to check.

**For the shot's numbers**, add the **`On-Set Studio -- Scene Data`** node:
`fps`, `frame_count`, `duration`, `in_frame`, `out_frame`, `still_frame`,
`width`, `height`, `aspect`. `frame_count` wires straight into a latent video
node.

---

## Recipe: save and reload work

**To save everything:** open the **`SCENE`** tab (01), `Save` page, `Ground
Plan`.

- With nothing saved open, press **`Save as Stage...`** and type a name. That
  saves the set as a **Stage**.
- For a shot of its own on that set, with the Stage open, stage the shot and
  press **`New Scene...`**. Later, **`Save Scene`** saves only what that shot
  changes.
- With a Stage open, **`Save Stage`** saves over it (every Scene on it picks
  up the change); with a Scene open, **`Save Scene`** saves over the Scene.
- To branch, use **`Copy`** on a row in the list, or **`Save as new
  Stage...`**.

To reload, click a row in the list and press **`Open`**.

A saved plan contains the set, the characters, the animation, the shots, the
Camera Director blocks, story beats, lighting, camera solves and footage
settings.

**`Save Anim` is not this.** It saves only the animation currently on the
model, with no set, lights or camera.

**`Save` / `Load` under Pose (CHARACTER tab, Cast page) is not this either.**
That writes the current bone positions to a JSON file, for custom poses.
Saved poses do not work in the timeline.

**Save often.** Undo does not cover every action, and pressing it can undo
something other than the thing just done.

**If a reloaded plan reports missing files**, a `Missing Files` block appears
in the SCENE tab. Press **`Locate…`** to point at each file, then **open the
plan again**. Locating alone does not place them.
