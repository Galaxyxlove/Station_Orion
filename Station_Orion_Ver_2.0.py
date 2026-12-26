import copy
import math
import os
import random
import pygame

# =====================================================================
#  GAME DATA (unchanged from the original)
# =====================================================================
ROOMS = {
    "quarters": ("Your quarters. Red emergency lights flash. The corridor is east.", {"east": "corridor"}, ["keycard"]),
    "corridor": ("The main corridor. Control north, engine east, pod bay south, quarters west.", {"west": "quarters", "north": "control", "east": "engine", "south": "pod_bay"}, []),
    "engine": ("The engine room. A coolant pipe leaks beside the reactor.", {"west": "corridor"}, ["wrench", "battery"]),
    "control": ("The control room. A radio sits on the console. Lab is west. AIRLOCK is north.", {"south": "corridor", "west": "lab", "north": "airlock"}, []),
    "lab": ("The science lab. Dr. Rao lies injured on the floor. A jammed door leads south.", {"east": "control", "south": "storage"}, ["medkit"]),
    "storage": ("A small storage closet full of supplies. The lab is north.", {"north": "lab"}, ["oxygen_tank"]),
    "pod_bay": ("The pod bay. One escape pod is ready. Press [L] to launch.", {"north": "corridor"}, []),
    "airlock": ("The airlock. The outer door was already open...", {}, [])
}

# Grid coordinates (col, row) matching the north/south/east/west exits
ROOM_POS = {
    "airlock":  (3, 0),
    "lab":      (1, 1),
    "control":  (3, 1),
    "storage":  (1, 2),
    "quarters": (2, 2),
    "corridor": (3, 2),
    "engine":   (4, 2),
    "pod_bay":  (3, 3),
}

LOCKS = {
    "pod_bay": ("pod_open", "The pod bay door is locked. It needs a keycard."),
    "storage": ("storage_open", "The door is jammed. Maybe a tool could pry it open.")
}
PLACES = {
    "call": ("control", "There is no radio here."),
    "launch": ("pod_bay", "There is no escape pod here.")
}
USES = {
    ("keycard", "corridor"): ("pod_open", 10, "The keycard beeps. The pod bay door slides open.", 0, "The pod bay is already unlocked."),
    ("wrench", "engine"): ("reactor_fixed", 20, "You tighten the pipe. The reactor hum steadies.", 0, "The reactor is already fixed."),
    ("wrench", "lab"): ("storage_open", 10, "You pry the jammed door open with the wrench.", 0, "The storage door is already open."),
    ("battery", "control"): ("radio_fixed", 15, "You slot in the battery. The radio crackles to life.", 1, ""),
    ("medkit", "lab"): ("crew_saved", 25, "You treat Dr. Rao. She wakes up and thanks you.", 1, "")
}
HINTS = [
    ("reactor_fixed", "wrench", "The reactor is leaking. Check the engine room.", "Use the wrench in the engine room to fix the reactor."),
    ("crew_saved", "medkit", "Someone is hurt. Check the lab for medical supplies.", "Use the medkit in the lab to help Dr. Rao."),
    ("radio_fixed", "battery", "The radio needs power. Look in the engine room.", "Use the battery in the control room.")
]
ENDS = [
    ("ENDING 1 - HERO: Rescue arrives! The station is saved and Dr. Rao is alive.", 50),
    ("ENDING 2 - BITTERSWEET: The station is saved, but Dr. Rao did not make it.", 30),
    ("ENDING 3 - SURVIVOR: Rescue pulls you out as the reactor overloads.", 10),
    ("ENDING 4 - ESCAPE TOGETHER: You and Dr. Rao drift safely away as Orion burns.", 40),
    ("ENDING 5 - LONELY ESCAPE: You escape alone, wondering who you left behind.", 15),
    ("ENDING 6 - EXPLOSION: The reactor overloaded. Orion is gone in a flash.", 0),
    ("ENDING 7 - VENTED: You opened AIRLOCK - DO NOT OPEN. The stars take you.", 0)
]

