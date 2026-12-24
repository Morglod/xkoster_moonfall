This is xkoster challenge to copy a game in a single prompt, written in [mox](https://mox-lang.dev/) using [raylib](https://www.raylib.com/).

Second prompt was to clear readme and bundle assets inside exe itself, no game changes

Prompt is in [./prompt.txt](./prompt.txt)

[Download link](https://github.com/Morglod/xkoster_moonfall/releases/download/first_commit/xkoster_moonfall.zip)

```
I'm highly against copying games using AI, please make you own games and dont steal other's people work!
Stealing others people work, leads to less great games created and overall down of real entertainment!
Never ever do it
```

---

![](./screenshot.png)

# Moonfall

A small platformer in Mox and raylib. The first screen is the reference picture rebuilt 1 to 1. The level goes 8 screens to the right and ends at a gate.

## Keys

| Key | Action |
| --- | --- |
| Left, Right or A, D | walk |
| Up, Down or W, S | ladder |
| Z or Space | jump (with Down: drop through a platform) |
| X or J | sword |
| R | restart |
| F11 | full screen |
| 1 | lens (curved tube) |
| 2 | beam (blur, color shift, glow) |
| 3 | grain |
| 4 | glass (window reflection, dust) |
| 5 | bezel |

A gamepad works too.

## Layers

The reference is split into layers, and each layer has its own effect.

| Layer | Where | Effect |
| --- | --- | --- |
| sky: moon, clouds, stars | tileset, map `sky` | slow parallax, stars blink |
| back: plants, dark rocks and bricks | tileset, map `back` | scrolls with the level, never solid |
| main: walls, ladder, waterfalls | tileset, map `main` | collisions, 4 step water animation |
| sprites: knight, enemies, gems, dots | sprites | game objects |
| front: water and its surface | tileset, map `front` | drawn over the sprites |
| tube | `crt.fs`, `glow.fs` | lens, beam blur, color shift, wide white glow, power on, glitch on hit |
| grain | `crt.fs` | new noise 15 times per second, one grain is one reference pixel |
| glass | `tv_glass.png` | does not move, added like light on top of the tube |
| bezel | `tv_bezel.png` | does not move |

## Files

- `reference/reference.gif` is the original, `reference/frame.png` is the picked frame (the first one).
- `art/tiles.txt` is the 8x8 tileset read back from the reference, as text. `art/new_tiles.txt` has the tiles drawn for the rest of the level.
- `art/reference_map.txt` is the first screen as tiles. The other screens are built in `tools/build_assets.py`.
- `art/sprites.txt` has all sprite frames.
- `src/main.mox` window, input, screenshots. `src/assets.mox` files from `assets/` that go into the exe. `src/world.mox` game rules. `src/level.mox` map. `src/tv.mox` TV passes. `src/sound.mox` sounds made in code. `src/script.mox` input scripts for tests.

The numbers in `crt.fs` and the two TV pictures were fitted against the GIF, so change them with care.

## Build

### What you need

- Windows 10 or 11, 64 bit, and a graphics card with OpenGL 3.3.
- **Mox**, with its folder in your `PATH`, so that `mox.exe` works from any place. Keep `mox.exe` next to its `modules` folder. raylib is already inside it.
- **clang** in your `PATH`, because Mox uses it as the linker. The [Mox setup page](https://mox-lang.dev/tutorials/getting-started/setup/) shows how to install it (use option 1, MSYS2). This game was built with clang 19.1.3 (MinGW).
- A bash terminal, for example Git Bash.

Check both:

```bash
mox.exe help
clang --version
```

### Build and run

Run all commands from the project folder.

```bash
mox.exe ./src/main.mox -o=./build/moonfall.exe
./build/moonfall.exe
```

The build takes less than a second. Mox makes the `build` folder and copies `raylib.dll` into it.

### Give it to other people

Make a smaller, optimized exe:

```bash
mox.exe ./src/main.mox -O3 -o=./build/moonfall.exe
```

Then send only these two files, in one folder:

- `build/moonfall.exe`
- `build/raylib.dll`

The `assets/` folder is not needed. The compiler reads it during the build and puts all pictures, shaders and the level into the exe (see `src/assets.mox`).

### Rebuild the art and the level

You only need this after a change in `art/` or `tools/build_assets.py`. The ready files are already in `assets/`. It needs Python 3 with Pillow.

```bash
# only once
py -3 -m venv .venv
./.venv/Scripts/python.exe -m pip install pillow

# after every change
./.venv/Scripts/python.exe tools/build_assets.py
```

Then build the exe again, because the files from `assets/` are inside it. Do the same after a change in `assets/shaders/`.

### Test

```bash
# plays the level with the real game code (without enemies) and says if it can be finished
mox.exe ./tools/check_level.mox -o=./build/check_level.exe && ./build/check_level.exe

# saves the start screen, same size as reference/frame.png
XK_SHOT=build/shot.png ./build/moonfall.exe
```

### If something fails

| Message | What to do |
| --- | --- |
| `mox.exe: command not found` | the Mox folder is not in `PATH` |
| `'clang' is not recognized`, `run_linker failed` | clang is not installed or not in `PATH` |
| `fs_read_file_full failed to read` during the build | a file is missing in `assets/`. Rebuild the art and the level (see above) or restore the file |
| `No module named 'PIL'` or `No module named pip` | you used another Python. Use the `.venv` commands above |

Mox leaves `.mox.obj` files next to the sources. You can delete them.
