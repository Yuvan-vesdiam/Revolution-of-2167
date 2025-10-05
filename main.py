# capital_defense.py
# Single-file Pygame story+missions prototype
# - Two speakers: Archivist-7 (lore narrator) & Director Lysandra Vale (mission handler)
# - Cutscenes with backgrounds & portraits
# - Clash-Royale-style battles as missions (2 lanes, cards, elixir, simple AI)
# - Image paths are placeholders; falls back to shapes if files are missing

import pygame, sys, os, math, random

# ============================ Setup ============================
pygame.init()
WIDTH, HEIGHT = 1000, 600
WIN = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Capital Defense: 1967◆2167")
clock = pygame.time.Clock()

# Fonts / Colors
FONT  = pygame.font.SysFont(None, 24)
NAMEF = pygame.font.SysFont(None, 24, bold=True)
BFONT = pygame.font.SysFont(None, 36)
TITLE = pygame.font.SysFont(None, 48)
WHITE=(255,255,255); BLACK=(15,15,20); GREY=(120,120,135)
RED=(220,70,70); BLUE=(70,120,255); GREEN=(80,200,120); ORANGE=(255,170,60)
PURPLE=(160,100,220); GOLD=(250,210,80); PANEL=(30,30,38); PANEL2=(70,70,90)