# =====================================================================
#  PYGAME SETUP
# =====================================================================
WIDTH, HEIGHT = 1020, 620
BG = (14, 18, 28)
PANEL_BG = (22, 28, 42)
ROOM_FILL = (36, 46, 68)
ROOM_BORDER = (90, 120, 170)
PLAYER_COLOR = (72, 219, 251)
TEXT_COLOR = (230, 236, 245)
MUTED = (145, 160, 185)
DANGER = (235, 77, 75)
SUCCESS = (46, 204, 113)
WARN = (243, 156, 18)

ROOM_W, ROOM_H = 112, 86
ITEM_SIZE = 22
PLAYER_SIZE = (30, 40)
RAO_HURT_SIZE = (44, 22)
RAO_OK_SIZE = (28, 40)

# Put your own PNG files in an "assets" folder next to this script and they
# will be used instead of the built-in drawings. Expected file names:
#   player.png            (30x40 works well, any size is scaled)
#   dr_rao_hurt.png       (lying on the floor)
#   dr_rao_saved.png      (standing up)
#   room_<name>.png       e.g. room_engine.png, room_lab.png, room_pod_bay.png
#   item_<name>.png       e.g. item_wrench.png, item_oxygen_tank.png
ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


# =====================================================================
#  SPRITE LOADING / PROCEDURAL ART
# =====================================================================
def load_asset(name, size):
    """Load assets/<name>.png scaled to size, or return None if missing."""
    path = os.path.join(ASSET_DIR, name + ".png")
    if not os.path.isfile(path):
        return None
    try:
        img = pygame.image.load(path).convert_alpha()
        return pygame.transform.smoothscale(img, size)
    except pygame.error:
        return None


def round_mask(surf, radius=8):
    """Cut the corners of a surface so it matches the rounded room borders."""
    w, h = surf.get_size()
    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), (0, 0, w, h), border_radius=radius)
    surf.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return surf


def make_player():
    s = pygame.Surface(PLAYER_SIZE, pygame.SRCALPHA)
    pygame.draw.rect(s, (150, 155, 170), (8, 31, 6, 9), border_radius=2)    # legs
    pygame.draw.rect(s, (150, 155, 170), (16, 31, 6, 9), border_radius=2)
    pygame.draw.rect(s, (170, 175, 190), (3, 18, 5, 13), border_radius=3)   # arms
    pygame.draw.rect(s, (170, 175, 190), (22, 18, 5, 13), border_radius=3)
    pygame.draw.rect(s, (205, 210, 222), (6, 16, 18, 17), border_radius=5)  # body
    pygame.draw.rect(s, (230, 126, 34), (11, 21, 8, 6), border_radius=2)    # chest panel
    pygame.draw.circle(s, (228, 233, 243), (15, 10), 10)                    # helmet
    pygame.draw.ellipse(s, (28, 56, 90), (8, 5, 14, 10))                    # visor
    pygame.draw.ellipse(s, PLAYER_COLOR, (10, 6, 6, 4))                     # visor glint
    return s


def make_rao_hurt():
    s = pygame.Surface(RAO_HURT_SIZE, pygame.SRCALPHA)
    pygame.draw.rect(s, (26, 188, 156), (2, 7, 30, 13), border_radius=5)    # body (teal suit)
    pygame.draw.rect(s, (20, 140, 118), (0, 9, 8, 9), border_radius=3)      # boots
    pygame.draw.circle(s, (40, 30, 30), (37, 10), 8)                        # hair
    pygame.draw.circle(s, (224, 172, 130), (38, 12), 6)                     # face
    pygame.draw.rect(s, (255, 255, 255), (14, 10, 10, 3))                   # bandage
    pygame.draw.rect(s, DANGER, (18, 9, 2, 5))
    return s


