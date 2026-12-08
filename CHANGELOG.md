# Changelog

All notable changes to On-Set Studio are recorded here, newest first.
Nothing is ever removed from this file. A fixed bug moves out of Known Issues
and into the release that fixed it, so the history stays readable.

Each release lists its internal **build string**. That is the same string the
in-app issue report prints, so a report always says exactly which release it
came from.

---

## 1.1.0

**Build: editor-v399 / app-v67 / nodes-v21**

The biggest release since launch. Real footage now comes onto the virtual
stage: solve the real camera from a clip, key the actor, and he stands in your
set as a card and a tracked 3D body that cast his real shadows. Alongside
that: a sun, the Camera Director, and a rebuilt interface.

Seven ComfyUI nodes are new. The existing nodes keep their inputs and outputs,
so saved workflows still load. The footage nodes need outside tools of their
own (CorridorKey 2.0, COLMAP, ffmpeg); they are optional, and the README's
"Optional: footage tools" says how to set them up.

### Added

**Real footage (the new FOOTAGE tab)**

- **Camera Solve (FOOTAGE tab, Camera page).** **Load solve.json…** loads the
  real camera of a filmed clip, solved by **On-Set Studio -- COLMAP: Solve
  Camera**. It becomes a GRIP shot whose camera follows the real one frame by
  frame, and the solve sets the timeline's fps.
  - **Look through** views the shot through the solved camera.
  - **Footage** puts a baked plate cache of the clip behind the set
    (**Behind set**, **Over 50%** or **Off**). It shows only in the View
    Finder and never in an output.
  - **Points** shows the 3D points the solve found on the real set, as cyan
    dots to build your set on. An orange ring and post mark where the actor
    is on each frame and how tall he measured there.
  - **Actor height**, **Tallest pose** and **Typed scale** set the solve's
    scale; the **Scale** line says which ruler is in use.
  - **Remove** (press twice) takes a solve away. Each solve shows its lens and
    point count, so two solves of one clip can be told apart.
- **Level (FOOTAGE tab, Camera Solve).** A solve whose floor came out tilted
  can be levelled: the whole solve (camera path, its dots, the actor's path
  and the Actor card) turns together round his floor spot, so the picture
  through the solved camera does not change and only the floor, the sun and
  the set turn to sit right around him. Two angles by hand (**fwd/back**,
  **left/right**), or measured: **From the floor dots** finds the floor among
  the solve's dots (wall dots are left out), **From his feet** finds it through
  where the stand-in body's feet are over the clip (works when he walks across
  the floor). **Reset** puts it back as solved. Saved with the ground plan.
- **A POOR camera solve says why.** Under its name, in a red box: too few
  frames placed (and the usual causes), a high error, too few points,
  separate pieces, no floor found, the lens warnings, and no ruler. Other
  solves list their warnings in a dimmer line.
- **The stand-in bodies set a camera solve's scale.** SAM 3D Body tracks
  people in meters, so the scale at which the bodies stand on the solve's
  floor is the solve's real scale. With no **Typed scale** and no typed
  **Actor height**, the solve takes its scale from the bodies whenever they
  are loaded for its shot (every tracked frame of every person, the middle
  value), ahead of the actor-against-the-model ruler. Bodies tracked with
  another lens than the solve's are not used, and the **Scale** line says so.
- **Actor card (FOOTAGE tab, Actor page).** The keyed actor stands in the set
  as a card that casts his real shadow and lines up with the footage through
  the solved camera. Pick a card baked by **On-Set Studio -- Actor Card Bake**.
  - **Offset** shifts him in frames if he runs early or late against the
    solve; **Cut** sets how much of his matte counts as him.
  - **Feet: measured** / **Feet: solve** choose where his feet are, **Stand:
    upright** / **Stand: facing** how the card stands, and **Lift** raises or
    sinks him along the camera's line of sight, so he still lines up.
  - **Look: lit** previews him lit by the sun and sky in the viewport.
    **Mannequin shadow: off** stops the mannequins casting while the card is
    on, so he has one shadow, not two.
  - The card shows while the Sun is on or a Key light is picked.
