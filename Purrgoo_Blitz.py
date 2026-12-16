import json, math, random, time, tkinter as tk
from pathlib import Path
from PIL import Image, ImageEnhance, ImageTk

W, H = 1280, 720
ASSETS = Path(__file__).parent / "assets"
HIGHSCORE_FILE = Path(__file__).parent / "diem.json"

def load_high_score():
    try:
        data = json.loads(HIGHSCORE_FILE.read_text(encoding="utf-8"))
        return max(0, int(data.get("high_score", 0)))
    except (OSError, json.JSONDecodeError, AttributeError, TypeError, ValueError):
        return 0

def save_high_score(score):
    try:
        HIGHSCORE_FILE.write_text(json.dumps({"high_score": score}), encoding="utf-8")
    except OSError:
        pass

high_score = load_high_score()

def photo(name, scale=1, size=None):
    img = Image.open(ASSETS / name).convert("RGBA")
    if size:
        img = img.resize((size, size), Image.Resampling.NEAREST)
    elif scale != 1:
        img = img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.Resampling.NEAREST)
    return ImageTk.PhotoImage(img)

def vec(ax, ay, bx, by, speed=1):
    dx, dy = bx - ax, by - ay
    d = math.hypot(dx, dy) or 1
    return dx / d * speed, dy / d * speed

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def overlap(a, b):
    ba, bb = canvas.bbox(a), canvas.bbox(b)
    return bool(ba and bb and not (ba[2] < bb[0] or ba[0] > bb[2] or ba[3] < bb[1] or ba[1] > bb[3]))

root = tk.Tk()
root.title("Purrgoo Blitz")
root.geometry(f"{W}x{H}")
root.resizable(False, False)

canvas = tk.Canvas(root, width=W, height=H, highlightthickness=0)
canvas.pack()

start_img = ImageTk.PhotoImage(Image.open(ASSETS / "bg_start.png").resize((W, H)))
play_img = ImageTk.PhotoImage(ImageEnhance.Brightness(Image.open(ASSETS / "bg_play.png").convert("RGB")).enhance(0.6).resize((W, H)))
game_over_img = photo("game_over.png")
player_bullet_img = photo("player_bullet.png", 0.1)
enemy_bullet_img = photo("Paint Layer 2.PNG")
player_frames = [photo(f"F{i}.PNG", 2) for i in range(1, 6)]
enemy_frames = [photo(f"E{i}.PNG", 1) for i in range(1, 4)]

sheet = Image.open(ASSETS / "asteroid_sheet.png").convert("RGBA")
cell = sheet.width // 4
asteroid_imgs = {
    s: [ImageTk.PhotoImage(sheet.crop((c * cell, r * cell, (c + 1) * cell, (r + 1) * cell)).resize((s, s), Image.Resampling.NEAREST))
        for r in range(4) for c in range(4)]
    for s in (48, 72, 96)
}

canvas.create_image(0, 0, anchor="nw", image=start_img)

state = {}
keys = set()
last_tick = time.monotonic()

def update_hud():
    r = clamp(state["hp"] / 100, 0, 1)
    canvas.coords(state["hp_fill"], 24, 24, 24 + 220 * r, 46)
    canvas.itemconfigure(state["hp_fill"], fill="#30d158" if r > 0.5 else "#ffd60a" if r > 0.25 else "#ff3b30")
    canvas.itemconfigure(state["hp_txt"], text=f"HP: {state['hp']}/100")
    canvas.itemconfigure(state["score_txt"], text=f"SCORE: {state['score']}")
    canvas.itemconfigure(state["high_txt"], text=f"BEST: {state['high_score']}")

def update_high_score():
    global high_score
    if state["score"] > state["high_score"]:
        state["high_score"] = state["score"]
        high_score = state["score"]
        save_high_score(high_score)

def damage(dmg):
    now = time.monotonic()
    if state["over"] or now - state["hit_t"] < 0.6:
        return
    state["hit_t"] = now
    state["hp"] = max(0, state["hp"] - dmg)
    update_hud()
    if state["hp"] == 0:
        state["over"] = state["playing"] = state["paused"] = False
        state["over"] = True
        update_high_score()
        update_hud()
        canvas.create_image(W / 2, H / 2 - 120, image=game_over_img)
        canvas.create_text(W / 2, H / 2 + 125,
                           text=f"SCORE: {state['score']}  |  BEST: {state['high_score']}\nNhấn SPACE để chơi lại",
                           fill="white", font=("Arial", 22, "bold"), justify="center")

