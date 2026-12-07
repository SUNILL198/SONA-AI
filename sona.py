"""
Sona backend: OpenAI Assistant + function calling.

Setup:
    pip install openai
    export OPENAI_API_KEY="sk-..."
    export SONA_ASSISTANT_ID="asst_..."
    python sona.py
"""

import json
import os
import uuid

from openai import OpenAI

client = OpenAI()
ASSISTANT_ID = os.environ["SONA_ASSISTANT_ID"]

# Alarm, timer, reminder yahan memory mein rakhe hain.
# Asli app mein database ya phone ka scheduler use karo.
ITEMS = {"alarm": {}, "timer": {}, "reminder": {}}


# ---------- Function handlers ----------
# Har handler dict return karta hai. "ok": False ho to Sona sach bolegi
# ki kaam nahi hua. Yahan apna asli device/music code jodo.

def control_device(device, room, action, value=None):
    # TODO: Home Assistant / MQTT / Tuya / apne smart home API ko call karo.
    print(f"[DEVICE] {room} {device} -> {action} {value or ''}")
    return {"ok": True, "device": device, "room": room, "action": action}


def play_music(song=None, artist=None, mood=None, language=None):
    # TODO: Spotify / JioSaavn / YouTube Music API ko call karo.
    print(f"[MUSIC] song={song} artist={artist} mood={mood} lang={language}")
    return {"ok": True, "playing": song or mood or artist or "default"}


def music_control(command, volume=None):
    # TODO: apne music player ko command bhejo.
    print(f"[MUSIC CONTROL] {command} {volume or ''}")
    return {"ok": True, "command": command}


def set_alarm(time, date=None, repeat_days=None, label=None):
    item_id = str(uuid.uuid4())[:8]
    ITEMS["alarm"][item_id] = {"time": time, "date": date,
                               "repeat_days": repeat_days, "label": label}
    return {"ok": True, "id": item_id, "time": time}


def set_timer(duration_seconds, label=None):
    item_id = str(uuid.uuid4())[:8]
    ITEMS["timer"][item_id] = {"seconds": duration_seconds, "label": label}
    return {"ok": True, "id": item_id, "seconds": duration_seconds}


def set_reminder(text, time, date=None, repeat="none"):
    item_id = str(uuid.uuid4())[:8]
    ITEMS["reminder"][item_id] = {"text": text, "time": time,
                                  "date": date, "repeat": repeat}
    return {"ok": True, "id": item_id, "text": text, "time": time}


def cancel_item(item_type, item_id=None):
    store = ITEMS[item_type]
    if not store:
        return {"ok": False, "error": f"Koi {item_type} mila nahi."}
    key = item_id if item_id in store else list(store)[-1]
    store.pop(key)
    return {"ok": True, "cancelled": key}


def get_weather(city, day="today"):
    # TODO: OpenWeatherMap jaisi weather API se asli data lo.
    return {"ok": False, "error": "Weather service abhi connected nahi hai."}


HANDLERS = {
    "control_device": control_device,
    "play_music": play_music,
    "music_control": music_control,
    "set_alarm": set_alarm,
    "set_timer": set_timer,
    "set_reminder": set_reminder,
    "cancel_item": cancel_item,
    "get_weather": get_weather,
}


# ---------- Assistant loop ----------

def ask_sona(thread_id, text):
    client.beta.threads.messages.create(
        thread_id=thread_id, role="user", content=text
    )
    run = client.beta.threads.runs.create_and_poll(
        thread_id=thread_id, assistant_id=ASSISTANT_ID
    )

    while run.status == "requires_action":
        outputs = []
        for call in run.required_action.submit_tool_outputs.tool_calls:
            handler = HANDLERS.get(call.function.name)
            try:
                args = json.loads(call.function.arguments or "{}")
                result = handler(**args) if handler else {
                    "ok": False, "error": "Ye function maujood nahi hai."}
            except Exception as e:
                result = {"ok": False, "error": str(e)}
            outputs.append({
                "tool_call_id": call.id,
                "output": json.dumps(result, ensure_ascii=False),
            })
        run = client.beta.threads.runs.submit_tool_outputs_and_poll(
            thread_id=thread_id, run_id=run.id, tool_outputs=outputs
        )

    if run.status != "completed":
        return "Maaf kijiye, kuch gadbad ho gayi."

    latest = client.beta.threads.messages.list(thread_id=thread_id, limit=1)
    return latest.data[0].content[0].text.value


if __name__ == "__main__":
    thread = client.beta.threads.create()
    print("Sona taiyaar hai. Band karne ke liye 'exit' likho.\n")
    while True:
        user_text = input("Aap: ").strip()
        if user_text.lower() in ("exit", "quit"):
            break
        if user_text:
            print("Sona:", ask_sona(thread.id, user_text), "\n")
