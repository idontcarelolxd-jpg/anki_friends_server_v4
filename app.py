
import os
from flask import Flask, request, jsonify, render_template_string
from time import time
from collections import deque

app = Flask(__name__)

people = {}  # user_id -> {"name": str, "last": float}
events = deque(maxlen=1000)

def now():
    return time()

def fmt_ago(seconds: float) -> str:
    s = int(seconds)
    if s < 60:
        return f"{s}s ago"
    m = s // 60
    if m < 60:
        return f"{m}m ago"
    h = m // 60
    return f"{h}h ago"

@app.after_request
def no_cache(resp):
    resp.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    resp.headers["Pragma"] = "no-cache"
    resp.headers["Expires"] = "0"
    return resp

@app.get("/health")
def health():
    return jsonify({"ok": True})

@app.post("/heartbeat")
def heartbeat():
    data = request.get_json(force=True, silent=True) or {}
    uid = data.get("user_id")
    name = data.get("name", "Anon")
    if not uid:
        return jsonify({"error": "missing user_id"}), 400
    people[uid] = {"name": name, "last": now()}
    return jsonify({"ok": True})

@app.post("/session/start")
def session_start():
    return heartbeat()

@app.post("/event")
def event():
    data = request.get_json(force=True, silent=True) or {}
    uid = data.get("user_id")
    name = data.get("name", "Anon")
    ts = float(data.get("ts", now()))
    ev = {
        "uid": uid or "unknown",
        "name": name,
        "ts": ts,
        "event": data.get("event", "activity"),
        "deck": data.get("deck"),
        "ease": data.get("ease"),
    }
    events.appendleft(ev)
    if uid:
        people[uid] = {"name": name, "last": ts}
    return jsonify({"ok": True})

@app.get("/feed.json")
def feed_json():
    t = now()
    online = []
    for uid, p in list(people.items()):
        dt = t - p["last"]
        if dt < 60:  # online = seen within last 60s
            online.append({"uid": uid, "name": p["name"], "ago": int(dt)})
    return jsonify({"online": online, "events": list(events)})

@app.get("/")
def index():
    # Server-side render + meta refresh every 5s (no JS needed)
    t = now()
    online = []
    for uid, p in list(people.items()):
        dt = t - p["last"]
        if dt < 60*60*12:
            online.append({"name": p["name"], "ago": fmt_ago(dt)})
    tpl = '''
<!doctype html>
<html>
<head>
  <meta charset="utf-8" />
  <title>Friends Activity</title>
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta http-equiv="refresh" content="5" />
  <style>
    body { font-family: system-ui, -apple-system, 'Segoe UI', Roboto, Arial, sans-serif; max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
    h1, h2 { margin: 0.5rem 0; }
    ul { padding-left: 1.2rem; }
    .pill { display:inline-block; padding: 2px 8px; border-radius: 999px; background: #eee; margin-left: 6px; font-size: 12px; }
    .muted { color: #666; }
    .small { font-size: 12px; }
  </style>
</head>
<body>
  <h1>Friends Activity</h1>
  <div class="muted small">auto-refreshing every 5s</div>

  <h2>Online now</h2>
  <ul>
  {% if online %}
    {% for o in online %}
      <li>{{ o.name }} <span class="pill">active {{ o.ago }}</span></li>
    {% endfor %}
  {% else %}
    <li>Nobody online.</li>
  {% endif %}
  </ul>

  <h2>Recent activity</h2>
  <ul>
  {% if events %}
    {% for e in events[:40] %}
      <li><strong>{{ e.name }}</strong> answered a card{% if e.deck %} in <em>{{ e.deck }}</em>{% endif %}{% if e.ease is not none %} (ease={{ e.ease }}){% endif %}</li>
    {% endfor %}
  {% else %}
    <li>No activity yet.</li>
  {% endif %}
  </ul>
</body>
</html>
'''
    return render_template_string(tpl, online=online, events=list(events))

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5001"))
    app.run(host="0.0.0.0", port=port)