def make_rao_saved():
    s = pygame.Surface(RAO_OK_SIZE, pygame.SRCALPHA)
    pygame.draw.rect(s, (20, 140, 118), (6, 30, 6, 10), border_radius=2)    # legs
    pygame.draw.rect(s, (20, 140, 118), (15, 30, 6, 10), border_radius=2)
    pygame.draw.rect(s, (26, 188, 156), (3, 17, 5, 12), border_radius=3)    # arms
    pygame.draw.rect(s, (26, 188, 156), (20, 17, 5, 12), border_radius=3)
    pygame.draw.rect(s, (26, 188, 156), (6, 15, 16, 17), border_radius=5)   # body
    pygame.draw.rect(s, (255, 255, 255), (12, 19, 4, 9))                    # white cross
    pygame.draw.rect(s, (255, 255, 255), (9, 22, 10, 4))
    pygame.draw.circle(s, (40, 30, 30), (14, 9), 9)                         # hair
    pygame.draw.circle(s, (224, 172, 130), (14, 11), 7)                     # face
    pygame.draw.circle(s, (40, 30, 30), (12, 11), 1)                        # eyes
    pygame.draw.circle(s, (40, 30, 30), (17, 11), 1)
    return s


def make_item_icon(name):
    s = pygame.Surface((ITEM_SIZE, ITEM_SIZE), pygame.SRCALPHA)
    metal = (190, 198, 210)
    if name == "keycard":
        pygame.draw.rect(s, (241, 196, 15), (1, 5, 20, 13), border_radius=3)
        pygame.draw.rect(s, (40, 40, 40), (1, 8, 20, 3))
        pygame.draw.rect(s, (255, 255, 255), (4, 13, 6, 3))
    elif name == "wrench":
        pygame.draw.line(s, metal, (5, 17), (15, 7), 4)
        pygame.draw.circle(s, metal, (16, 6), 5)
        pygame.draw.rect(s, (0, 0, 0, 0), (15, 1, 5, 5))       # jaw notch
        pygame.draw.circle(s, metal, (5, 17), 3)
    elif name == "battery":
        pygame.draw.rect(s, (46, 204, 113), (2, 5, 16, 13), border_radius=2)
        pygame.draw.rect(s, (220, 220, 220), (18, 9, 3, 5))
        pygame.draw.polygon(s, (255, 255, 255), [(10, 6), (6, 12), (10, 12), (8, 17), (14, 10), (10, 10)])
    elif name == "medkit":
        pygame.draw.rect(s, (245, 245, 245), (2, 4, 18, 15), border_radius=3)
        pygame.draw.rect(s, (160, 160, 160), (7, 2, 8, 3), border_radius=1)
        pygame.draw.rect(s, DANGER, (9, 6, 4, 11))
        pygame.draw.rect(s, DANGER, (5, 10, 12, 4))
    elif name == "oxygen_tank":
        pygame.draw.rect(s, (52, 152, 219), (6, 4, 10, 16), border_radius=5)
        pygame.draw.rect(s, (200, 200, 200), (9, 1, 4, 4))
        pygame.draw.rect(s, (255, 255, 255), (6, 10, 10, 3))
    else:
        pygame.draw.rect(s, MUTED, (3, 3, 16, 16), border_radius=3)
    return s