- **Stand-in body (FOOTAGE tab, Actor page, under the Actor card).** A 3D body
  that follows the filmed actor, tracked by **On-Set Studio -- Body Track**, so
  his shadows and the light on him come from a real shape instead of a flat
  card. Pick a body track in **Stand-in body (his shadows and light)** and
  press **On**. Under it:
  - **Body: shown / hidden** draws it see-through in the viewport, to check
    the fit against the footage.
  - **Feet: planted / as tracked**: a foot that is really standing is slid
    back onto the ground; a lifted foot is left alone.
  - **Card extras: on / off**: the Actor card still casts where the body does
    not cover him, so a rifle, slung gear and straps keep their shadow.
  - **Smooth**, **Lift** (cm), **Contact reach** (cm: how far the dark patch
    spreads from where he touches the ground), **Grow** (cm: a fuller body all
    round, for clothes and gear; his soles stay where they rest) and **Head
    grow** (cm: the head alone, for a helmet).
  - A status line saying the frame, his distance from the camera and how he
    rests.
- **The stand-in bodies stand on their feet.** Each person's heels and toes
  are tracked against the floor over the whole shot: a heel or toe that sits
  at the floor and holds still is down, and every frame's distance is worked
  out at once so the down points stay on the floor and do not slide, the body
  moves smoothly, and nothing goes below the floor. A lifted leg, a
  heel-then-toe step and feet out of the picture all follow from that.
  **Smooth** sets how smoothly they move; 0 treats every frame on its own. On
  the test shot the frame-to-frame wobble of the hips went from about 5 to 6 cm
  down to about 1 cm.
- **Several people on one card (Body Track, new Card Frames node).** When the
  Actor card holds more than one person, ComfyUI's own SAM 3 finds each of
  them: **On-Set Studio -- Card Frames** gives the card's frames as pictures,
  **Run SAM3 Video Track** (text "person") follows each person, and Body
  Track's **track_data** input tracks every person on their own, saving one
  body track each (`<name>_p0`, `<name>_p1`, numbered as SAM 3's preview
  numbers them) with that person's matte. Frames where people overlap are
  listed in the report, a clear identity swap between two frames is undone,
  and someone seen on only a few frames is left out. **people** picks who
  (empty = everyone). Without track_data, Body Track works on one person.
- **People: one card each (FOOTAGE tab, Actor page, under the stand-in
  body).** With a body track picked that is one of several people of the
  card, **One card** switches to **Split: one card each**: every person gets
  an Actor card of their own, cut to them and standing at their own feet, and
  a stand-in body of their own, all at once. Every sun and Body pass sees all
  of them. Each person has an **On** / **Off** button; Off leaves them out of
  the shot (no card, no body, no shadow). Their feet are found on their own
  matte; pixels in nobody's matte (a held rifle SAM 3 left out) go with the
  nearest person. Each person also has their own **Smooth**, **Lift**,
  **Grow** and **Head grow**, under their name.
- **On-Set Studio -- Body Track node.** Tracks the actor's body through the
  Actor card's frames with SAM 3D Body (ComfyUI's own), with the card's matte
  as the guide, and saves the track for the stand-in body. Optional hand
  refinement and smoothing. Needs a ComfyUI recent enough to include SAM 3D
  Body and its model in `models/detection`.
- **Footage nodes: CorridorKey, COLMAP and the Actor Card bake.** Everything
  the FOOTAGE tab reads can be made with On-Set Studio alone. All four are
  optional, under **On-Set Studio > Footage** in the Add Node menu, and need
  their own tools installed (README, "Optional: footage tools"):
  - **On-Set Studio -- CorridorKey: Key a Clip** keys a green or blue screen
    clip with CorridorKey 2.0, once, and reuses the saved key after that. Log
    footage (S-Log3) is converted to linear light first. Drag a box on the
    node's picture to key only what is inside it.
  - **On-Set Studio -- CorridorKey: Load Result** reads a saved key back as
    IMAGE + MASK.
  - **On-Set Studio -- COLMAP: Solve Camera** works out the real camera on
    every frame, with the actor masked out, and writes the `solve.json` that
    **Load solve.json…** reads. With `lens_mm` at 0 it finds the lens itself.
  - **On-Set Studio -- Actor Card Bake** writes the keyed actor into the plate
    cache for the **Actor card**.
  - Without their tools the nodes still load and the rest of On-Set Studio is
    untouched. Running one names everything missing in one message (the
    CorridorKey or COLMAP folder, ffmpeg, ffprobe) and where to read about it.