LANE_H = 80
LANE_Y = [HEIGHT//3, 2*HEIGHT//3]

def clamp(v, lo, hi): return max(lo, min(hi, v))

def draw_text(surf, text, pos, color=WHITE, font=FONT):
    surf.blit(font.render(text, True, color), pos)

def safe_load(path):
    try:
        if path and os.path.exists(path):
            return pygame.image.load(path).convert_alpha()
    except Exception:
        pass
    return None

def scale_fit(img, w, h):
    if not img: return None
    iw, ih = img.get_size()
    s = min(w/iw, h/ih)
    return pygame.transform.smoothscale(img, (int(iw*s), int(ih*s)))

def scale_exact(img, w, h):
    if not img: return None
    return pygame.transform.smoothscale(img, (w, h))

def circle_rect_collide(cx, cy, r, rect):
    closest_x = clamp(cx, rect.left, rect.right)
    closest_y = clamp(cy, rect.top, rect.bottom)
    dx = cx - closest_x
    dy = cy - closest_y
    return dx*dx + dy*dy <= r*r

# ============================ Assets (EDIT PATHS, add your images) ============================
ASSETS = {
    # Backgrounds per scene/mission (used during talking AND battles)
    "bg.boot":        "assets/bg/boot.png",        # optional boot splash
    "bg.dockyard":    "assets/bg/city_dock.png",
    "bg.factory":     "assets/bg/factory.png",
    "bg.spaceport":   "assets/bg/spaceport.png",
    "bg.palace":      "assets/bg/palace.png",
    "bg.default":     "assets/bg/default.png",

    # Character portraits (PNGs with transparency recommended)
    "char.archivist": "assets/chars/archivist.png", # Archivist-7 (narrator)
    "char.handler":   "assets/chars/lysandra.png",  # Director Lysandra Vale
    "char.voss":      "assets/chars/voss.png",      # Player (optional)

    # UI dialog box (optional pretty panel image)
    "ui.box":         "assets/ui/dialog_box.png",

    # Towers (optional) — add real tower images here
    "tower.blue":     "assets/towers/tower_blue.png",
    "tower.red":      "assets/towers/tower_red.png",

    # Card art (shown in hand)
    "card.Knight":    "assets/cards/knight.png",
    "card.Archer":    "assets/cards/archer.png",
    "card.Giant":     "assets/cards/giant.png",
    "card.Rogue":     "assets/cards/rogue.png",
    "card.Musk":      "assets/cards/musketeer.png",
    "card.Fireball":  "assets/cards/fireball.png",

    # Unit sprites (on field) — if missing, we'll auto-fallback to card art so there are no "dots"
    "unit.Knight":    "assets/units/knight.png",
    "unit.Archer":    "assets/units/archer.png",
    "unit.Giant":     "assets/units/giant.png",
    "unit.Rogue":     "assets/units/rogue.png",
    "unit.Musk":      "assets/units/musketeer.png",
}

# ============================ Battle Specs ============================
CARD_SPECS = {
    "Knight":{"name":"Knight","cost":3,"hp":120,"dmg":14,"atk_spd":0.7,"speed":75,"range":18,"radius":12,"target":"any"},
    "Archer":{"name":"Archer","cost":2,"hp":60,"dmg":10,"atk_spd":0.6,"speed":70,"range":150,"radius":10,"target":"any"},
    "Giant":{"name":"Giant","cost":5,"hp":220,"dmg":22,"atk_spd":1.0,"speed":55,"range":20,"radius":14,"target":"building"},
    "Rogue":{"name":"Rogue","cost":3,"hp":85,"dmg":18,"atk_spd":0.5,"speed":95,"range":16,"radius":10,"target":"any"},
    "Musk":{"name":"Musk","cost":4,"hp":90,"dmg":20,"atk_spd":0.9,"speed":65,"range":190,"radius":11,"target":"any"},
    "Fireball":{"name":"Fireball","cost":4,"spell":True,"radius":70,"damage":60}
}

def load_card_art():
    imgs = {}
    for n in CARD_SPECS:
        path = ASSETS.get(f"card.{n}")
        imgs[n] = safe_load(path)
    return imgs

def load_unit_sprites(card_art_fallback):
    """
    Prefer a dedicated unit sprite; if missing, fall back to the card art so
    units are always rendered as images (no dots).
    """
    imgs = {}
    for n in CARD_SPECS:
        if CARD_SPECS[n].get("spell"):
            continue
        path = ASSETS.get(f"unit.{n}")
        sprite = safe_load(path)
        if not sprite:
            sprite = card_art_fallback.get(n)
        imgs[n] = sprite
    return imgs

def load_tower_images():
    return safe_load(ASSETS.get("tower.blue")), safe_load(ASSETS.get("tower.red"))

# ============================ Story Engine ============================
class DialogueBox:
    def __init__(self, w, h):
        self.rect = pygame.Rect(40, h-200, w-80, 160)
        self.name_rect = pygame.Rect(self.rect.x+16, self.rect.y-36, 280, 30)
        self.pad = 18
        self.ui_box = safe_load(ASSETS.get("ui.box"))
        if self.ui_box:
            self.ui_box = scale_exact(self.ui_box, self.rect.width, self.rect.height)

    def draw_box(self, surf):
        if self.ui_box:
            surf.blit(self.ui_box, (self.rect.x, self.rect.y))
        else:
            pygame.draw.rect(surf, PANEL, self.rect, border_radius=12)
            pygame.draw.rect(surf, PANEL2, self.rect, 2, border_radius=12)

    def draw_name(self, surf, name):
        if not name: return
        pygame.draw.rect(surf, PANEL, self.name_rect, border_radius=10)
        pygame.draw.rect(surf, PANEL2, self.name_rect, 2, border_radius=10)
        surf.blit(NAMEF.render(name, True, WHITE), (self.name_rect.x+12, self.name_rect.y+4))

    def draw_text(self, surf, text):
        # wrap to 4 lines max
        max_w = self.rect.width - 2*self.pad
        words = text.split(" ")
        lines, cur = [], ""
        for w in words:
            t = (cur+" "+w).strip()
            if FONT.size(t)[0] <= max_w:
                cur = t
            else:
                lines.append(cur); cur = w
        if cur: lines.append(cur)
        y = self.rect.y + self.pad
        for line in lines[:4]:
            surf.blit(FONT.render(line, True, WHITE), (self.rect.x + self.pad, y))
            y += FONT.get_linesize()

class ChoiceMenu:
    def __init__(self):
        self.options = []
        self.active = False
        self.hover = -1

    def show(self, options):
        self.options = options
        self.active = True
        self.hover = -1

    def hide(self):
        self.active = False
        self.options = []
        self.hover = -1

    def draw(self, surf):
        if not self.active: return
        base_y = 120
        for i,(text,_) in enumerate(self.options):
            r = pygame.Rect(WIDTH//2-320, base_y+i*60, 640, 48)
            color = (50,50,60) if i!=self.hover else (70,70,100)
            pygame.draw.rect(surf, color, r, border_radius=10)
            pygame.draw.rect(surf, (120,120,160), r, 2, border_radius=10)
            surf.blit(FONT.render(f"{i+1}. {text}", True, WHITE), (r.x+16, r.y+10))

    def handle_mouse(self, pos):
        if not self.active: return
        self.hover = -1
        base_y = 120
        for i in range(len(self.options)):
            r = pygame.Rect(WIDTH//2-320, base_y+i*60, 640, 48)
            if r.collidepoint(pos):
                self.hover = i

    def click(self, idx):
        if not self.active: return None
        if 0 <= idx < len(self.options):
            return self.options[idx][1]
        return None

class StoryEngine:
    """
    Step dict types:
      {"bg":"dockyard"}                      # set background
      {"show":{"who":"archivist","side":"left"}}  # show portrait
      {"hide":"archivist"}                   # hide portrait
      {"say":{"name":"Archivist-7","who":"archivist","text":"..."}}
      {"choice":[{"text":"...", "goto":"labelX"}, ...]}
      {"label":"start"}
      {"goto":"labelX"}
      {"set":{"flag": True}}                 # optional flags
      {"if":{"flag":"flag","goto":"labelY"}}
      {"title":"Capital Defense"}
    """
    def __init__(self):
        # Load BGs
        self.bg_map = {}
        for k,v in ASSETS.items():
            if k.startswith("bg."):
                img = safe_load(v)
                if img: self.bg_map[k.split(".",1)[1]] = scale_exact(img, WIDTH, HEIGHT)
        self.bg = self.bg_map.get("default", None)

        # Load portraits
        self.portraits = {}
        for k,v in ASSETS.items():
            if k.startswith("char."):
                who = k.split(".",1)[1]
                img = safe_load(v)
                if img: self.portraits[who] = img

        self.active_portraits = {} # who -> (surf, rect)
        self.portrait_scale = 0.60

        self.dialog = DialogueBox(WIDTH, HEIGHT)
        self.menu = ChoiceMenu()

        self.labels = {}
        self.script = []
        self.idx = 0
        self.flags = {}
        self.typing_text = ""
        self.full_text = ""
        self.type_timer = 0.0
        self.type_speed = 0.015
        self.done_typing = True
        self.current_name = ""

    def set_script(self, script):
        self.script = script[:]
        self.labels = {i["label"]: idx for idx,i in enumerate(self.script) if "label" in i}
        self.idx = 0
        self.flags = {}
        self.typing_text = ""
        self.full_text = ""
        self.done_typing = True
        self.current_name = ""
        self.menu.hide()
        self.active_portraits.clear()
        # advance to first speaking line
        self.advance()

    def set_bg(self, name):
        self.bg = self.bg_map.get(name, self.bg_map.get("default"))

    def show_portrait(self, who, side):
        img = self.portraits.get(who)
        if not img: return
        w,h = img.get_size()
        surf = pygame.transform.smoothscale(img, (int(w*self.portrait_scale), int(h*self.portrait_scale)))
        rect = surf.get_rect()
        rect.midbottom = (WIDTH*0.24, HEIGHT-42) if side=="left" else (WIDTH*0.76, HEIGHT-42)
        self.active_portraits[who] = (surf, rect)

    def hide_portrait(self, who):
        if who in self.active_portraits: del self.active_portraits[who]

    def start_typing(self, text, name=None):
        self.full_text = text
        self.typing_text = ""
        self.type_timer = 0.0
        self.done_typing = False
        self.current_name = name or ""

    def update_typing(self, dt):
        if self.done_typing: return
        self.type_timer += dt
        while self.type_timer >= self.type_speed:
            self.type_timer -= self.type_speed
            if len(self.typing_text) < len(self.full_text):
                self.typing_text += self.full_text[len(self.typing_text)]
            else:
                self.done_typing = True
                break

    def skip_or_advance(self):
        if not self.done_typing:
            self.typing_text = self.full_text
            self.done_typing = True
            return
        if self.menu.active:
            return
        self.advance()

    def goto(self, label):
        self.idx = self.labels.get(label, self.idx)
        self.advance()

    def set_flag(self, name, value):
        self.flags[name] = value

    def eval_if(self, flag, target):
        if self.flags.get(flag, False):
            self.goto(target)
        else:
            self.advance()

    def advance(self):
        while self.idx < len(self.script):
            step = self.script[self.idx]
            self.idx += 1

            if "bg" in step:
                self.set_bg(step["bg"]); continue
            if "show" in step:
                who = step["show"]["who"]; side = step["show"].get("side","left")
                self.show_portrait(who, side); continue
            if "hide" in step:
                self.hide_portrait(step["hide"]); continue
            if "set" in step:
                for k,v in step["set"].items(): self.set_flag(k,v)
                continue
            if "if" in step:
                self.eval_if(step["if"]["flag"], step["if"]["goto"]); return
            if "goto" in step:
                self.goto(step["goto"]); return
            if "title" in step:
                # title splash
                self.start_typing(step["title"], name="")
                return
            if "say" in step:
                name = step["say"].get("name","")
                text = step["say"]["text"]
                self.start_typing(text, name=name)
                return
            if "choice" in step:
                opts = [(c["text"], c["goto"]) for c in step["choice"]]
                self.menu.show(opts); return
        # end
        self.start_typing("...", name="")

    def draw(self, surf, dt):
        # Background during talking (requested)
        if self.bg: surf.blit(self.bg, (0,0))
        else: surf.fill((28,28,36))

        # portraits
        for _,(img,rect) in self.active_portraits.items():
            surf.blit(img, rect)

        # dialog UI
        self.dialog.draw_box(surf)
        if self.current_name:
            self.dialog.draw_name(surf, self.current_name)
        self.update_typing(dt)
        self.dialog.draw_text(surf, self.typing_text)

        # hint
        if self.menu.active:
            self.menu.draw(surf)
        else:
            if self.done_typing:
                hint = FONT.render("SPACE/Click to continue", True, GREY)
                surf.blit(hint, (WIDTH - hint.get_width() - 24, HEIGHT - 36))

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if pygame.K_1 <= event.key <= pygame.K_9 and self.menu.active:
                idx = event.key - pygame.K_1
                label = self.menu.click(idx)
                if label: self.goto(label)
            elif event.key == pygame.K_SPACE:
                self.skip_or_advance()
        if event.type == pygame.MOUSEMOTION:
            self.menu.handle_mouse(event.pos)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.menu.active:
                if self.menu.hover != -1:
                    label = self.menu.click(self.menu.hover)
                    if label: self.goto(label)
            else:
                self.skip_or_advance()

# ============================ Battle (Clash-like) ============================
class Tower:
    def __init__(self, x, y, side, img=None, hp=120, rng=200, dmg=8, cd=0.9):
        self.side = side
        self.max_hp = hp
        self.hp = hp
        self.range = rng
        self.damage = dmg
        self.cooldown = cd
        self._cd = 0.0
        self.sprite = None
        if img:
            # Bigger footprint for towers so they look like real images (not dots)
            self.sprite = scale_exact(img, 64, 128)
            self.rect = self.sprite.get_rect(center=(x,y))
        else:
            self.rect = pygame.Rect(x-21, y-48, 42, 96)

    @property
    def alive(self): return self.hp>0
    def take(self, dmg): self.hp = clamp(self.hp - dmg, 0, self.max_hp)

    def update(self, dt, units):
        if not self.alive: return None
        self._cd -= dt
        enemies = [u for u in units if u.alive and u.side!=self.side]
        if not enemies: return None
        cx,cy = self.rect.center
        inr = [(u, math.hypot(u.pos[0]-cx, u.pos[1]-cy)) for u in enemies]
        inr = [p for p in inr if p[1] <= self.range]
        if inr and self._cd <= 0:
            self._cd = self.cooldown
            target = min(inr, key=lambda x:x[1])[0]
            target.take(self.damage)
            return ("hit", target)
        return None

    def draw(self, surf):
        if self.sprite and self.alive:
            surf.blit(self.sprite, self.rect)
        else:
            color = BLUE if self.side=="player" else RED
            if not self.alive: color = GREY
            pygame.draw.rect(surf, color, self.rect, border_radius=6)
        # HP bar
        bar_w = self.rect.width if self.sprite else 42
        w = int(bar_w*(self.hp/self.max_hp))
        x = self.rect.centerx - bar_w//2
        y = self.rect.top - 10
        pygame.draw.rect(surf, BLACK, (x,y,bar_w,6))
        if w>0: pygame.draw.rect(surf, GREEN, (x,y,w,6))

class Unit:
    def __init__(self, x, y, side, spec, sprite=None):
        self.side = side
        self.name = spec["name"]
        self.max_hp = spec["hp"]; self.hp = float(self.max_hp)
        self.speed = spec["speed"] * (1 if side=="player" else -1)
        self.damage = spec["dmg"]
        self.atk_spd = spec["atk_spd"]
        self.range = spec["range"]
        self.radius = spec["radius"]
        self.target_type = spec["target"]
        self._cd = 0.0
        self.pos = [x,y]
        self.lane_y = y
        self.hit_flash = 0.0
        # Always try to use an image (unit sprite or card art fallback)
        self.sprite = None
        if sprite:
            # Use a consistent card-sized unit on field
            base_w = 56 if self.name=="Giant" else 48
            base_h = 56 if self.name=="Giant" else 48
            img = scale_exact(sprite, base_w, base_h)
            if self.side=="enemy": img = pygame.transform.flip(img, True, False)
            self.sprite = img
            self.sprite_rect = self.sprite.get_rect(center=(int(x),int(y)))

    @property
    def alive(self): return self.hp>0
    def take(self, dmg):
        self.hp = clamp(self.hp - dmg, 0, self.max_hp)
        self.hit_flash = 0.12

    def dist(self, x, y): return math.hypot(self.pos[0]-x, self.pos[1]-y)

    def update(self, dt, units, towers):
        if not self.alive: return
        self._cd -= dt
        self.hit_flash = max(0.0, self.hit_flash - dt)

        enemies = [u for u in units if u.alive and u.side!=self.side]
        buildings = [t for t in towers if t.alive and t.side!=self.side]
        cx, cy = self.pos

        def same_lane(y): return abs(y - self.lane_y) <= LANE_H*0.7

        cand_units = [(u, self.dist(u.pos[0], u.pos[1])) for u in enemies if same_lane(u.pos[1])]
        cand_tows  = [(t, self.dist(t.rect.centerx, t.rect.centery)) for t in buildings if same_lane(t.rect.centery)]

        target = None
        if self.target_type=="any":
            in_unit = [p for p in cand_units if p[1] <= self.range]
            if in_unit: target = min(in_unit, key=lambda x:x[1])[0]
        else:
            in_tow = [p for p in cand_tows if p[1] <= self.range]
            if in_tow: target = min(in_tow, key=lambda x:x[1])[0]

        # blocking
        block = [(u, self.dist(u.pos[0],u.pos[1])) for u in enemies]
        block.sort(key=lambda x:x[1])
        if block and block[0][1] < self.range*0.9: target = block[0][0]

        if target is None:
            ahead = None
            if buildings:
                lt = [t for t in buildings if same_lane(t.rect.centery)]
                ahead = min(lt, key=lambda t: abs(t.rect.centerx - cx)) if lt else min(buildings, key=lambda t: abs(t.rect.centerx - cx))
            self.pos[0] += self.speed * dt
            if ahead and circle_rect_collide(self.pos[0], self.pos[1], self.radius, ahead.rect):
                self.pos[0] -= self.speed * dt
        else:
            if self._cd <= 0:
                self._cd = self.atk_spd
                if isinstance(target, Unit): target.take(self.damage)
                else: target.take(self.damage)

        if self.sprite:
            self.sprite_rect.center = (int(self.pos[0]), int(self.pos[1]))

    def draw(self, surf):
        if self.sprite:
            # draw sprite with a subtle outline flash on hit
            surf.blit(self.sprite, self.sprite_rect)
            if self.hit_flash>0:
                pygame.draw.circle(surf, ORANGE, (int(self.pos[0]), int(self.pos[1])), max(6,self.radius+8), 2)
        else:
            # Fallback (should rarely happen now)
            base = BLUE if self.side=="player" else RED
            if self.hit_flash>0: base = GOLD
            pygame.draw.circle(surf, base, (int(self.pos[0]), int(self.pos[1])), self.radius)
        # hp bar
        w = 32; x = int(self.pos[0]-w/2); y = int(self.pos[1]-self.radius-12)
        pygame.draw.rect(surf, BLACK, (x,y,w,5))
        if self.hp>0:
            pygame.draw.rect(surf, GREEN, (x,y, int(w*(self.hp/self.max_hp)),5))

def cast_fireball(center, radius, damage, enemies_units, enemies_towers, fx_events):
    cx, cy = center
    for u in enemies_units:
        if u.alive and math.hypot(u.pos[0]-cx, u.pos[1]-cy) <= radius: u.take(damage)
    for t in enemies_towers:
        if t.alive and math.hypot(t.rect.centerx-cx, t.rect.centery-cy) <= radius:
            t.take(int(damage*0.6))
    fx_events.append(("aoe", (cx,cy), 0.22, radius))

class Hand:
    def __init__(self, deck):
        self.draw = deck[:]
        random.shuffle(self.draw)
        self.hand = []
        while len(self.hand)<4 and self.draw:
            self.hand.append(self.draw.pop())

    def play_index(self, idx):
        if idx<0 or idx>=len(self.hand): return None
        card = self.hand.pop(idx)
        if not self.draw:
            self.draw = list(CARD_SPECS.keys())
            random.shuffle(self.draw)
        self.hand.append(self.draw.pop())
        return card

class PlayerState:
    def __init__(self, side, deck, tower_img=None, elixir_rate=1.2, tower_hp_mult=1.0):
        self.side = side
        self.spawn_x = 140 if side=="player" else WIDTH-140
        # towers
        hp = int(120*tower_hp_mult)
        if side=="player":
            self.towers = [Tower(80, LANE_Y[0], side, img=tower_img, hp=hp),
                           Tower(80, LANE_Y[1], side, img=tower_img, hp=hp)]
        else:
            self.towers = [Tower(WIDTH-122, LANE_Y[0], side, img=tower_img, hp=hp),
                           Tower(WIDTH-122, LANE_Y[1], side, img=tower_img, hp=hp)]
        # economy
        self.elixir = 5.0; self.max_elixir=10.0; self.elixir_rate = elixir_rate
        # cards
        self.deck = deck[:]
        self.hand = Hand(self.deck)
        self.selected = 0

    def update_elixir(self, dt):
        self.elixir = clamp(self.elixir + self.elixir_rate*dt, 0, self.max_elixir)

    def can_play(self, name): return self.elixir >= CARD_SPECS[name]["cost"]

    def try_play(self, idx, lane, units, unit_sprites):
        name = self.hand.hand[idx]
        spec = CARD_SPECS[name]
        if self.elixir < spec["cost"]: return False
        self.elixir -= spec["cost"]
        y = LANE_Y[lane]; x = self.spawn_x
        if spec.get("spell"):
            # spells are handled by Battle when player clicks (cursor position)
            # here we just cycle the card
            self.hand.play_index(idx); return ("spell", name)
        sprite = unit_sprites.get(name)
        units.append(Unit(x, y, self.side, spec, sprite=sprite))
        self.hand.play_index(idx)
        return True

class SimpleAI:
    def __init__(self, side_state, opp_state, interval=1.1, allowed=None):
        self.me = side_state
        self.opp = opp_state
        self.timer = 0.0
        self.interval = interval
        self.allowed = allowed[:] if allowed else self.me.deck[:]

    def update(self, dt, units, sprites):
        self.timer -= dt
        if self.timer>0: return
        self.timer = self.interval + random.uniform(-0.3,0.3)
        # measure lane pressure
        press=[0,0]
        for u in units:
            if not u.alive or u.side==self.me.side: continue
            lane = 0 if abs(u.pos[1]-LANE_Y[0])<abs(u.pos[1]-LANE_Y[1]) else 1
            press[lane]+=1
        playable = [(i,n) for i,n in enumerate(self.me.hand.hand) if n in self.allowed and self.me.can_play(n)]
        if not playable: return
        # prefer defense (lane with higher pressure), sometimes tank
        lane = 0 if press[0]>press[1] else 1
        if random.random()<0.3: lane = random.choice([0,1])
        pick = min(playable, key=lambda p:CARD_SPECS[p[1]]["cost"])[0]
        giant_idx = next((i for i,n in playable if n=="Giant"), None)
        if giant_idx is not None and random.random()<0.35: pick = giant_idx
        self.me.try_play(pick, lane, units, sprites)
        # AI ignores spells for simplicity here

class Battle:
    def __init__(self, mission_cfg, bg_surface, card_art, unit_sprites, tower_blue_img, tower_red_img):
        self.bg = bg_surface
        self.card_art = card_art
        self.unit_sprites = unit_sprites
        self.tower_blue = tower_blue_img
        self.tower_red  = tower_red_img

        # mission tuning
        p_rate = mission_cfg.get("player_elixir_rate", 1.2)
        e_rate = mission_cfg.get("enemy_elixir_rate", 1.1)
        ai_interval = mission_cfg.get("ai_interval", 1.1)
        tower_hp_mult = mission_cfg.get("tower_hp_mult", 1.0)

        self.player = PlayerState("player", mission_cfg["player_deck"], tower_img=self.tower_blue, elixir_rate=p_rate, tower_hp_mult=tower_hp_mult)
        self.enemy  = PlayerState("enemy",  mission_cfg["enemy_deck"],  tower_img=self.tower_red,  elixir_rate=e_rate, tower_hp_mult=tower_hp_mult)
        self.ai = SimpleAI(self.enemy, self.player, interval=ai_interval, allowed=mission_cfg["enemy_deck"])

        self.units = []
        self.fx_events = []  # ("aoe",(x,y),t_left,radius)

        self.over = False
        self.winner = None

        self.card_w, self.card_h = 124, 76
        self.hand_y = HEIGHT - 28 - 14 - self.card_h

    def update(self, dt):
        if self.over: return
        self.player.update_elixir(dt); self.enemy.update_elixir(dt)
        self.ai.update(dt, self.units, self.unit_sprites)

        all_towers = self.player.towers + self.enemy.towers
        # towers shoot
        for t in all_towers:
            res = t.update(dt, self.units)
            if res and res[0]=="hit":
                target = res[1]
                self.fx_events.append(("hit",(target.pos[0],target.pos[1]),0.08,6))

        # units update
        for u in self.units: u.update(dt, self.units, all_towers)
        # cleanup
        self.units = [u for u in self.units if u.alive and -60<u.pos[0]<WIDTH+60]

        # fx update
        new_fx=[]
        for kind,pos,t,r in self.fx_events:
            t-=dt
            if t>0: new_fx.append((kind,pos,t,r))
        self.fx_events=new_fx

        # win/lose
        if all(not t.alive for t in self.enemy.towers):
            self.over=True; self.winner="YOU WIN!"
        elif all(not t.alive for t in self.player.towers):
            self.over=True; self.winner="YOU LOSE!"

    def draw(self, surf):
        # background during battle
        if self.bg: surf.blit(self.bg,(0,0))
        else:
            surf.fill((238,238,238))
            for y in LANE_Y:
                pygame.draw.rect(surf, (222,230,240), (0,y-LANE_H//2, WIDTH, LANE_H))
                pygame.draw.line(surf, (210,210,210), (0,y), (WIDTH,y), 1)
            pygame.draw.line(surf, (200,200,200), (WIDTH//2,0),(WIDTH//2,HEIGHT),1)

        # towers (now show real images if you add them)
        for t in self.player.towers + self.enemy.towers: t.draw(surf)
        # units (now always image-based via sprite or card fallback)
        for u in self.units: u.draw(surf)
        # fx
        for kind,(x,y),t,r in self.fx_events:
            if kind=="hit": pygame.draw.circle(surf, ORANGE, (int(x),int(y)), 6, 2)
            if kind=="aoe":
                s=pygame.Surface((2*r,2*r), pygame.SRCALPHA)
                pygame.draw.circle(s, (255,120,40,140), (r,r), r, 6)
                surf.blit(s,(int(x-r),int(y-r)))

        # HUD
        draw_text(surf, "1–4 select card • Left-click your half to deploy • R restart", (16,12), GREY)
        # elixir
        bar_w,bar_h=260,16; x,y=16, HEIGHT-28
        pygame.draw.rect(surf, BLACK, (x-2,y-2,bar_w+4,bar_h+4), 2)
        fill=int(bar_w*(self.player.elixir/self.player.max_elixir))
        pygame.draw.rect(surf, PURPLE,(x,y,fill,bar_h))
        draw_text(surf, f"Elixir: {self.player.elixir:.1f}/10", (x, y-20), WHITE)

        # hand
        gap=8; rx=16
        for i,name in enumerate(self.player.hand.hand):
            cx = rx + i*(self.card_w+gap); cy = self.hand_y
            sel = (i==self.player.selected)
            border = GOLD if sel else BLACK
            pygame.draw.rect(surf, WHITE, (cx,cy,self.card_w,self.card_h), border_radius=8)
            pygame.draw.rect(surf, border,(cx,cy,self.card_w,self.card_h),2, border_radius=8)
            # title + cost
            draw_text(surf, name, (cx+8, cy+6), BLACK)
            cost = CARD_SPECS[name]["cost"]
            coin = pygame.Rect(cx+self.card_w-30, cy+6, 22,22)
            pygame.draw.rect(surf, (245,235,120), coin, border_radius=6)
            draw_text(surf, str(cost), (coin.x+6, coin.y+3), BLACK)
            # art
            art = self.card_art.get(name)
            if art:
                aw,ah = art.get_size()
                pad=8; tw=self.card_w-2*pad; th=self.card_h-34
                scale=min(tw/aw, th/ah)
                img=pygame.transform.smoothscale(art,(int(aw*scale), int(ah*scale)))
                ax = cx + (self.card_w - img.get_width())//2
                ay = cy + 26 + (self.card_h-34 - img.get_height())//2
                surf.blit(img,(ax,ay))
            else:
                ph = pygame.Rect(cx+self.card_w//2-22, cy+self.card_h//2-12, 44, 24)
                pygame.draw.rect(surf, (200,200,210), ph, border_radius=6)
                draw_text(surf, "NO IMG", (ph.x+4, ph.y+4), GREY)

        # enemy elixir (small)
        ex,ey=WIDTH-16-200,16
        pygame.draw.rect(surf, BLACK,(ex-2,ey-2,200+4,12+4),2)
        efill=int(200*(self.enemy.elixir/self.enemy.max_elixir))
        pygame.draw.rect(surf,(180,140,220),(ex,ey,efill,12))
        draw_text(surf,"Enemy Elixir",(ex,ey-18), GREY)

        if self.over:
            overlay=pygame.Surface((WIDTH,HEIGHT), pygame.SRCALPHA)
            overlay.fill((0,0,0,140)); surf.blit(overlay,(0,0))
            t=BFONT.render(self.winner, True, WHITE)
            surf.blit(t,(WIDTH//2-t.get_width()//2, HEIGHT//2-24))
            draw_text(surf,"Press R to continue",(WIDTH//2-80,HEIGHT//2+16), WHITE)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1,pygame.K_2,pygame.K_3,pygame.K_4):
                self.player.selected = event.key - pygame.K_1
        if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
            mx,my = pygame.mouse.get_pos()
            # restrict to player's half
            if mx > WIDTH//2 - 30: return
            idx = self.player.selected
            name = self.player.hand.hand[idx]
            spec = CARD_SPECS[name]
            if self.player.can_play(name):
                res = self.player.try_play(idx, 0 if abs(my-LANE_Y[0])<abs(my-LANE_Y[1]) else 1, self.units, self.unit_sprites)
                if isinstance(res, tuple) and res[0]=="spell":
                    # cast at click
                    if name=="Fireball":
                        enemies = [u for u in self.units if u.side=="enemy"]
                        etowers = [t for t in self.enemy.towers]
                        cast_fireball((mx,my), spec["radius"], spec["damage"], enemies, etowers, self.fx_events)

# ============================ Campaign Scripts ============================
INTRO_SCRIPT = [
    {"bg":"dockyard"},
    {"title":"CAPITAL DEFENSE SYSTEM v1967.2"},
    {"show":{"who":"archivist","side":"left"}},
    {"say":{"name":"Archivist-7","who":"archivist","text":"The year is 1967—equivalent to 2167 after the calendar reset. The cities gleam again, yet the rot remains."}},
    {"say":{"name":"Archivist-7","who":"archivist","text":"The middle class rises. Engineers and clerks turn insurgent. They forgot who built the palaces."}},
    {"show":{"who":"handler","side":"right"}},
    {"say":{"name":"Director Lysandra Vale","who":"handler","text":"Commander Voss, shareholders require stability. Hold the Neon Dockyard. Evacuations begin in five."}},
    {"goto":"start_mission1"}
]

MISSION1_INTRO = [
    {"bg":"dockyard"},
    {"show":{"who":"handler","side":"left"}},
    {"say":{"name":"Lysandra","who":"handler","text":"Objective: protect executive yachts. Deploy defenders on your half only. Keep the media drones offline."}},
]

MISSION1_OUTRO = [
    {"bg":"dockyard"},
    {"show":{"who":"handler","side":"left"}},
    {"say":{"name":"Lysandra","who":"handler","text":"Containment successful. Public narrative: 'Routine safety drill.' Next sector: Factory Spine."}},
    {"show":{"who":"archivist","side":"right"}},
    {"say":{"name":"Archivist-7","who":"archivist","text":"Victory recorded. Trendline: decline persists regardless of localized wins."}},
]

MISSION2_INTRO = [
    {"bg":"factory"},
    {"show":{"who":"handler","side":"left"}},
    {"say":{"name":"Lysandra","who":"handler","text":"Union cells seized the pipeline hub. You are authorized to deploy Shock—pardon, 'Fireball'—clearance assets."}},
]

MISSION2_OUTRO = [
    {"bg":"factory"},
    {"show":{"who":"archivist","side":"left"}},
    {"say":{"name":"Archivist-7","who":"archivist","text":"Another node stabilized. The middle class adapts faster than projections."}},
    {"show":{"who":"handler","side":"right"}},
    {"say":{"name":"Lysandra","who":"handler","text":"They adapt. We capitalize. Prepare for the Orbital Lift next—if you choose to continue this build."}},
]

# ============================ Missions Config ============================
MISSIONS = [
    {
        "name":"Neon Dockyard",
        "bg_key":"dockyard",
        "intro_script": MISSION1_INTRO,
        "outro_script": MISSION1_OUTRO,
        "player_deck":["Knight","Archer","Giant","Rogue"],
        "enemy_deck":["Knight","Archer","Rogue"],
        "player_elixir_rate":1.25,
        "enemy_elixir_rate":1.10,
        "ai_interval":1.15,
        "tower_hp_mult":1.00
    },
    {
        "name":"Factory Spine",
        "bg_key":"factory",
        "intro_script": MISSION2_INTRO,
        "outro_script": MISSION2_OUTRO,
        "player_deck":["Knight","Archer","Giant","Fireball"],   # unlock spell
        "enemy_deck":["Knight","Archer","Rogue","Giant"],
        "player_elixir_rate":1.20,
        "enemy_elixir_rate":1.15,
        "ai_interval":1.00,
        "tower_hp_mult":1.05
    }
]

# ============================ App Orchestrator ============================
class GameApp:
    def __init__(self):
        # assets
        self.bg_map = {}
        for k,v in ASSETS.items():
            if k.startswith("bg."):
                img = safe_load(v)
                if img: self.bg_map[k.split(".",1)[1]] = scale_exact(img, WIDTH, HEIGHT)
        self.card_art = load_card_art()
        self.unit_sprites = load_unit_sprites(self.card_art)  # fallback to card art if unit sprite missing
        self.tower_blue, self.tower_red = load_tower_images()

        # states: "intro", "pre", "battle", "post", "end"
        self.state = "intro"
        self.story = StoryEngine()
        self.cur_mission = 0
        # first intro (Archivist + Lysandra)
        self.story.set_script(INTRO_SCRIPT)
        self.battle = None

    def set_state(self, s): self.state = s

    def begin_mission_intro(self):
        scr = MISSIONS[self.cur_mission]["intro_script"]
        self.story.set_script(scr)
        self.state = "pre"

    def begin_battle(self):
        m = MISSIONS[self.cur_mission]
        bg = self.bg_map.get(m["bg_key"])
        # Use actual tower images: blue for player, red for enemy
        self.battle = Battle(m, bg, self.card_art, self.unit_sprites, self.tower_blue, self.tower_red)
        self.state = "battle"

    def begin_mission_outro(self):
        scr = MISSIONS[self.cur_mission]["outro_script"]
        self.story.set_script(scr)
        self.state = "post"

    def update(self, dt):
        if self.state in ("intro","pre","post"):
            # draw handled in render
            pass
        elif self.state=="battle":
            self.battle.update(dt)
            if self.battle.over:
                # wait for R to continue
                pass
        elif self.state=="end":
            pass

    def render(self, dt):
        if self.state in ("intro","pre","post"):
            self.story.draw(WIN, dt)
            if self.state=="intro":
                # small overlay title
                draw_text(WIN, "Press SPACE to proceed to briefing", (20,20), GREY)
        elif self.state=="battle":
            self.battle.draw(WIN)
        elif self.state=="end":
            WIN.fill((8,8,12))
            t = TITLE.render("Campaign Complete (Demo)", True, WHITE)
            WIN.blit(t, (WIDTH//2 - t.get_width()//2, HEIGHT//2 - 24))
            draw_text(WIN, "ESC to quit, R to replay from Mission 1", (WIDTH//2-140, HEIGHT//2+24), GREY)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            pygame.quit(); sys.exit()

        if self.state in ("intro","pre","post"):
            self.story.handle_event(event)
            # transition: when typing finished AND user presses space again after last entry,
            # StoryEngine will end on "..." — detect end by simple heuristic:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and self.story.done_typing:
                pass
            # Allow explicit transitions when user presses R too (skip)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.story.typing_text = self.story.full_text
                self.story.done_typing = True

            # ENTER to fast-forward
            if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN,):
                self.story.typing_text = self.story.full_text
                self.story.done_typing = True

            # Shortcut N from intro to mission 1
            if event.type == pygame.KEYDOWN and event.key == pygame.K_n and self.story.done_typing and not self.story.menu.active:
                if self.state=="intro": self.begin_mission_intro(); return

        if self.state=="intro":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and self.story.done_typing and not self.story.menu.active:
                self.begin_mission_intro()

        elif self.state=="pre":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and self.story.done_typing and not self.story.menu.active:
                self.begin_battle()

        elif self.state=="battle":
            self.battle.handle_event(event)
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                if self.battle.over:
                    if self.battle.winner=="YOU WIN!":
                        self.begin_mission_outro()
                    else:
                        self.begin_battle()
                else:
                    self.begin_battle()

        elif self.state=="post":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE and self.story.done_typing and not self.story.menu.active:
                # advance to next mission or end
                self.cur_mission += 1
                if self.cur_mission < len(MISSIONS):
                    self.begin_mission_intro()
                else:
                    self.state = "end"

        elif self.state=="end":
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.cur_mission = 0
                self.state = "intro"
                self.story.set_script(INTRO_SCRIPT)

# ============================ Main ============================
def main():
    app = GameApp()
    while True:
        dt = clock.tick(60)/1000.0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()
            app.handle_event(event)

        app.update(dt)
        app.render(dt)
        pygame.display.flip()

if __name__ == "__main__":
    main()
