"""Builds assets/tileset.png, assets/sprites.png and assets/level.bin from the text files in art/.

Run: python tools/build_assets.py   (needs: pip install pillow)
"""
import struct
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "art"
OUT = ROOT / "assets"

DARK, DIM, GREEN, WHITE = (12, 13, 19), (39, 38, 30), (130, 138, 74), (232, 237, 229)
COLORS = {".": (0, 0, 0, 0), ",": DARK + (255,), "o": DIM + (255,), "g": GREEN + (255,), "#": WHITE + (255,)}
FRAMES = {"-": 1, "q": 4, "t": 12, "s": 2}
KIND_ID = {"-": 0, "q": 1, "t": 2, "s": 3}

T = 8
SHEET_COLS = 16
MAP_W, MAP_H = 128, 16
SKY_W = 32

EMPTY, SOLID, ONE_WAY, LADDER, LADDER_TOP, SHALLOW, SPIKES = range(7)
SOLID_CHARS = {".": EMPTY, "#": SOLID, "=": ONE_WAY, "H": LADDER, "T": LADDER_TOP, "w": SHALLOW, "^": SPIKES}
SKELETON, BAT, EYE, GEM, GATE, PLAYER = 1, 2, 3, 4, 5, 6


def read_blocks(path):
    name, args, rows = None, [], []
    for line in path.read_text().splitlines() + ["@"]:
        if line.startswith("@"):
            if name:
                yield name, args, rows
            head = line[1:].split()
            name, args, rows = (head[0], head[1:], []) if head else (None, [], [])
        elif line.strip() and not line.startswith("# "):
            rows.append(line.rstrip())


