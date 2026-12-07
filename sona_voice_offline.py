"""
Sona voice mode with offline wake word (Porcupine).

Wake word device par hi pehchana jata hai, isliye Whisper tabhi chalta hai
jab "Hey Sona" sun liya jaye. API kharcha kam hota hai.

Setup:
    pip install pvporcupine openai sounddevice soundfile numpy
    1. console.picovoice.ai par free account banao, AccessKey lo.
    2. Wahan "Porcupine" mein custom wake word "Hey Sona" train karo,
       platform apna chuno, aur .ppn file download karo.
    3. export PICOVOICE_ACCESS_KEY="..."
       export SONA_WAKE_PPN="/path/to/Hey-Sona.ppn"
    4. sona.py, sona_voice.py aur ye file ek hi folder mein rakho.
    python sona_voice_offline.py
"""

import os
import struct
import time

import numpy as np
import pvporcupine
import sounddevice as sd

from sona import ask_sona, client
from sona_voice import (
    BLOCK_SECONDS,
    MAX_SECONDS,
    SAMPLE_RATE,
    SILENCE_SECONDS,
    SPEECH_THRESHOLD,
    speak,
    transcribe,
)

FOLLOW_UP_WINDOW = 8   # Jawab ke baad itne second bina wake word ke sunegi
START_TIMEOUT = 8      # Wake word ke baad bolna shuru karne ka intezaar


def wait_for_wake_word(porcupine):
    frame = porcupine.frame_length
    with sd.RawInputStream(samplerate=porcupine.sample_rate, channels=1,
                           dtype="int16", blocksize=frame) as stream:
        while True:
            data, _ = stream.read(frame)
            pcm = struct.unpack_from("h" * frame, data)
            if porcupine.process(pcm) >= 0:
                return


def listen(timeout):
    """Timeout ke andar bolna shuru na ho to None return karo."""
    block = int(SAMPLE_RATE * BLOCK_SECONDS)
    max_blocks = int(MAX_SECONDS / BLOCK_SECONDS)
    silence_limit = int(SILENCE_SECONDS / BLOCK_SECONDS)
    chunks, started, silent_blocks = [], False, 0
    deadline = time.time() + timeout

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="float32", blocksize=block) as stream:
        while True:
            data, _ = stream.read(block)
            loud = np.sqrt(np.mean(data ** 2)) > SPEECH_THRESHOLD
            if loud:
                started, silent_blocks = True, 0
            elif started:
                silent_blocks += 1
            elif time.time() > deadline:
                return None
            if started:
                chunks.append(data)
                if silent_blocks >= silence_limit or len(chunks) >= max_blocks:
                    break
    return np.concatenate(chunks)


def hear(timeout):
    audio = listen(timeout)
    if audio is None:
        return ""
    text = transcribe(audio)
    if text:
        print("Aapne kaha:", text)
    return text


def main():
    porcupine = pvporcupine.create(
        access_key=os.environ["PICOVOICE_ACCESS_KEY"],
        keyword_paths=[os.environ["SONA_WAKE_PPN"]],
    )
    thread = client.beta.threads.create()
    print("Sona sun rahi hai. 'Hey Sona' bolo. (band karne ke liye Ctrl+C)")

    try:
        while True:
            wait_for_wake_word(porcupine)
            speak("Ji, boliye?")
            command = hear(START_TIMEOUT)

            # Jab tak user bolta rahe, bina wake word ke baat chalti rahe.
            while command:
                try:
                    reply = ask_sona(thread.id, command)
                    print("Sona:", reply)
                    speak(reply)
                except Exception as e:
                    print("Error:", e)
                    break
                command = hear(FOLLOW_UP_WINDOW)
    except KeyboardInterrupt:
        print("\nAlvida!")
    finally:
        porcupine.delete()


if __name__ == "__main__":
    main()