- **On-Set Studio -- Sapiens2 (normals and parts) node.** His real body's
  normals and body-part masks from the footage, with Meta's Sapiens2. Needs the
  ComfyUI-Sapiens2 pack (its **Sapiens2 Loader** feeds this node) and a normal
  and/or seg checkpoint in `models/sapiens2`; no model ships with On-Set.
  - Crops round the actor's matte before the model sees him (a steady box for
    the clip, or one that follows him), so a small figure in a wide frame
    still gets the model's full detail.
  - Normals come out the same way as **Body: normals, camera space** (x right,
    y up, z toward the camera, black outside him), as 16-bit PNG frames. Which
    way the model's own axes point is measured from the actor's outline and
    written in the report; the **axes** setting can lock it.
  - Body parts (face and neck, hair, hands, arms, legs, torso, clothing and
    more, 29 in all) as a color picture and as a part-number picture, for
    masks.
  - Calms the model's frame-to-frame flicker: each frame is averaged with its
    neighbors only where the footage itself has not changed, so moving parts
    stay sharp (**steady_frames**, **steady_tolerance**).
  - Outputs normals, parts, part numbers and his matte as images.
  - Reads his frames from the Actor card, from any images, from any **Folder
    of frames** (paste a folder of PNGs into `frames_folder`, and optionally
    his matte frames into `matte_folder`), or from a project folder under
    `output/projects`. With no matte, the parts model finds him first.
  - Uses plain attention for its own run when ComfyUI runs with
    `--use-ck-attention` (the same fix as Body Track), and can free its VRAM
    afterwards.

**Light**

- **Sun & Sky (LIGHTING tab, Stage & Sun page).** One sun that casts shadows
  from every object onto every object, plus a sky fill. **Sun: On** turns it
  on; **From cam°** and **Height°** aim it from the shot camera, and the
  **World** line says where that puts it. **Sky** and **Sky colour** set the
  fill, **Shadow detail** and **Shadow area** (**Around the action** or
  **Whole set**) where the shadow's detail goes. While it is on, the house
  lights and the studio fill are parked, and they come back when it is off.
- **Sun marker.** While the Sun is on, an amber ball and a line show where it
  is, in the viewport and the ortho views. Click the ball and move it with the
  Move gizmo like any other object; the sun follows, and **From cam°** and
  **Height°** follow it. It never appears in any output, in the View Finder or
  in the depth range.
- **Key light (LIGHTING tab, Sun & Sky).** The light passes (Sun shadow, Sun
  light, Sun on actor, Actor shadow, Light ball, and the Body passes on light)
  can use a scene spot or point light instead of the sun, for indoor sets.
  That light alone, its shadows (cast for the pass even when its own shadow
  switch is off), and for a point or spot light the direction from where it
  stands: shadows spread out from it, Body "facing" looks toward it pixel by
  pixel, and the Light ball takes its color and its direction as the actor
  sees it, with a dim neutral fill when the sun is off. The Actor card shows
  with the sun off once a key light is picked. The choice follows the light
  when it is renamed or a light before it is deleted, and says so under the
  list when the light is switched off or gone.
- **Five light passes.** **Sun shadow** (white where the sun reaches, black in
  shadow), **Sun light** (everything as white clay lit by the sun alone),
  **Sun on actor** (the Actor card, lit or in shadow), **Actor shadow only**
  (black only where the actor's shadow falls) and **Light ball** (a white
  sphere lit by the sun and sky, a lighting reference to match). With a
  stand-in body on, **Actor shadow only** and the sun passes use the body
  instead of the card.
- **Six Body passes from the stand-in body**, each its own layer for a
  compositor. The "on him" passes are black outside him; use them inside his
  matte.
  - **Body: contact shadow on the set**: white in the open, dark where his
    body blocks the sky above the ground and where he touches it.
  - **Body: set shadow on him**: where the set's shadows (the trees) fall on
    him.
  - **Body: his shadow on himself**: his arm shading his chest and the like.
  - **Body: sun facing**: how square each part of him is to the sun.
  - **Body: normals, camera space**.
  - **Body: silhouette, white on black**.