def make_enemy(i):
    x, y = 220 + i * 210, -60 - random.randint(0, 180)
    return {
        "id": canvas.create_image(x, y, image=enemy_frames[0]),
        "x": x, "y": y,
        "vx": random.choice((-1, 1)) * random.uniform(1, 2),
        "vy": random.uniform(1.2, 2),
        "target": random.randint(110, 230), "arrived": False, "hp": 30,
    }

def respawn_enemy(e, batch):
    if not state["playing"] or state["over"] or batch is not state["enemies"]:
        return
    e.update(x=random.randint(80, W - 80), y=-60, target=random.randint(110, 230),
             arrived=False, hp=30, vx=random.choice((-1, 1)) * random.uniform(1, 2), vy=random.uniform(1.2, 2))
    canvas.coords(e["id"], e["x"], e["y"])
    canvas.itemconfigure(e["id"], state="normal")

def spawn_asteroid():
    size = random.choice((48, 72, 96))
    half = size / 2
    edge = random.choice(("top", "right", "bottom", "left"))
    pos = {
        "top": (random.randint(int(half), int(W - half)), -half),
        "right": (W + half, random.randint(int(half), int(H - half))),
        "bottom": (random.randint(int(half), W - int(half)), H + half),
        "left": (-half, random.randint(int(half), int(H - half))),
    }
    x, y = pos[edge]
    vx, vy = vec(x, y, random.randint(W // 4, 3 * W // 4), random.randint(H // 4, 3 * H // 4), random.uniform(0.7, 1.5))
    state["asteroids"].append({
        "id": canvas.create_image(x, y, image=random.choice(asteroid_imgs[size])),
        "x": x, "y": y, "vx": vx, "vy": vy, "half": half,
    })

def countdown(n):
    if state["over"]:
        return
    if n:
        canvas.itemconfigure(state["cd"], text=str(n))
        root.after(800, lambda: countdown(n - 1))
    else:
        canvas.itemconfigure(state["cd"], text="GO!")
        root.after(500, lambda: (canvas.delete(state["cd"]), state.update(playing=True, cd=None)))

def start_game():
    canvas.delete("all")
    canvas.create_image(0, 0, anchor="nw", image=play_img)
    now = time.monotonic()
    enemies = [make_enemy(i) for i in range(5)]
    state.clear()
    state.update({
        "playing": False, "paused": False, "over": False, "pause_t": 0.0,
        "score": 0, "high_score": high_score, "hp": 100, "hit_t": 0.0,
        "px": W / 2, "py": 620, "p_frame": 0, "e_frame": 0,
        "shot_t": now, "eshot_t": now, "ast_t": now,
        "bullets": [], "ebullets": [], "asteroids": [], "enemies": enemies,
        "player": canvas.create_image(W / 2, 620, image=player_frames[0]),
        "score_txt": canvas.create_text(W - 20, 24, anchor="e", text="SCORE: 0", fill="white", font=("Arial", 15, "bold")),
        "high_txt": canvas.create_text(W - 20, 48, anchor="e", text=f"BEST: {high_score}", fill="#ffd60a", font=("Arial", 15, "bold")),
        "hp_fill": (canvas.create_rectangle(24, 24, 244, 46, fill="#2c2c2e", outline="white", width=2),
                    canvas.create_rectangle(24, 24, 244, 46, fill="#30d158", outline=""))[1],
        "hp_txt": canvas.create_text(254, 35, anchor="w", text="HP: 100/100", fill="white", font=("Arial", 15, "bold")),
        "cd": canvas.create_text(W / 2, H / 2, text="", fill="white", font=("Arial", 72, "bold")),
        "pause_txt": None,
    })
    update_hud()
    countdown(3)

def update():
    global last_tick
    now = time.monotonic()
    dt = min(now - last_tick, 0.05)
    last_tick = now

    if not state.get("playing") or state.get("paused"):
        root.after(20, update)
        return

    # Player
    dx = int("right" in keys or "d" in keys) - int("left" in keys or "a" in keys)
    dy = int("down" in keys or "s" in keys) - int("up" in keys or "w" in keys)
    if dx or dy:
        vx, vy = vec(0, 0, dx, dy, 10)
        state["px"] = clamp(state["px"] + vx, 30, W - 30)
        state["py"] = clamp(state["py"] + vy, 30, H - 30)
    state["p_frame"] = (state["p_frame"] + 1) % len(player_frames)
    canvas.coords(state["player"], state["px"], state["py"])
    canvas.itemconfigure(state["player"], image=player_frames[state["p_frame"]])

    if now - state["shot_t"] > 0.2:
        state["bullets"].append(canvas.create_image(state["px"], state["py"] - 25, image=player_bullet_img))
        state["shot_t"] = now

    # Enemies
    state["e_frame"] = (state["e_frame"] + 1) % len(enemy_frames)
    for e in state["enemies"]:
        if e["hp"] <= 0:
            continue
        e["x"] = clamp(e["x"] + e["vx"] * dt * 30, 40, W - 40)
        e["y"] += e["vy"] * dt * 30
        if not e["arrived"] and e["y"] >= e["target"]:
            e["vy"] = random.choice((-1, 1)) * random.uniform(0.5, 1)
            e["arrived"] = True
        elif e["arrived"]:
            if e["y"] < 80 or e["y"] > 300:
                e["vy"] *= -1
            e["y"] = clamp(e["y"], 80, 300)
        if e["x"] <= 40 or e["x"] >= W - 40:
            e["vx"] *= -1
        canvas.coords(e["id"], e["x"], e["y"])
        canvas.itemconfigure(e["id"], image=enemy_frames[state["e_frame"]])
        if overlap(state["player"], e["id"]):
            damage(15)

    if now - state["eshot_t"] > 2.2:
        for e in state["enemies"]:
            if e["hp"] > 0:
                vx, vy = vec(e["x"], e["y"], state["px"], state["py"], 4.5)
                state["ebullets"].append({"id": canvas.create_image(e["x"], e["y"] + 20, image=enemy_bullet_img), "vx": vx, "vy": vy})
        state["eshot_t"] = now

    if now - state["ast_t"] > 1.4:
        spawn_asteroid()
        state["ast_t"] = now

    # Player bullets
    for b in state["bullets"][:]:
        canvas.move(b, 0, -10)
        box = canvas.bbox(b)
        if not box or box[3] < 0:
            canvas.delete(b)
            state["bullets"].remove(b)
            continue
        hit = False
        for e in state["enemies"]:
            if e["hp"] > 0 and overlap(b, e["id"]):
                canvas.delete(b)
                state["bullets"].remove(b)
                e["hp"] -= 10
                if e["hp"] <= 0:
                    state["score"] += 100
                    update_high_score()
                    canvas.itemconfigure(e["id"], state="hidden")
                    batch = state["enemies"]
                    root.after(700, lambda item=e, grp=batch: respawn_enemy(item, grp))
                update_hud()
                hit = True
                break
        if not hit:
            for a in state["asteroids"][:]:
                if overlap(b, a["id"]):
                    if b in state["bullets"]:
                        canvas.delete(b)
                        state["bullets"].remove(b)
                    canvas.delete(a["id"])
                    state["asteroids"].remove(a)
                    state["score"] += 25
                    update_high_score()
                    if random.random() < 0.15:
                        state["hp"] = clamp(state["hp"] + random.randint(5, 15), 0, 100)
                    update_hud()
                    break

    # Enemy bullets & asteroids
    for eb in state["ebullets"][:]:
        canvas.move(eb["id"], eb["vx"], eb["vy"])
        c = canvas.coords(eb["id"])
        if not c or not (0 < c[0] < W and 0 < c[1] < H):
            canvas.delete(eb["id"])
            state["ebullets"].remove(eb)
        elif overlap(eb["id"], state["player"]):
            canvas.delete(eb["id"])
            state["ebullets"].remove(eb)
            damage(12)

    for a in state["asteroids"][:]:
        canvas.move(a["id"], a["vx"], a["vy"])
        c = canvas.coords(a["id"])
        h = a["half"]
        if not c or c[0] + h < 0 or c[0] - h > W or c[1] + h < 0 or c[1] - h > H:
            canvas.delete(a["id"])
            state["asteroids"].remove(a)
        elif overlap(a["id"], state["player"]):
            canvas.delete(a["id"])
            state["asteroids"].remove(a)
            damage(10)

    root.after(20, update)

def on_key_down(event):
    k = event.keysym.lower()
    keys.add(k)
    if k == "space" and state.get("over"):
        start_game()
    elif k == "escape" and state.get("playing"):
        if not state["paused"]:
            state["paused"] = True
            state["pause_t"] = time.monotonic()
            state["pause_txt"] = canvas.create_text(W / 2, H / 2, text="PAUSED\nESC để tiếp tục",
                                                     fill="white", font=("Arial", 36, "bold"), justify="center")
        else:
            delta = time.monotonic() - state["pause_t"]
            for key_name in ("shot_t", "eshot_t", "ast_t", "hit_t"):
                if state.get(key_name):
                    state[key_name] += delta
            state["paused"] = False
            if state["pause_txt"]:
                canvas.delete(state["pause_txt"])
                state["pause_txt"] = None

root.bind("<KeyPress>", on_key_down)
root.bind("<KeyRelease>", lambda e: keys.discard(e.keysym.lower()))
canvas.bind("<Button-1>", lambda e: start_game() if not state.get("playing") and not state.get("over") and state.get("cd") is None else None)
root.after(20, update)
root.mainloop()