class Tiles:
    def __init__(self):
        self.first, self.kind, self.frames, self.frame_kind = {}, {}, [], []
        self.add("empty", "-", [["." * T] * T])
        for file in ("tiles.txt", "new_tiles.txt"):
            for name, args, rows in read_blocks(ART / file):
                columns = [row.split() for row in rows]
                self.add(name, args[0], [[row[f] for row in columns] for f in range(FRAMES[args[0]])])
        self.add_gate()

    def add(self, name, kind, frames):
        assert name not in self.first, name
        assert len(frames) == FRAMES[kind] and all(len(f) == T and all(len(r) == T for r in f) for f in frames), name
        self.first[name], self.kind[name] = len(self.frames), kind
        self.frames += frames
        self.frame_kind += [KIND_ID[kind]] + [0] * (len(frames) - 1)

    def add_gate(self):
        shell = ["....oggggggo....", "..og########go..", ".og#gggooggg#go.", ".g#go******og#g.", "og#o********o#go"] + ["og#**********#go"] * 16 + ["oggggggggggggggo", "g##############g", "gggggggggggggggg"]
        steps = []
        for step in range(4):
            image = []
            for y, row in enumerate(shell):
                cells = ""
                for x, ch in enumerate(row):
                    if ch == "*":
                        band = (abs(2 * x - 15) // 2 + y + step * 2) % 8
                        ch = "#" if band == 0 else "g" if band in (1, 7) else "o" if band in (2, 6) else ","
                    cells += ch
                image.append(cells)
            steps.append(image)
        for ty in range(3):
            for tx in range(2):
                self.add(f"gate_{tx}{ty}", "q", [[row[tx * T:tx * T + T] for row in image[ty * T:ty * T + T]] for image in steps])

    def save(self, path):
        sheet_rows = (len(self.frames) + SHEET_COLS - 1) // SHEET_COLS
        image = Image.new("RGBA", (SHEET_COLS * T, sheet_rows * T))
        for i, frame in enumerate(self.frames):
            for y, row in enumerate(frame):
                for x, ch in enumerate(row):
                    image.putpixel((i % SHEET_COLS * T + x, i // SHEET_COLS * T + y), COLORS[ch])
        image.save(path)


def save_sprites(path):
    blocks = list(read_blocks(ART / "sprites.txt"))
    image = Image.new("RGBA", (16 * 8, 16 * ((len(blocks) + 7) // 8)))
    for i, (name, args, rows) in enumerate(blocks):
        left = int(args[0])
        for y, row in enumerate(rows):
            for x, ch in enumerate(row):
                image.putpixel((i % 8 * 16 + left + x, i // 8 * 16 + 16 - len(rows) + y), COLORS[ch])
    image.save(path)
    return [b[0] for b in blocks]


class Level:
    LAYERS = ("sky", "back", "main", "front")

    def __init__(self, tiles):
        self.tiles = tiles
        self.maps = {name: [["empty"] * (SKY_W if name == "sky" else MAP_W) for _ in range(MAP_H)] for name in self.LAYERS}
        self.solid = [[EMPTY] * MAP_W for _ in range(MAP_H)]
        self.entities = []
        self.reference = self.read_reference()

    def read_reference(self):
        maps, layer = {}, None
        for line in (ART / "reference_map.txt").read_text().splitlines():
            if line.startswith("["):
                layer = maps.setdefault(line.strip("[]"), [])
            elif layer is not None and line.strip():
                layer.append(["empty" if name == "." else name for name in line.split()])
        return maps

    def put(self, layer, x, y, name, solid=None):
        assert name in self.tiles.first, name
        self.maps[layer][y][x] = name
        if solid is not None:
            self.solid[y][x] = SOLID_CHARS[solid]

    def main(self, x, y, name, solid="#"):
        self.put("main", x, y, name, solid)

    def copy_reference(self, layer, x, y, col, row, w, h):
        for j in range(h):
            for i in range(w):
                name = self.reference[layer][row + j][col + i]
                if name != "empty":
                    self.put(layer, x + i, y + j, name)

    def add(self, kind, x, y):
        self.entities.append((kind, x, y))

    def ground(self, x0, x1, y=12):
        tops = ["ledge_r", "rock_a", "ledge_r", "rock_b", "ledge_l", "ledge_r"]
        for x in range(x0, x1 + 1):
            self.main(x, y, tops[(x * 7 + y) % len(tops)])
            if (x * 5) % 7 < 3 and y + 1 < MAP_H:
                self.main(x, y + 1, "rock_dim")
            elif (x * 3) % 5 == 0 and y + 2 < MAP_H:
                self.put("back", x, y + 2, "rock_dark")

    def surface(self, x0, x1, y):
        for x in range(x0, x1 + 1):
            self.put("front", x, y, "surf_b" if x % 3 == 0 else "surf_a")

    def pool(self, x0, x1, y=12):
        self.surface(x0, x1, y - 1)
        for x in range(x0, x1 + 1):
            side = "l" if x == x0 else "r" if x == x1 else "m"
            self.put("front", x, y, "water_" + side, "w")
            self.put("front", x, y + 1, "deep_" + side)

    def fall(self, x, top, bottom):
        self.main(x, top, "fall_top", "=")
        for y in range(top + 1, bottom + 1):
            self.main(x, y, "fall", ".")

    def tentacle(self, x, y, root):
        self.copy_reference("back", x, y, 12, 2, 3, 4)
        for stem in range(y + 4, root):
            self.put("back", x + 1, stem, "bg_04_14")
        self.put("back", x + 1, root, "bg_11_14")

    def column(self, x, top, bottom, cap_solid="="):
        self.main(x, top, "col_cap", cap_solid)
        for y in range(top + 1, bottom):
            self.main(x, y, "col_mid", ".")
        self.main(x, bottom, "col_base", ".")

    def save(self, path):
        first, data = self.tiles.first, bytearray()
        data += b"XK01" + struct.pack("<HBBBBH", len(self.tiles.frames), SKY_W, MAP_W, MAP_H, 0, len(self.entities))
        data += bytes(self.tiles.frame_kind)
        for layer in self.LAYERS:
            for row in self.maps[layer]:
                data += struct.pack(f"<{len(row)}H", *(first[name] for name in row))
        for row in self.solid:
            data += bytes(row)
        for kind, x, y in self.entities:
            data += struct.pack("<HHH", kind, x, y)
        path.write_bytes(data)


def build_reference_screen(level):
    for layer in Level.LAYERS:
        level.copy_reference(layer, 0, 0, 0, 0, 16, 16)
    walls = """
................
................
................
................
................
................
.........#=#....
........#..===..
#T#.............
#H#.............
#H##........#...
#H###..#........
#H####=##wwwww##
#H#.##..........
.H..............
................
"""
    for y, row in enumerate(walls.strip().splitlines()):
        for x, ch in enumerate(row):
            level.solid[y][x] = SOLID_CHARS[ch]
    level.add(PLAYER, 40, 88)
    level.add(SKELETON, 16, 56)
    level.add(BAT, 32, 8)
    level.add(BAT, 112, 16)
    level.add(EYE, 88, 40)
    level.add(GEM, 56, 80)


def build_sky(level):
    level.copy_reference("sky", 17, 3, 2, 3, 2, 1)
    level.copy_reference("sky", 24, 2, 3, 5, 2, 1)
    level.copy_reference("sky", 28, 4, 9, 3, 2, 1)
    level.copy_reference("sky", 27, 5, 9, 4, 1, 1)
    level.copy_reference("sky", 20, 4, 9, 4, 1, 1)
    level.copy_reference("sky", 16, 2, 1, 2, 1, 1)
    for x, y, name in ((18, 1, "star_b"), (21, 7, "star_big"), (23, 4, "star_a"), (26, 6, "star_b"), (29, 1, "star_c"), (30, 7, "star_a"), (16, 6, "star_a")):
        level.put("sky", x, y, name)


def build_tower(level):
    level.main(16, 11, "rock_a")
    level.main(16, 12, "rock_dim")
    level.main(17, 10, "rock_b")
    level.main(17, 11, "rock_dim")
    level.main(18, 10, "ledge_l")
    level.main(19, 10, "ledge_r")
    level.main(18, 11, "rock_dim")
    level.main(19, 11, "rock_a")
    level.fall(20, 10, 14)
    level.main(20, 15, "fall_end", ".")
    for x, y in ((17, 13), (19, 13), (22, 14)):
        level.put("back", x, y, "rock_dark")

    for x in (23, 25):
        level.main(x, 9, "lantern")
        level.main(x, 10, "brick_l")
        level.main(x, 11, "brick_l")
        level.put("back", x, 12, "dim_brick_a", "#")
        level.put("back", x, 13, "dim_brick_f", "#")
    level.put("back", 24, 8, "ladder_top")
    level.main(24, 9, "ladder", "T")
    for y in range(10, 14):
        level.main(24, y, "ladder", "H")
    level.main(24, 14, "ladder_end", "H")
    level.main(26, 11, "brick_slope")
    level.main(26, 12, "rock_dim")
    level.ground(27, 32)
    level.tentacle(28, 5, 11)
    level.main(31, 11, "grave", ".")
    level.add(GEM, 172, 56)
    level.add(BAT, 164, 28)
    level.add(SKELETON, 28 * T, 88)


def build_lake(level):
    level.pool(33, 44)
    level.main(35, 4, "rock_b")
    level.main(37, 4, "rock_a")
    level.fall(36, 4, 10)
    level.main(36, 11, "fall_base", ".")
    level.surface(35, 37, 3)
    for x in (37, 38):
        level.main(x, 5, "back_top", "=")
        for y in range(6, 11):
            level.main(x, y, "back_fall", ".")
        level.main(x, 11, "splash_big", ".")
    level.main(39, 5, "rock_b")
    level.put("back", 38, 4, "curl")
    level.put("back", 34, 5, "dim_block")
    level.put("back", 34, 6, "dim_wall")
    level.main(34, 9, "rock_b")
    level.main(40, 9, "rock_a")
    level.main(42, 7, "rock_b")
    level.put("back", 41, 9, "dim_block")
    level.put("back", 41, 10, "dim_wall")
    level.put("back", 43, 7, "curl")
    level.tentacle(44, 6, 11)
    level.ground(45, 47)
    level.add(EYE, 39 * T, 4 * T)
    level.add(GEM, 42 * T, 6 * T)
    level.add(BAT, 34 * T, 20)
    level.add(BAT, 44 * T, 30)


def build_ruins(level):
    level.ground(48, 64)
    level.main(49, 11, "bones", ".")
    level.column(50, 8, 11)
    level.main(53, 11, "spikes", "^")
    level.main(54, 11, "spikes", "^")
    level.main(53, 8, "rock_a")
    level.put("back", 54, 8, "dim_block")
    level.column(56, 6, 11)
    for x in range(57, 61):
        level.main(x, 6, "brick_top" if x % 2 else "brick_r")
    level.put("back", 58, 7, "dim_brick_b")
    level.put("back", 59, 7, "dim_brick_d")
    level.put("back", 58, 8, "dim_wall")
    level.put("back", 61, 5, "ladder_top")
    level.main(61, 6, "ladder", "T")
    for y in range(7, 12):
        level.main(61, y, "ladder", "H")
    level.main(62, 11, "grave", ".")
    level.main(58, 11, "grave", ".")
    level.add(GEM, 58 * T, 5 * T)
    level.add(GEM, 53 * T, 7 * T)
    level.add(SKELETON, 59 * T, 5 * T)
    level.add(SKELETON, 57 * T, 88)


def build_gap(level):
    for x, y, name in ((66, 11, "rock_b"), (69, 10, "rock_a"), (71, 8, "rock_b"), (72, 10, "rock_b"), (75, 10, "rock_a"), (77, 11, "rock_b")):
        level.main(x, y, name)
        level.put("back", x, y + 2, "rock_dark")
    level.tentacle(65, 2, 15)
    level.tentacle(76, 3, 15)
    level.put("back", 68, 13, "pebble_a")
    level.put("back", 74, 13, "pebble_b")
    level.ground(79, 80)
    level.add(GEM, 71 * T, 7 * T)
    level.add(BAT, 68 * T, 5 * T)
    level.add(BAT, 74 * T, 6 * T)


def build_castle(level):
    walls = ["dim_brick_b", "dim_brick_d", "dim_brick_b", "dim_wall"]
    for y in range(5, 12):
        for x in range(82, 94):
            if (x * 3 + y * 5) % 11 not in (0, 4):
                level.put("back", x, y, walls[(x + y * 3) % 4])
    for x in range(81, 95):
        level.main(x, 12, "brick_top")
        level.put("back", x, 13, "dim_brick_b" if x % 2 else "dim_brick_d", "#")
        level.main(x, 4, "brick_top" if x % 3 else "brick_r")
    level.main(95, 12, "brick_slope")
    level.main(95, 13, "rock_dim")
    level.column(81, 5, 11, ".")
    level.column(94, 5, 11, ".")
    for x in (84, 89, 92):
        level.main(x, 8, "torch", ".")
    for x in (86, 87):
        level.main(x, 9, "lantern")
        level.main(x, 11, "spikes", "^")
    level.add(GEM, 87 * T - 4, 8 * T)
    level.add(SKELETON, 84 * T, 88)
    level.add(SKELETON, 91 * T, 88)


def build_stairs(level):
    level.ground(96, 97)
    level.pool(98, 102)
    level.tentacle(98, 5, 11)
    for x, name in ((103, "ledge_l"), (104, "ledge_r"), (105, "ledge_r")):
        level.main(x, 10, name)
        level.main(x, 11, "rock_dim")
        level.main(x, 12, "rock_a")
    level.fall(106, 8, 14)
    level.main(106, 15, "fall_end", ".")
    level.surface(105, 107, 7)
    for x, name in ((107, "ledge_l"), (108, "ledge_r"), (109, "rock_a")):
        level.main(x, 8, name)
        level.main(x, 9, "brick_l" if x % 2 else "brick_r")
        level.main(x, 10, "brick_r")
        level.put("back", x, 11, "dim_brick_b", "#")
        level.put("back", x, 12, "dim_brick_d", "#")
    level.main(110, 10, "rock_b")
    level.main(111, 11, "rock_a")
    level.main(110, 11, "rock_dim")
    level.add(EYE, 108 * T, 7 * T)
    level.add(BAT, 100 * T, 5 * T)
    level.add(GEM, 104 * T, 9 * T)


def build_gate(level):
    level.ground(111, 127)
    level.main(111, 11, "rock_a")
    level.column(114, 8, 11)
    level.main(118, 11, "pedestal")
    level.main(120, 11, "torch", ".")
    level.main(124, 11, "torch", ".")
    for ty in range(3):
        for tx in range(2):
            level.main(121 + tx, 9 + ty, f"gate_{tx}{ty}", ".")
    for y in range(0, 12):
        level.main(126, y, "brick_l")
        level.main(127, y, "brick_top")
    level.main(126, 3, "lantern")
    level.tentacle(115, 4, 11)
    level.add(GEM, 118 * T, 10 * T)
    level.add(GEM, 114 * T, 7 * T)
    level.add(SKELETON, 115 * T, 88)
    level.add(BAT, 119 * T, 5 * T)
    level.add(GATE, 121 * T, 9 * T)


def main():
    OUT.mkdir(exist_ok=True)
    tiles = Tiles()
    tiles.save(OUT / "tileset.png")
    names = save_sprites(OUT / "sprites.png")
    level = Level(tiles)
    build_reference_screen(level)
    for build in (build_sky, build_tower, build_lake, build_ruins, build_gap, build_castle, build_stairs, build_gate):
        build(level)
    level.save(OUT / "level.bin")
    print(f"{len(tiles.first)} tiles, {len(tiles.frames)} tile frames, {len(names)} sprite frames, {len(level.entities)} entities")
    print("sprite order:", " ".join(f"{i}:{n}" for i, n in enumerate(names)))
    return tiles, level


if __name__ == "__main__":
    main()