**Camera**

- **Camera Director (GRIP tab).** A camera layer on top of GRIP that builds a
  move for you from film grammar, instead of you placing and timing every
  diamond. Add a **block** to a shot (GRIP tab, Camera Director section: pick
  a preset and who it frames, then **+ Add block** at the playhead) and it
  owns that stretch of the shot, generating the diamonds inside it.
  - **Eight presets:** Slow push, Pull out / reveal, Arc on a turn, Lead a
    walk, Two-shot, Over the shoulder, Crane up and out, Push past (reveal).
  - **Shot sizes** from extreme close-up to extreme wide, measured on screen
    from the eyes to the chest, so a high or low angle still gets the size you
    asked for. Each end of a block says where the person's eyes sit in the
    frame (for example on the left third).
  - **One speed curve for the whole move**, so the camera no longer changes
    speed with a jolt at every diamond. You shape it with balance (where it is
    fastest), landing (how long the settle is) and overshoot. Every diamond is
    still passed exactly at its own time.
  - **Anchors:** each end of a block can sit on a time, a story beat, the
    moment an actor arrives at a mark, the moment they start an act, or a
    diamond of yours. Move the beat or retime the animation and the block
    follows.
  - **Live and yours:** diamonds a block made are live (violet) and are
    rebuilt when the scene changes. Edit or drag one and it becomes yours
    (amber); the block never moves it again, it only keeps shaping the speed
    around it.
  - The block opens its own window on the right (click it in GRIP or on the
    timeline) with the framing, side and height round the person, lens, arc,
    speed shape, operator lag and dead zone, and the second person or object
    for Two-shot, Over the shoulder and Push past.
  - Blocks and story beats are saved with the ground plan. Scenes saved before
    this release load unchanged, with every diamond yours.
- **Compose aim (Track Inspector, AIM row).** Keeps a person's eyes on a
  chosen spot of the frame with the horizon level, instead of dead center the
  way Joint aim does. Turning it on measures where they sit now, so the
  picture does not jump. Lag and dead zone give it an operator's follow.
  Scrubbing to a frame and playing into it give the same picture.
- **Insert move (Track Inspector, Transition section).** Rebuilds the leg
  arriving at a diamond as a push, a pull or an arc that lands exactly on that
  diamond, so A to B can become A, B, C, D without placing them by hand.
- **Story beats and Camera lanes on the timeline.** Beats are your own
  labeled moments ("she realizes"): + adds one at the playhead, drag to move,
  double-click to rename, Delete to remove. The Camera lane shows the active
  shot's blocks, moved and trimmed like animation blocks, with a tick for each
  diamond.
- **View Finder pop-out.** The **⧉** button on the View Finder opens it in its
  own window at full size, for a second monitor. Double-click that window for
  full screen. There is still one render per frame; only its size changes.

**Animation**

- **Turn field per clip block (Timeline, selected block).** Turns a block by a
  number of degrees about its own first frame, and the blocks after it
  continue from the new facing. For captured clips that run a few degrees off
  their Motion Path. Positive turns the character to its own left.

**Saving**

- **Stages and Scenes (SCENE tab, Ground Plan).** A ground plan is now either
  a **Stage** (the set; every plan saved before this release is one) or a
  **Scene** (one shot on a Stage, keeping only what that shot changes). The
  card at the top says what is open, and only the buttons that make sense for
  it show: **Save Stage**, **Save Scene**, **New Scene...**, **Save as
  Stage...**, **Save as new Stage...**, **Open its Stage**. The list is a
  tree, each Stage with its Scenes under it; a row's own buttons are **Open**,
  **Rename**, **Copy** and **Delete** (asks twice). A Scene never saves into
  its Stage, so editing a shot cannot change the set under the others.

**Outputs and sending**

