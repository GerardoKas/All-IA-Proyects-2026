import numpy as np
import wave
import os

def save_wav(filename, data, rate=44100):
    with wave.open(filename, 'w') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((data * 32767).astype(np.int16).tobytes())

def generate_kick(duration=0.1, rate=44100):
    t = np.linspace(0, duration, int(rate * duration))
    freq = np.exp(-t * 50) * 150 + 50
    phase = 2 * np.pi * np.cumsum(freq) / rate
    env = np.exp(-t * 20)
    data = np.sin(phase) * env
    return data

def generate_snare(duration=0.1, rate=44100):
    t = np.linspace(0, duration, int(rate * duration))
    noise = np.random.uniform(-1, 1, len(t))
    env = np.exp(-t * 30)
    freq = np.exp(-t * 20) * 100 + 150
    body = np.sin(2 * np.pi * freq * t) * env * 0.5
    data = (noise * env * 0.5) + body
    return data / np.max(np.abs(data))

def generate_hihat(duration=0.05, rate=44100, open=False):
    if open: duration = 0.2
    t = np.linspace(0, duration, int(rate * duration))
    noise = np.random.uniform(-1, 1, len(t))
    env = np.exp(-t * (10 if open else 50))
    data = noise * env
    return data

def generate_clap(duration=0.15, rate=44100):
    t = np.linspace(0, duration, int(rate * duration))
    noise = np.random.uniform(-1, 1, len(t))
    env = np.exp(-t * 20) * (np.sin(t * 500) > 0)
    data = noise * env
    return data

def generate_tone(freq, duration=0.2, rate=44100, decay=20):
    t = np.linspace(0, duration, int(rate * duration))
    env = np.exp(-t * decay)
    data = np.sin(2 * np.pi * freq * t) * env
    return data

def main():
    if not os.path.exists('sounds'):
        os.makedirs('sounds')
    
    samples = {
        "kick.wav": generate_kick(),
        "snare.wav": generate_snare(),
        "hihat_closed.wav": generate_hihat(open=False),
        "hihat_open.wav": generate_hihat(open=True),
        "clap.wav": generate_clap(),
        "tom_low.wav": generate_tone(100, decay=10),
        "tom_mid.wav": generate_tone(150, decay=15),
        "tom_high.wav": generate_tone(200, decay=20),
        "rimshot.wav": generate_tone(800, duration=0.05, decay=100),
        "cowbell.wav": generate_tone(600, duration=0.15, decay=10) + generate_tone(800, duration=0.15, decay=10),
        "shaker.wav": generate_hihat(duration=0.03, rate=44100) * 0.5,
        "crash.wav": generate_hihat(duration=0.5, open=True) * 0.8
    }

    for name, data in samples.items():
        save_wav(os.path.join('sounds', name), data)
    print("Sounds generated in 'sounds/' directory.")

if __name__ == "__main__":
    main()