def make_scene(name):
    """A small illustrated backdrop for each room."""
    walls = {
        "quarters": (44, 52, 80), "corridor": (50, 58, 86), "engine": (62, 50, 52),
        "control": (36, 52, 70), "lab": (44, 70, 78), "storage": (58, 54, 46),
        "pod_bay": (40, 44, 66), "airlock": (62, 30, 36),
    }
    wall = walls[name]
    s = pygame.Surface((ROOM_W, ROOM_H), pygame.SRCALPHA)
    s.fill(wall + (255,))
    floor = tuple(max(0, c - 18) for c in wall)
    edge = tuple(min(255, c + 25) for c in wall)
    pygame.draw.rect(s, floor, (0, 62, ROOM_W, 24))
    pygame.draw.line(s, edge, (0, 62), (ROOM_W, 62), 2)

    if name == "quarters":
        pygame.draw.rect(s, (10, 14, 30), (74, 26, 26, 20))                    # window
        pygame.draw.rect(s, (120, 140, 180), (74, 26, 26, 20), 2)
        for sx, sy in ((80, 32), (90, 40), (95, 31), (84, 41)):
            s.set_at((sx, sy), (255, 255, 255))
        pygame.draw.rect(s, (80, 60, 50), (6, 55, 50, 9))                      # bed frame
        pygame.draw.rect(s, (170, 190, 230), (8, 47, 46, 9), border_radius=2)  # mattress
        pygame.draw.rect(s, (240, 240, 250), (9, 43, 12, 8), border_radius=3)  # pillow
        pygame.draw.rect(s, (70, 100, 190), (23, 47, 31, 9), border_radius=2)  # blanket
        pygame.draw.circle(s, DANGER, (102, 12), 4)                            # alarm light
    elif name == "corridor":
        pygame.draw.rect(s, (28, 34, 54), (5, 24, 16, 38))                     # side doors
        pygame.draw.rect(s, (28, 34, 54), (91, 24, 16, 38))
        pygame.draw.rect(s, (28, 34, 54), (46, 22, 20, 10))
        for r in ((5, 24, 16, 38), (91, 24, 16, 38), (46, 22, 20, 10)):
            pygame.draw.rect(s, (110, 130, 175), r, 2)
        pygame.draw.rect(s, (240, 240, 200), (38, 38, 36, 3), border_radius=1) # ceiling light
        for x in range(12, 100, 16):                                           # floor markings
            pygame.draw.rect(s, WARN, (x, 74, 8, 3))
    elif name == "engine":
        pygame.draw.line(s, (130, 140, 150), (8, 44), (62, 44), 7)             # coolant pipe
        pygame.draw.rect(s, (90, 98, 110), (30, 40, 6, 9))                     # pipe joint
        pygame.draw.rect(s, (90, 90, 100), (64, 22, 36, 42), border_radius=8)  # reactor housing
        pygame.draw.ellipse(s, WARN, (69, 30, 26, 28))                         # reactor glow
        pygame.draw.ellipse(s, (255, 230, 120), (76, 37, 12, 14))
        pygame.draw.circle(s, (200, 200, 210), (18, 30), 7)                    # gauge
        pygame.draw.line(s, DANGER, (18, 30), (22, 26), 2)
    elif name == "control":
        pygame.draw.rect(s, (60, 70, 95), (6, 50, 100, 14), border_radius=3)   # console desk
        for x, col in ((10, (20, 200, 140)), (33, (40, 160, 230))):
            pygame.draw.rect(s, (12, 16, 24), (x, 32, 21, 16))                 # screens
            pygame.draw.rect(s, col, (x + 2, 34, 17, 12))
        pygame.draw.rect(s, (110, 115, 125), (62, 38, 28, 12), border_radius=2)  # radio
        pygame.draw.circle(s, (40, 40, 40), (70, 44), 3)
        pygame.draw.circle(s, (40, 40, 40), (80, 44), 3)
        pygame.draw.line(s, (200, 200, 210), (86, 38), (96, 24), 2)            # antenna
    elif name == "lab":
        pygame.draw.rect(s, (200, 210, 225), (6, 48, 48, 14), border_radius=3) # bench
        pygame.draw.rect(s, (80, 220, 140), (12, 36, 8, 12), border_radius=2)  # flasks
        pygame.draw.rect(s, (170, 110, 230), (26, 32, 8, 16), border_radius=2)
        pygame.draw.rect(s, (90, 200, 240), (40, 38, 8, 10), border_radius=2)
    elif name == "storage":
        pygame.draw.rect(s, (100, 100, 112), (72, 32, 34, 3))                  # shelves
        pygame.draw.rect(s, (100, 100, 112), (72, 48, 34, 3))
        for r in ((8, 42, 28, 20), (40, 48, 24, 14), (14, 28, 20, 14)):       # crates
            pygame.draw.rect(s, (150, 110, 60), r)
            pygame.draw.rect(s, (100, 70, 35), r, 2)
            pygame.draw.line(s, (100, 70, 35), (r[0], r[1]), (r[0] + r[2], r[1] + r[3]), 1)
    elif name == "pod_bay":
        pygame.draw.polygon(s, (200, 90, 70), [(30, 46), (16, 64), (36, 60)])   # fins
        pygame.draw.polygon(s, (200, 90, 70), [(82, 46), (96, 64), (76, 60)])
        pygame.draw.ellipse(s, (225, 230, 240), (30, 24, 52, 40))              # pod body
        pygame.draw.circle(s, (60, 130, 200), (56, 42), 9)                     # window
        pygame.draw.circle(s, (150, 160, 180), (56, 42), 9, 2)
        pygame.draw.rect(s, (235, 120, 60), (50, 24, 12, 5), border_radius=2)  # nose stripe
    elif name == "airlock":
        pygame.draw.rect(s, WARN, (0, 74, ROOM_W, 12))                         # hazard stripes
        for x in range(-10, ROOM_W, 16):
            pygame.draw.polygon(s, (20, 20, 20), [(x, 86), (x + 8, 86), (x + 16, 74), (x + 8, 74)])
        pygame.draw.rect(s, (80, 80, 95), (34, 24, 44, 50), border_radius=4)   # door
        pygame.draw.rect(s, DANGER, (34, 24, 44, 50), 2, border_radius=4)
        pygame.draw.circle(s, (170, 170, 185), (56, 50), 9, 3)                 # wheel
        pygame.draw.line(s, (170, 170, 185), (56, 41), (56, 59), 2)
        pygame.draw.line(s, (170, 170, 185), (47, 50), (65, 50), 2)
        pygame.draw.circle(s, DANGER, (98, 30), 4)                             # warning light

    bar = pygame.Surface((ROOM_W, 20), pygame.SRCALPHA)                        # label strip
    bar.fill((0, 0, 0, 110))
    s.blit(bar, (0, 0))
    return round_mask(s)