- **JSON format (OUTPUT tab, Passes page).** **Classic** is exactly what
  earlier versions sent and stays the default. **H3 Shot Data** lays the three
  JSON outputs out for MiniMax H3 pipelines: the cast and their acts with
  times, the set, the camera's beats and transition windows, Camera Director
  blocks and story beats, and a per-frame record of where the camera is and
  where each person's joints land on screen. Times are in clip seconds and
  positions are fractions of the output frame. Video sends also write a
  `NNNNN_shot.json` beside each frame.
- **New pass: Pose / Color: beauty, actors in mark colours.** A beauty render
  with every actor painted in their Actor Mark color, so a downstream model
  can tell who is who.
- **Check last send (On-Set Studio node).** A button on the node that shows
  what it holds from the last send: still or clip, frames, fps, seconds, size,
  and what rides each output.

**The interface**

- **Find.** Type part of a control's name in the box at the top right (or
  press / anywhere outside a text field). Pick a result to open its tab and
  page, scroll to it and flash it. Esc leaves.
- **A status strip across the top.** On-Set Studio's name, then five switches
  you can flip right there: **Sun**, **Shot Mode**, **Boxes** and **Grid** turn
  on and off; **House lights** shows Parked, Off, Auto Fill or Manual and
  opens the LIGHTING tab, where they are set. On the right: **FPS**,
  **Frames**, **Size** and **Find**. Click **FPS** or **Frames**, type a
  number and press Enter (Esc leaves it as it was); **FPS** is the same
  setting as the timeline's FPS field. Click **Size** to open the OUTPUT tab
  on its Frame page. The strip and the tabs always agree.
- **Scene list (SCENE tab, Everything page).** Every character, Actor Mark,
  object, light, camera and splat on the stage. Click a row to select it, as
  clicking it in the viewport would.

### Changed

- **A new look, and one column of tabs.** The tabs are one column at the top
  left, numbered in the order a shot is built: SCENE 01, ENVIRONMENT 02,
  CHARACTER 03, LIGHTING 04, GRIP 05, FOOTAGE 06, OUTPUT 07. Only the open tab
  is filled with its color; a closed tab carries a small square of it. The
  CHARACTER and GRIP tabs still glow while SHOW BOXES or SHOT MODE is on.
  - On a short window the tabs tighten (the numbers go, then the lettering
    closes up), and only then scroll, with an arrow at the cut end.
  - Every panel opens at the top of the window beside the tabs, with its name
    across the top, a close button, and a body that scrolls.
  - New typefaces, bundled with the build so they work offline: Barlow
    Condensed for names and headings, Barlow for text, IBM Plex Mono for
    numbers. Square corners, neutral grays, warm off-white text. Number and
    text fields, dropdowns and side panels match.
  - **View Finder:** a strip under the picture shows what Output 1 to 4 are
    set to, Frame or Video; clicking it opens the OUTPUT tab. The red capture
    button moved into that strip and does the same as before.
- **Panels moved to tabs of their own.**
  - **OUTPUT tab (was Settings):** a **Frame** page (Image Size, Model Target,
    Aspect Ratio, Scale, Framing) and a **Passes** page (ComfyUI Outputs, the
    JSON format, and the depth settings). Performance and the credits stay at
    the bottom.
  - **LIGHTING tab:** every light that does not ride the GRIP rail. A **Stage
    & Sun** page (Stage Lighting, moved from Settings, and Sun & Sky) and a
    **Lights** page (Static Lights and the portrait presets, moved from GRIP).
    Rig lights stay in GRIP. Stage Lighting says its values are parked while
    the Sun is on.
  - **FOOTAGE tab:** working from a real shot. A **Camera** page (Camera
    Solve) and an **Actor** page (the Actor card, the stand-in body and
    People). The ENVIRONMENT tab now holds only what you build or load into
    the set.
  - **CHARACTER tab, Cast page:** the Mixamo **On** / **Off** button,
    **Model**, **Pose** and **Characters** moved here from the SCENE tab. The
    tab opens on Cast, so it works with nobody loaded; the boxes are on the
    **Boxes** page, unchanged.
  - **SCENE tab:** Ground Plan (now Stages and Scenes), Background, Grid and
    Missing Files on one page, and the Scene list on the other.
