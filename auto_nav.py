import base64, io, time, random, requests
import numpy as np
from PIL import Image

BASE = "http://localhost:5000"

def set_goal_random_corner():
    corner = random.choice(["NE","NW","SE","SW"])
    r = requests.post(f"{BASE}/goal", json={"corner": corner})
    print("Goal set:", r.json())
    return corner

def get_collisions():
    try:
        return requests.get(f"{BASE}/collisions", timeout=2).json().get("count", 0)
    except:
        return 0

def capture_gray():
    r = requests.post(f"{BASE}/capture", timeout=3)
    data = r.json()
    img_b64 = data["image"]
    
    # Remove the Data URL prefix if it exists
    if "data:image/png;base64," in img_b64:
        img_b64 = img_b64.split("data:image/png;base64,")[1]
        
    img = Image.open(io.BytesIO(base64.b64decode(img_b64))).convert("L")
    return np.array(img)

def move_rel(turn_deg, dist):
    requests.post(f"{BASE}/move_rel", json={"turn": float(turn_deg), "distance": float(dist)}, timeout=2)

def stop():
    requests.post(f"{BASE}/stop", timeout=2)

def free_ahead(gray):
    """
    Simple computer vision heuristic:
    - Dark pixels in the middle of the image = obstacles.
    - If there are too many dark pixels, the path is 'blocked' (turn), otherwise it's 'clear'.
    """
    h, w = gray.shape
    cx1, cx2 = int(w*0.45), int(w*0.55)
    top, bot = int(h*0.35), int(h*0.75)
    roi = gray[top:bot, cx1:cx2]
    blocked_ratio = (roi < 100).mean()
    return blocked_ratio < 0.20

def choose_turn(gray):
    """
    Decide whether to turn left or right based on the clearer path.
    """
    h, w = gray.shape
    top, bot = int(h*0.35), int(h*0.75)
    left = gray[top:bot, int(w*0.25):int(w*0.4)]
    right = gray[top:bot, int(w*0.6):int(w*0.75)]
    left_block = (left < 100).mean()
    right_block = (right < 100).mean()
    return -25 if right_block < left_block else 25

def main():
    corner = set_goal_random_corner()
    time.sleep(1)

    base_coll = get_collisions()
    print("Start collisions:", base_coll)

    steps, max_steps = 0, 1200
    try:
        while steps < max_steps:
            steps += 1
            gray = capture_gray()
            if free_ahead(gray):
                move_rel(0, 3.0)
            else:
                turn = choose_turn(gray)
                move_rel(turn, 1.0)

            cur = get_collisions()
            if cur > base_coll:
                base_coll = cur
                print("Collision! count =", cur)
                move_rel(180, 1.0)

            time.sleep(0.05)
        stop()
        print("Done. Total collisions:", get_collisions())
        print("NOTE: goal reached message will appear in the simulator web console.")
    except KeyboardInterrupt:
        stop()

if __name__ == "__main__":
    main()