def build_sprites():
    """Return (sprites dict, star list). Uses PNGs from assets/ when present."""
    sp = {}

    def pick(key, size, maker, mask=False):
        img = load_asset(key, size)
        if img is None:
            return maker()
        return round_mask(img) if mask else img

    sp["player"] = pick("player", PLAYER_SIZE, make_player)
    sp["rao_hurt"] = pick("dr_rao_hurt", RAO_HURT_SIZE, make_rao_hurt)
    sp["rao_saved"] = pick("dr_rao_saved", RAO_OK_SIZE, make_rao_saved)

    for room in ROOMS:
        sp["room_" + room] = pick("room_" + room, (ROOM_W, ROOM_H), lambda r=room: make_scene(r), mask=True)

    item_names = {item for _, _, items in ROOMS.values() for item in items}
    for item in item_names:
        sp["item_" + item] = pick("item_" + item, (ITEM_SIZE, ITEM_SIZE), lambda i=item: make_item_icon(i))

    sp["dim"] = pygame.Surface((ROOM_W, ROOM_H), pygame.SRCALPHA)
    pygame.draw.rect(sp["dim"], (0, 0, 0, 150), (0, 0, ROOM_W, ROOM_H), border_radius=8)
    sp["item_bg"] = pygame.Surface((ITEM_SIZE + 4, ITEM_SIZE + 4), pygame.SRCALPHA)
    pygame.draw.rect(sp["item_bg"], (0, 0, 0, 140), (0, 0, ITEM_SIZE + 4, ITEM_SIZE + 4), border_radius=5)

    rng = random.Random(7)
    stars = [(rng.randint(0, WIDTH), rng.randint(0, HEIGHT), rng.choice((1, 1, 2)), rng.random() * 6.28)
             for _ in range(90)]
    return sp, stars


# =====================================================================
#  GAME LOGIC (unchanged from the original)
# =====================================================================
def new_state():
    return {
        "rooms": copy.deepcopy(ROOMS),
        "room": "quarters",
        "inv": [],
        "moves": 20,
        "score": 0,
        "done": set(),
        "msg": "The reactor is leaking! Move with Arrow keys / WASD.",
        "ending": None,
    }


def room_rect(name):
    col, row = ROOM_POS[name]
    w, h = ROOM_W, ROOM_H
    x = 40 + col * 124
    y = 70 + row * 130
    return pygame.Rect(x, y, w, h)


def player_target(room):
    """Where the astronaut's feet should stand inside a room."""
    r = room_rect(room)
    return (r.centerx - 8, r.bottom - 8)