- **One send.** **SEND TO COMFYUI** at the top of the window is the one send;
  the OUTPUT tab's Frame and Video choices decide still or clip. The Scene
  tab's Generate button and the timeline's Export Seq button are gone (the
  View Finder's red button still saves the chosen outputs). Export Seq skipped
  the check below.
- **SEND TO COMFYUI stops on a pass that would be blank**, and says why and
  where to fix it: a Body pass with no stand-in body picked, the body Off or
  not loaded, or the Actor card off; the sun passes with the sun off and no
  usable Key light, and Sun on actor with the Actor card off; Depth:
  character only and Normal: body mass with Mixamo Off; Character mattes and
  Silhouette with Mixamo Off or no figure; Pose: OpenPose skeleton with no
  figure; Splat coverage mask with no splat loaded. Before, it sent nothing
  for those outputs, and when every output was one of them the node could
  only say the sequence had no frames on disk.
- **The output lists say what each pass is for.** OUTPUT tab, Passes page,
  ComfyUI Outputs:
  - Each Output's list is grouped by job: Shape guides (for ControlNets), The
    picture, Masks and plates, Sun and shadow, Stand-in body (filmed actor).
    None stays at the bottom.
  - Under each Output, one line says what the chosen pass is and what it is
    for.
  - A pass that would come out blank right now is grayed in the list, with
    the reason after its name (for example "the sun is off"). If one is
    chosen, the full reason and where to fix it show under it in amber. It is
    the same check **SEND TO COMFYUI** stops on, so the two always agree.
    Grayed passes can still be picked, so outputs can be set up before the
    shot is ready.
  - Pass names and saved settings are unchanged.
- **The Actor card stands under the stand-in body's hips** on every frame the
  body is tracked (Feet: measured), dropped to the ground, instead of at the
  feet found in the matte, so the card no longer steps back from the body
  while he walks. Frames without a body work as before.
- **Sun shadow and Actor shadow use the key light only.** Scene lights set to
  cast shadows used to add their shadows to these masks too.
- **Perform and ARDY clip blocks remember the acts they were made from**, so
  an action stays on its beat after the block is moved, trimmed or retimed.
  Blocks made before this release have none; press Perform again if you need
  them.
- **docs/ONSET-LLM-GUIDE.md is rewritten for 1.1.0**: the new tabs, the
  status strip and Find, the FOOTAGE and LIGHTING tabs, the Camera Director,
  all ten nodes, and recipes for the sun, the Camera Director and putting a
  filmed actor into a set. Paste it into your AI assistant as before.
- **The timeline starts at 24 fps** (was 12), and changing the fps keeps the
  In/Out range on the same seconds. At 12, a sequence send against 24 fps
  footage skipped every other footage frame.

### Fixed

- **Most of the SCENE tab was grayed out until a character was loaded and
  switched on** (1.0.0 known issue). The figure switch is now on the
  CHARACTER tab's Cast page, and everything left in the SCENE tab, the
  background and the grid included, works with no figure. On the Cast page,
  Pose and Characters gray out when there is no figure, each with a line
  saying why.
- **The right-hand inspectors did not scroll or fit to the window** (1.0.0
  known issue). They now stay below the status strip, and a panel taller than
  the window scrolls.
- **Swapping the Actor card kept the old card's people.** A saved scene with a
  split card brought back the old card's people and stand-in bodies after a
  new card was picked, so the old cut-out (crew and all) stayed in the shot,
  and the stand-in body list stayed grayed out. A body track now belongs to
  the card it was made for: when a card is set, each person or stand-in body
  made for another card is swapped for the same person's track of the new
  card, or dropped if the new card has none. The stand-in body list only
  offers the chosen card's tracks.
- An Actor card whose feet went out of frame took its distance from the
  skeleton, which could be well off (1.9 m against the body's 3.0 m on the
  test shot), so the card jumped. With a stand-in body tracked on that frame,
  the card now stands on the body's feet. A split card's people also never
  take the camera solve's single actor marker as their feet.
- A camera solve's **Footage** showed in the main 3D view too: a huge copy of
  the picture standing far off, sunk into the floor, easily taken for a
  second, unplaced Actor card. It now shows only in the View Finder.
- `environment_json` was always empty (`[]`) on a video send. It now lists
  the set objects, as a still send always did.
- Body tracking returned a default standing pose for every frame when ComfyUI
  runs with `--use-ck-attention`. That attention is INT8 for anything not
  float32, and SAM 3D Body runs in bf16. Body Track now uses plain attention
  for its own run only.

### Known issues

Everything still listed under 1.0.0 applies. New in this release:

- **The footage work has been tested on one shot** (one kneeling actor).
  Standing, walking and several actors are not yet proven on real footage.
- **The footage nodes need outside tools**, each its own install: CorridorKey
  2.0 (an NVIDIA RTX 30-series card or newer), COLMAP through pycolmap 4.2.1,
  and ffmpeg. CorridorKey 2.0 has its own license; read it before using it for
  a company.
- **Body Track and Sapiens2 use ComfyUI internals** (SAM 3D Body in ComfyUI
  core, and its attention functions during their run), so a ComfyUI update
  can break them. Tested on ComfyUI 0.45.0.
- The Camera Director is new and has had little use on real scenes yet. If a
  block does something unexpected, **Bake** in its window makes every diamond
  yours, and **Remove block** leaves its diamonds as plain diamonds of yours,
  which behave exactly as hand-placed diamonds always have.
- **Insert move** offers only push, pull and arc. The other presets need a
  block window of their own.
- The stand-in body is a tracked body without clothes, so it is smaller than a
  person in gear. **Grow** and **Head grow** cover most of it; parts of a
  bulky outfit can still fall outside the body. The "on him" passes are only
  right inside the body.
- Body tracking can lose a leg that is hidden behind the other one for a few
  frames. A fix with hand pins is planned.
- Stepping onto something (a box, a step) is not handled yet: a foot can only
  be down on the floor.
- **Card extras** masks the card with the body's silhouette as seen from the
  camera, so it is an approximation: good enough for a rifle's shadow, not a
  true 3D shape.
- The FOOTAGE tab's stand-in body rows have grown long. A layout pass is
  planned.
- Split into people: a person's feet come from their SAM 3 matte, which is
  coarser than the card's own cut-out, so their card can sit a little off
  where the one card did. **Smooth**, **Lift**, **Grow** and **Head grow** are
  per person; the other stand-in settings are shared by everyone.
- The bodies' scale is only as good as the lens they were tracked with and the
  solve's floor. A scene saved with bodies loaded and no typed scale takes the
  bodies' scale when it is opened, which can move the camera against set
  pieces placed at the old scale: type the old number into **Typed scale** to
  keep it.

---

## 1.0.2

**Build: editor-v354 / app-v60**, unchanged since 1.0.0.

No change to the software. A listing fix, and the one 1.0.1 was supposed to be.

### Fixed

- The Registry icon. 1.0.1 pointed at a URL that did not resolve, so the
  oversized icon stayed. The limit is 400x400 and square; the listing now uses
  the 384x384 icon rather than the 512x512 one, which was the original fault.

### Changed

- The Registry listing description now names the output passes, so somebody
  skimming the ComfyUI-Manager node browser can tell what the tool does
  without already knowing. The longer description still lives in the README.
- Declared `requires-python = ">=3.9"`, verified by parsing `nodes.py` under
  3.9 rules rather than assumed.
- Declared the node as OS independent. No GPU accelerator is claimed, because
  the GPU requirement belongs to the browser running the editor, not to this
  package.

---

## 1.0.1

**Build: editor-v354 / app-v60**, unchanged from 1.0.0.

No change to the software. An attempt at the Registry icon that did not take:
the URL it pointed at did not resolve. Superseded by 1.0.2.

### Fixed

- The build string recorded for 1.0.0 in this file said `editor-v353`. The
  build that actually shipped was `editor-v354`. Corrected, because that
  string is how a bug report maps to a release.

---

## 1.0.0

**Build: editor-v354 / app-v60**

First public release.

### What it is

A virtual soundstage that runs as a ComfyUI custom node. You build the shot
the way you would build it on a set, then hand ComfyUI the ground truth of the
scene you actually built.

- **Staging.** Mixamo-rigged characters with full FK/IK, limb pinning, saved
  poses and hand posing. Multiple characters, each independently controlled.
- **Sets.** Import FBX, OBJ and GLB, or build primitives in the tool. Every
  object carries its own path system and BBOX data, and can be attached to a
  character's bones. Gaussian splat scenes and an LED volume / 360 backdrop
  system for environments.
- **Camera.** A track-based rig. Lay a track, drop trackpoints, and the camera
  travels between them with real lens, roll and spin control. Per-trackpoint
  aim, easing and lens ramps. Multiple cameras per shot, mountable on each
  other, with a View Finder that switches between them.
- **Lighting.** Rig-mounted modules, portrait presets, physical bounce
  reflectors with real incident-light behavior, and beam-shaping modifiers.
- **Animation.** A full timeline with pose keyframes, multi-clip sequencing
  with gap tweening, and path tracking along spline curves.
- **Motion generation.** Optional ARDY integration: describe a movement in
  text, get original animation retargeted onto your rig.
- **Plate matching.** Solve the camera to a photograph so a staged scene sits
  in a real location at a real depth.
- **Output.** Rendered scene, depth, normal and canny control maps with
  multiple depth-pass types, character ID mattes, OpenPose skeletons, splat
  occlusion masks, BBOX data and structured JSON. Every pass renders from the
  same camera and framing, so they align exactly.

### Known issues

Listed so they read as understood rather than undiscovered. None of them
blocks normal use.

**Scene scale**

- The far clip plane is fixed at 10,000 units. A set larger than that will
  have parts of it clipped from view. Raising the number alone is not the fix,
  because depth precision follows the near/far ratio; it needs a far plane
  derived from the scene's own size.

**Staging**

- Actor marks sit on the ground plane and cannot be given their own height, so
  a character cannot be directed from one raised surface to another.
- A character standing inside an object can make that object hard to click.
  The character's control handles are drawn in front of everything by design,
  and they win the click.

**Lighting**

- Shadows land on an invisible catcher plane at ground level, which is how
  characters cast onto a floor made of grid lines. With imported terrain that
  plane is at the wrong height. Turn **Ground Shadows** off in Settings when
  your set brings its own floor.

**Interface**

- The inspectors on the right-hand side can overlap the View Finder. (Not
  scrolling or fitting the window was fixed in 1.1.0.)
- **Undo does not cover every action.** It is still being filled in, and with
  the number of interacting systems there are gaps, so pressing undo can undo
  something other than the thing you just did. Camera moves are one known
  case. Save before anything you would not want to redo.

**Rigs**

- Only Mixamo-style bone naming is understood. Rigs using Biped, Unreal
  Mannequin or Rokoko naming need converting first.
- On a clean install with no character file present, the browser console logs
  a 404 for the model it looked for. That is expected: On-Set Studio does not
  redistribute Adobe's rigs, and the probe is how it finds out none is there.

**Rare and not reproduced**

- Saving a scene containing a very large environment file has run out of
  memory once. It has not recurred and no reproduction is known.
- A camera rail tethered to a subject has once failed to take after a long
  sequence of build steps. A clean run of the same steps works.
- On the first play of a path-driven ARDY clip, a single frame of the end
  pose can appear before playback starts. It is intermittent and does not
  appear in any output pass.

### Notes

- The source is not published at this stage. The build ships prebuilt, so
  there is nothing to compile and no Node.js required.
- Anything you make with On-Set Studio is yours. The license restricts the
  software, not its output.
- Bundled third-party components and their licenses are listed in
  [NOTICE.md](NOTICE.md).

---

## How to add to this file

Newest release at the top, under a `## x.y.z` heading with its build string.
Group changes under **Added**, **Changed**, **Fixed** and **Known issues**,
dropping any heading that would be empty.

Write entries for somebody using the tool, not somebody reading the code. What
changed for them, and what they can now do that they could not before. Include
the workaround where one exists.

When a known issue is fixed, move it out of Known Issues and into that
release's **Fixed** list, so the file shows both that it was understood and
that it was dealt with.

If a release changes something a user does rather than just what they see,
check whether ONSET-LLM-GUIDE.md needs the same change. Its derived sections
regenerate from source by version stamp, but its authored sections, the ones
describing how to do a thing and why, only change when somebody writes them.
