import asyncio
import websockets
import threading
import json
import time
from flask import Flask, request, jsonify
from flask_cors import CORS

# === FLASK SETUP ===
app = Flask(__name__)
CORS(app)

# === GLOBAL STATE ===
clients = set()
latest_capture = None

# Create one global asyncio loop
loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

# === WEBSOCKET HANDLER ===
async def handler(websocket):
    global latest_capture
    clients.add(websocket)
    try:
        async for message in websocket:
            msg = json.loads(message)
            print("Received from WS:", msg)

            # Handle simulator responses
            if msg.get("type") == "capture_image_response":
                latest_capture = msg
            elif msg.get("type") == "collision":
                print("Collision detected:", msg)
            elif msg.get("type") == "goal_reached":
                print("Goal reached:", msg)
    finally:
        clients.remove(websocket)

# === SEND HELPER ===
def ws_send(data):
    """Send a message to all connected WebSocket clients using global loop"""
    if not clients:
        print("DEBUG: No WebSocket clients connected")
        return False

    message = json.dumps(data)
    print("DEBUG ws_send preparing to send:", message)

    try:
        for ws in list(clients):
            coro = ws.send(message)
            future = asyncio.run_coroutine_threadsafe(coro, loop)
            future.result(timeout=2) # wait, show errors if fail
        print("DEBUG ws_send completed OK")
    except Exception as e:
        import traceback
        print("ERROR in ws_send:", repr(e))
        traceback.print_exc()
        return False

    return True

# === FLASK ROUTES ===
@app.route("/move_rel", methods=["POST"])
def move_rel():
    data = request.get_json(silent=True) or {}
    turn = float(data.get("turn", 0))
    dist = float(data.get("distance", 0))
    print("DEBUG /move_rel called with:", data)

    if not ws_send({"command": "move_relative", "turn": turn, "distance": dist}):
        return jsonify({"error": "No connected simulators or send failed."}), 400

    return jsonify({"status": "relative move sent", "turn": turn, "distance": dist})

@app.route("/goal", methods=["POST"])
def set_goal():
    data = request.get_json(silent=True) or {}
    goal = data.get("goal", {"x": -45, "y": 0, "z": -45})
    print("DEBUG /goal called with:", data)

    if not ws_send({"command": "set_goal", "position": goal}):
        return jsonify({"error": "No connected simulators."}), 400

    return jsonify({"status": "goal set", "goal": goal})

@app.route("/collisions", methods=["GET"])
def get_collisions():
    # Dummy count for now
    return jsonify({"collisions": 0})

@app.route("/capture", methods=["POST"])
def capture():
    global latest_capture
    latest_capture = None

    if not ws_send({"command": "capture_image"}):
        return jsonify({"error": "No connected simulators."}), 400

    # Wait for simulator to respond
    timeout = 5
    start = time.time()
    while latest_capture is None and (time.time() - start < timeout):
        time.sleep(0.1)

    if latest_capture is None:
        return jsonify({"error": "No image received"}), 400

    print("DEBUG /capture received keys:", list(latest_capture.keys()))

    return jsonify({
        "image": latest_capture.get("image"),
        "timestamp": latest_capture.get("timestamp"),
        "position": latest_capture.get("position")
    })

# === THREADS ===
def run_flask():
    app.run(port=5000, use_reloader=False, debug=True)

async def run_websocket():
    async with websockets.serve(handler, "localhost", 8080):
        print("WebSocket server started on ws://localhost:8080")
        await asyncio.Future()  # run forever

if __name__ == "__main__":
    # Start Flask in separate thread
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()

    # Run WebSocket server on main loop
    loop.run_until_complete(run_websocket())