def trigger_ending(s, kind):
    fixed, saved = "reactor_fixed" in s["done"], "crew_saved" in s["done"]
    n = {
        "call": 1 if fixed and saved else 2 if fixed else 3,
        "launch": 4 if saved else 5,
        "timeout": 6,
        "trap": 7,
    }[kind]
    s["score"] += ENDS[n - 1][1]
    s["ending"] = ENDS[n - 1][0]


def move_player(s, direction):
    if s["ending"]:
        return
    dest = s["rooms"][s["room"]][1].get(direction)
    if not dest:
        s["msg"] = "You can't go that way."
        return
    if dest in LOCKS and LOCKS[dest][0] not in s["done"]:
        s["msg"] = LOCKS[dest][1]
        return
    s["room"] = dest
    s["moves"] -= 1
    if dest == "airlock":
        trigger_ending(s, "trap")
        return
    s["msg"] = f"Moved to {dest.replace('_', ' ').title()}."
    if "reactor_fixed" not in s["done"] and 0 < s["moves"] <= 5:
        s["msg"] = f"WARNING: Reactor critical! {s['moves']} moves left!"
    if s["moves"] <= 0 and "reactor_fixed" not in s["done"]:
        trigger_ending(s, "timeout")


def take_items(s):
    if s["ending"]:
        return
    items = s["rooms"][s["room"]][2]
    if not items:
        s["msg"] = "Nothing here to pick up."
        return
    picked = items.pop(0)
    s["inv"].append(picked)
    s["score"] += 5
    s["msg"] = f"Picked up {picked}."


def use_item(s, item):
    if s["ending"] or item not in s["inv"]:
        return
    if item == "oxygen_tank":
        s["moves"] += 5
        s["score"] += 5
        s["inv"].remove(item)
        s["msg"] = "You breathe deeply and feel stronger. (+5 moves)"
        return
    if (item, s["room"]) not in USES:
        s["msg"] = f"Nothing happens using {item} here."
        return
    flag, pts, msg, used, already = USES[(item, s["room"])]
    if flag in s["done"] and already:
        s["msg"] = already
        return
    s["done"].add(flag)
    s["score"] += pts
    if used:
        s["inv"].remove(item)
    s["msg"] = msg


def use_hint(s):
    if s["ending"]:
        return
    s["moves"] -= 1
    for flag, item, need, have in HINTS:
        if flag not in s["done"]:
            s["msg"] = "HINT: " + (have if item in s["inv"] else need)
            break
    else:
        s["msg"] = "HINT: Type/press [C] in control room or [L] in pod bay."
    if s["moves"] <= 0 and "reactor_fixed" not in s["done"]:
        trigger_ending(s, "timeout")


def special_action(s, action):
    if s["ending"]:
        return
    if s["room"] != PLACES[action][0]:
        s["msg"] = PLACES[action][1]
    elif action == "call" and "radio_fixed" not in s["done"]:
        s["msg"] = "The radio is dead. It needs a battery."
    else:
        trigger_ending(s, action)


# =====================================================================
#  DRAWING
# =====================================================================
def wrap_text(text, font, max_w):
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if font.size(test)[0] <= max_w:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_padlock(screen, x, y):
    pygame.draw.arc(screen, WARN, (x + 2, y, 12, 14), 0, math.pi, 3)
    pygame.draw.rect(screen, WARN, (x, y + 7, 16, 12), border_radius=3)
    pygame.draw.circle(screen, BG, (x + 8, y + 12), 2)


