# World 1-1 RAM labels

This adapter supports the original vanilla World 1-1 in `gym-super-mario-bros==7.4.0`.
It reads the installed package's emulator memory. It does not distribute ROM bytes,
game graphics, or disassembly. RAM labels describe the exact crop, not whether the
fixed controller can safely finish a jump.

## Sources read

- [FluidUse Mario source](https://github.com/FluidInference/FluidUse/tree/cfba4d3fa4b996d0b680549416caf7aba6be770c/Sources/JevMarioDemo).
  `nes_bridge.py` provides the emulator metadata. `MarioPlayer.swift` provides
  `views`, `questions`, `moves`, `perform`, and `view`. The Python translation
  keeps those crop coordinates and button sequences. See `NOTICE`.
- [ROM Detectives SMB RAM map](https://www.romdetectives.com/Wiki/index.php?title=Super_Mario_Bros._(NES)_-_RAM).
  This identifies the screen layout buffers, player position, time digits, and
  sprite memory. It does not describe enough of the tile semantics by itself.
- [SMB disassembly](https://gist.github.com/1wErt3r/4048722), read through its
  [raw source](https://gist.githubusercontent.com/1wErt3r/4048722/raw).
  Relevant named sections are `BlockBufferCollision`, `GetBlockBufferAddr`,
  `RendBBuf`, `BlockBuffLowBounds`, `Palette0_MTiles`, `Palette1_MTiles`,
  `Palette3_MTiles`, `EnemyGfxHandler`, `EnemyGraphicsTable`,
  `DrawEnemyObject`, `InjurePlayer`, and `KillPlayer`. Only address and format
  facts are used. Disassembly is not included in this example.
- [gym-super-mario-bros source](https://github.com/Kautenja/gym-super-mario-bros/blob/master/gym_super_mario_bros/smb_env.py).
  `_get_done`, `_flag_get`, `_get_info`, and `_is_dying` define termination.
  In a single-stage environment one death ends the episode.

## Address interpretation

| Address | Interpretation used |
|---|---|
| `$001d` | Player movement state. Zero means on the ground. |
| `$000e` | Game engine subroutine. `$0b` is dying and `$06` is dead. |
| `$006d`, `$0086` | Player world X page and low byte. |
| `$071a`, `$071c` | Left screen world X page and low byte. |
| `$03b8` | Player relative Y used by the original bridge. Crop feet are this value plus 32. |
| `$00b5` | Player Y page. Above one is below the viewport. |
| `$000f + slot` | Enemy allocation flag. A nonzero value below `$80` is an active root object. |
| `$0016 + slot`, `$001e + slot` | Enemy type and state. |
| `$006e + slot`, `$0087 + slot`, `$00cf + slot` | Enemy world X page, X byte, and Y. |
| `$06e5 + slot` | Enemy OAM offset. The drawing routine uses six 8 by 8 sprites. |
| `$0200..$02ff` | OAM shadow, four bytes per sprite, Y, tile, attributes, X. Visible Y is OAM Y plus one. |
| `$0500..$05cf`, `$05d0..$069f` | Alternating even/odd world-page collision buffers. Each has 16 columns and 13 rows. Row zero starts at screen Y 32. |
| `$07f8..$07fa` | Remaining time digits. `env.info` exposes the decoded value. |

For a world X coordinate, select `$0500` for an even 256-pixel page, or `$05d0`
for an odd page. Add `16 * row + floor((world_x % 256) / 16)`. Subtract the
screen-left world X to obtain each tile's screen X. These buffers contain loaded
terrain around the camera, not an entire level map.

## Label definitions and limits

**Enemy.** Inspect five enemy slots for Goombas or ground Koopas. Intersect their
rendered OAM tiles with the enemy crop. Restrict OAM tiles to the species' graphic
IDs because defeated enemies can leave an OAM offset whose unused rows are
reused for other sprites. The set includes visible flattened Goombas and Koopa
shells. A visible defeated enemy is still an affirmative answer to the visual
question, even when it no longer hurts Mario. The map is not a danger oracle.

**Obstacle.** Intersect the crop with visible solid metatiles. The World 1-1 set
contains pipe pieces `$10..$15`, bricks and ground `$51..$5e`, stair block `$61`,
question blocks `$c0/$c1`, and used block `$c4`. It excludes hidden blocks
`$5f/$60`, coins `$c2/$c3`, and decorative scenery. The collision-buffer writer
already removes most scenery. A nonzero collision value alone is not sufficient
because hidden blocks and coins remain in that buffer.

**Gap.** Check only columns whose ground row at Y 208 intersects the actual crop.
A gap column has empty values in both floor rows, 11 and 12. Empty sky elsewhere
is not a gap. If the crop is above the floor, the image does not show an opening
in that floor, and the label is false. This definition is specific to World 1-1's
fixed floor elevation. It is not suitable for another level without validation.

A label uses rectangle overlap of the sprite or metatile geometry. It does not
claim pixel segmentation of each colored NES pixel. This can include a one-pixel
crop-edge sliver that is difficult for a vision model to judge. The saved cell
and sprite evidence allows these boundary cases to be audited.

**Termination and cause.** Flag success comes from `info['flag_get']`, never an X
threshold. A terminal frame with zero remaining time is labeled `timeout`.
A terminal frame with player Y page above one is labeled `pit`. Other deaths
remain `unknown`; an apparent nearby enemy is not by itself proof of the exact
collision path. The frame evidence can support a separate human observation.

## Fixed controller

At each decision, pause emulator advancement. `run` holds right+B, `$82`, for six
frames. `jump` uses one frame of `$82`, 22 frames of right+A+B, `$83`, and four
frames of `$82`. After either macro, hold `$82` until grounded, terminal, or 90
additional frames. This is the original bounded landing loop. It may return
while airborne if that limit is reached. The bridge reports `on_ground` so the
caller can record this state. Any true answer, or probability strictly greater
than 0.5, selects jump. Do not tune the macros using evaluation outcomes.

Crops are nearest-neighbor enlarged by the smallest integer factor that makes
both sides at least 280 pixels. Enemy is 320 by 400, obstacle is 384 by 288, and
gap is 480 by 320. The source's fixed fourfold scaling would leave some sides
below the hosted API's minimum.

## Reproduce frame checks

Use the example environment and run from the repository root. Choose a fresh
ignored output directory on each run.

```sh
python -m unittest discover -s examples/mario_demo -p 'test_bridge.py'
python examples/mario_demo/verify_ram.py --output devlocal/mario-demo/ram-check
```

The script makes no API requests. It stores the first enemy, obstacle, and gap
examples, their enlarged crops, full frame overlays, address evidence, the full
decision trace, and the terminal frame. Do not commit these files.

On the M2 run on 2026-10-18, the first positive enemy was decision 15 at X 267,
the first obstacle was a pipe, and the first gap was decision 31 at X 1010.
The overlays were visually checked against the game frames. Five focused tests
passed, including repeatable reset and replay of the first 15 decisions.

The RAM-answer policy died after 45 decisions and 578 emulator frames at X 1544,
with 372 seconds left. It did not reach the flag. The preceding frame shows Mario
near two Goombas after a stomp; the conservative automatic death cause remains
unknown. This result is evidence that the fixed crop and jump workflow can fail
even when its three visual answers are supplied from RAM. It is not a model
accuracy failure, and this implementation does not change the recipe to hide it.
