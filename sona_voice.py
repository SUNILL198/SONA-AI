"""
Sona voice mode: mic se suno, "Hey Sona" pehchano, jawab bolke sunao.

Setup:
    pip install openai sounddevice soundfile numpy
    sona.py aur sona_voice.py ek hi folder mein rakho.
    python sona_voice.py
"""

import io
import re
import time

import numpy as np
import sounddevice as sd
import soundfile as sf

from sona import ask_sona, client

SAMPLE_RATE = 16000
BLOCK_SECONDS = 0.1
SPEECH_THRESHOLD = 0.015   # Awaaz shuru hui ya nahi (mic ke hisaab se badlo)
SILENCE_SECONDS = 1.0      # Itni chuppi ke baad record band
MAX_SECONDS = 15           # Ek baar mein maximum record
FOLLOW_UP_WINDOW = 8       # Jawab ke baad itne second wake word ke bina sunegi

WAKE_WORDS = ["sona", "सोना", "सोणा", "sonna"]
VOICE = "nova"             # Female awaaz. Aur options: shimmer, alloy, coral


def record_utterance():
    """Bolna shuru hone ka intezaar karo, chuppi tak record karo."""
    block = int(SAMPLE_RATE * BLOCK_SECONDS)
    chunks, started, silent_blocks = [], False, 0
    max_blocks = int(MAX_SECONDS / BLOCK_SECONDS)
    silence_limit = int(SILENCE_SECONDS / BLOCK_SECONDS)

    with sd.InputStream(samplerate=SAMPLE_RATE, channels=1,
                        dtype="float32", blocksize=block) as stream:
        while True:
            data, _ = stream.read(block)
            loud = np.sqrt(np.mean(data ** 2)) > SPEECH_THRESHOLD
            if loud:
                started, silent_blocks = True, 0
            elif started:
                silent_blocks += 1
            if started:
                chunks.append(data)
                if silent_blocks >= silence_limit or len(chunks) >= max_blocks:
                    break
    return np.concatenate(chunks)


def transcribe(audio):
    buf = io.BytesIO()
    sf.write(buf, audio, SAMPLE_RATE, format="WAV")
    buf.seek(0)
    result = client.audio.transcriptions.create(
        model="whisper-1",
        file=("speech.wav", buf),
        prompt="Hey Sona. Hindi, Hinglish ya English.",
    )
    return result.text.strip()


def speak(text):
    response = client.audio.speech.create(
        model="tts-1", voice=VOICE, input=text, response_format="wav"
    )
    audio, rate = sf.read(io.BytesIO(response.content), dtype="float32")
    sd.play(audio, rate)
    sd.wait()


def extract_command(text):
    """Wake word mile to uske baad ka hissa return karo, warna None."""
    lowered = text.lower()
    for word in WAKE_WORDS:
        pos = lowered.find(word)
        if pos != -1:
            rest = text[pos + len(word):]
            return re.sub(r"^[\s,.!?:\-]+", "", rest).strip()
    return None


def main():
    from sona import client as c
    thread = c.beta.threads.create()
    follow_up_until = 0

    print("Sona sun rahi hai. Bolo: 'Hey Sona, ...'  (band karne ke liye Ctrl+C)")
    while True:
        try:
            audio = record_utterance()
            text = transcribe(audio)
            if not text:
                continue
            print("Aapne kaha:", text)

            command = extract_command(text)

            if command is None:
                # Wake word nahi mila. Follow-up window mein ho to chalega.
                if time.time() < follow_up_until:
                    command = text
                else:
                    continue

            if not command:
                speak("Ji, boliye?")
                audio = record_utterance()
                command = transcribe(audio)
                if not command:
                    continue
                print("Aapne kaha:", command)

            reply = ask_sona(thread.id, command)
            print("Sona:", reply)
            speak(reply)
            follow_up_until = time.time() + FOLLOW_UP_WINDOW

        except KeyboardInterrupt:
            print("\nAlvida!")
            break
        except Exception as e:
            print("Error:", e)
            time.sleep(1)


if __name__ == "__main__":
    main()