def draw_map(screen, s, small, sp, t, player_pos, moving):
    # connecting corridors first
    drawn = set()
    for name, (_, exits, _) in s["rooms"].items():
        r1 = room_rect(name).center
        for target in exits.values():
            pair = tuple(sorted((name, target)))
            if pair in drawn:
                continue
            drawn.add(pair)
            r2 = room_rect(target).center
            locked = (target in LOCKS and LOCKS[target][0] not in s["done"]) or (
                name in LOCKS and LOCKS[name][0] not in s["done"]
            )
            color = DANGER if locked else (70, 90, 125)
            pygame.draw.line(screen, color, r1, r2, 6)

    fixed = "reactor_fixed" in s["done"]
    saved = "crew_saved" in s["done"]

    for name in ROOM_POS:
        rect = room_rect(name)
        is_current = s["room"] == name
        border = PLAYER_COLOR if is_current else ROOM_BORDER
        if name == "airlock":
            border = DANGER
        elif name == "engine" and not fixed:
            border = WARN

        screen.blit(sp["room_" + name], rect.topleft)

        # animated coolant leak in the engine room
        if name == "engine" and not fixed:
            for k in range(3):
                phase = (t * 1.5 + k * 0.33) % 1
                pygame.draw.circle(screen, (80, 200, 255),
                                   (rect.x + 24 + k * 9, int(rect.y + 48 + phase * 14)), 2)

        # Dr. Rao in the lab
        if name == "lab":
            if saved:
                r = sp["rao_saved"].get_rect(midbottom=(rect.right - 20, rect.bottom - 6))
                screen.blit(sp["rao_saved"], r)
            else:
                r = sp["rao_hurt"].get_rect(midbottom=(rect.right - 30, rect.bottom - 8))
                screen.blit(sp["rao_hurt"], r)
                pulse = 3 + int(abs(math.sin(t * 4)) * 3)
                pygame.draw.circle(screen, DANGER, (r.centerx, r.top - 8), pulse)

        locked_room = name in LOCKS and LOCKS[name][0] not in s["done"]
        items = s["rooms"][name][2]
        if locked_room:
            screen.blit(sp["dim"], rect.topleft)
            draw_padlock(screen, rect.centerx - 8, rect.y + 28)
            txt = small.render("LOCKED", True, DANGER)
            screen.blit(txt, (rect.centerx - txt.get_width() // 2, rect.y + 52))
        else:
            for i, item in enumerate(items):
                ix, iy = rect.x + 6 + i * 28, rect.y + 24
                bob = int(math.sin(t * 3 + i) * 2)
                screen.blit(sp["item_bg"], (ix - 2, iy - 2 + bob))
                icon = sp.get("item_" + item)
                if icon:
                    screen.blit(icon, (ix, iy + bob))

        pygame.draw.rect(screen, border, rect, 3 if is_current else 2, border_radius=8)
        label = name.replace("_", " ").upper()
        screen.blit(small.render(label, True, TEXT_COLOR), (rect.x + 8, rect.y + 4))

    # the astronaut (drawn last so it can glide across corridors)
    px, py = player_pos
    bob = math.sin(t * (12 if moving else 3)) * (2.5 if moving else 1)
    pygame.draw.ellipse(screen, PLAYER_COLOR, (int(px) - 14, int(py) - 4, 28, 8), 2)
    pr = sp["player"].get_rect(midbottom=(int(px), int(py + bob)))
    screen.blit(sp["player"], pr)


def render(screen, s, sp, fonts, stars, t, player_pos, moving):
    """Draw one full frame. Returns the clickable inventory buttons."""
    title_font, font, small = fonts
    screen.fill(BG)

    for x, y, r, ph in stars:
        b = 110 + int(80 * math.sin(t * 2 + ph))
        pygame.draw.circle(screen, (b, b, min(255, b + 30)), (x, y), r)

    screen.blit(title_font.render("STATION ORION // DECK MAP", True, PLAYER_COLOR), (40, 24))
    draw_map(screen, s, small, sp, t, player_pos, moving)

    # right-hand HUD panel
    panel = pygame.Rect(680, 20, 320, 580)
    pygame.draw.rect(screen, PANEL_BG, panel, border_radius=10)
    pygame.draw.rect(screen, ROOM_BORDER, panel, 2, border_radius=10)

    moves_col = DANGER if s["moves"] <= 5 else TEXT_COLOR
    screen.blit(title_font.render(f"MOVES: {s['moves']}  SCORE: {s['score']}", True, moves_col), (696, 36))

    desc = s["rooms"][s["room"]][0]
    if "crew_saved" in s["done"]:
        desc = desc.replace("lies injured on the floor", "is awake and recovering")
    y = 80
    for line in wrap_text(desc, font, 288):
        screen.blit(font.render(line, True, TEXT_COLOR), (696, y))
        y += 22

    y += 14
    pygame.draw.line(screen, ROOM_BORDER, (696, y), (984, y), 1)
    y += 12
    for line in wrap_text(s["msg"], font, 288):
        screen.blit(font.render(line, True, WARN), (696, y))
        y += 22

    # clickable inventory with item icons
    y += 18
    screen.blit(title_font.render("INVENTORY (Click / 1-9)", True, PLAYER_COLOR), (696, y))
    y += 30
    inv_buttons = []
    if not s["inv"]:
        screen.blit(font.render("(empty)", True, MUTED), (696, y))
    for i, item in enumerate(s["inv"]):
        btn = pygame.Rect(696, y, 288, 30)
        pygame.draw.rect(screen, ROOM_FILL, btn, border_radius=6)
        pygame.draw.rect(screen, SUCCESS, btn, 1, border_radius=6)
        icon = sp.get("item_" + item)
        if icon:
            screen.blit(icon, (702, y + 4))
        screen.blit(font.render(f"[{i+1}] Use {item}", True, TEXT_COLOR), (732, y + 6))
        inv_buttons.append((btn, item))
        y += 36

    controls = [
        "CONTROLS:",
        "Arrows / WASD : Move",
        "[T]           : Take item",
        "[H]           : Hint (-1 move)",
        "[C]           : Call radio",
        "[L]           : Launch pod",
    ]
    cy = 435
    for c in controls:
        screen.blit(small.render(c, True, MUTED), (696, cy))
        cy += 20

    # ending overlay
    if s["ending"]:
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((10, 12, 20, 220))
        screen.blit(overlay, (0, 0))
        big = pygame.transform.scale(sp["player"], (PLAYER_SIZE[0] * 3, PLAYER_SIZE[1] * 3))
        screen.blit(big, (WIDTH // 2 - big.get_width() // 2, 70))
        ey = 210
        for line in wrap_text(s["ending"], title_font, 760):
            surf = title_font.render(line, True, PLAYER_COLOR)
            screen.blit(surf, (WIDTH // 2 - surf.get_width() // 2, ey))
            ey += 34
        sub = font.render(f"Final Score: {s['score']}  |  Press [R] to Play Again", True, TEXT_COLOR)
        screen.blit(sub, (WIDTH // 2 - sub.get_width() // 2, ey + 20))

    return inv_buttons


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Station Orion - 2D Map")
    clock = pygame.time.Clock()
    fonts = (
        pygame.font.SysFont("consolas", 22, bold=True),
        pygame.font.SysFont("consolas", 16),
        pygame.font.SysFont("consolas", 13),
    )
    sprites, stars = build_sprites()

    s = new_state()
    player_pos = list(player_target(s["room"]))
    inv_buttons = []

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return
            if event.type == pygame.KEYDOWN:
                if s["ending"] and event.key == pygame.K_r:
                    s = new_state()
                elif event.key in (pygame.K_UP, pygame.K_w):
                    move_player(s, "north")
                elif event.key in (pygame.K_DOWN, pygame.K_s):
                    move_player(s, "south")
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    move_player(s, "west")
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    move_player(s, "east")
                elif event.key == pygame.K_t:
                    take_items(s)
                elif event.key == pygame.K_h:
                    use_hint(s)
                elif event.key == pygame.K_c:
                    special_action(s, "call")
                elif event.key == pygame.K_l:
                    special_action(s, "launch")
                elif pygame.K_1 <= event.key <= pygame.K_9:
                    idx = event.key - pygame.K_1
                    if idx < len(s["inv"]):
                        use_item(s, s["inv"][idx])
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for rect, item in inv_buttons:
                    if rect.collidepoint(event.pos):
                        use_item(s, item)

        # glide the astronaut toward the current room
        tx, ty = player_target(s["room"])
        dx, dy = tx - player_pos[0], ty - player_pos[1]
        moving = math.hypot(dx, dy) > 2
        if moving:
            player_pos[0] += dx * 0.25
            player_pos[1] += dy * 0.25
        else:
            player_pos[0], player_pos[1] = tx, ty

        t = pygame.time.get_ticks() / 1000.0
        inv_buttons = render(screen, s, sprites, fonts, stars, t, player_pos, moving)

        pygame.display.flip()
        clock.tick(30)


if __name__ == "__main__":
    main()