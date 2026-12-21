import numpy as np

def apply_delay(data, delay_ms=200, decay=0.5, rate=44100):
    """Applies a single delay (echo) to the audio data."""
    delay_samples = int(delay_ms * rate / 1000)
    output = np.zeros(len(data) + delay_samples)
    output[:len(data)] = data
    output[delay_samples:] += data * decay
    max_val = np.max(np.abs(output))
    if max_val > 1.0:
        output /= max_val
    return output

def apply_echo(data, delay_ms=150, decay=0.4, repeats=3, rate=44100):
    """Applies multiple echos with feedback."""
    delay_samples = int(delay_ms * rate / 1000)
    output = np.zeros(len(data) + delay_samples * repeats)
    output[:len(data)] = data
    current_decay = decay
    for i in range(1, repeats + 1):
        start = i * delay_samples
        end = start + len(data)
        output[start:end] += data * current_decay
        current_decay *= decay
    max_val = np.max(np.abs(output))
    if max_val > 1.0:
        output /= max_val
    return output

def apply_reverb(data, room_size=0.5, rate=44100):
    """Simple reverb using multiple short delays (comb filters)."""
    delay_times = [int(0.02 * rate), int(0.03 * rate), int(0.04 * rate), int(0.05 * rate)]
    output = np.copy(data)
    for dt in delay_times:
        delayed = np.zeros_like(output)
        delayed[dt:] = output[:-dt] * room_size
        output += delayed
    max_val = np.max(np.abs(output))
    if max_val > 1.0:
        output /= max_val
    return output

def apply_chorus(data, rate=44100, depth=2, freq=1.5):
    """Applies a chorus effect using LFO modulated delay."""
    length = len(data)
    t = np.arange(length) / rate
    lfo = (np.sin(2 * np.pi * freq * t) + 1) / 2 * depth
    output = np.copy(data)
    for i in range(length):
        delay = int(lfo[i] * rate / 1000) + 1
        if i - delay >= 0:
            output[i] = (data[i] + data[i - delay]) / 2
    return output

def apply_distortion(data, gain=2.0):
    """Simple hard-clipping distortion."""
    output = data * gain
    output = np.clip(output, -1.0, 1.0)
    return output

def apply_lowpass(data, alpha=0.3):
    """Simple one-pole low-pass filter."""
    output = np.zeros_like(data)
    y_prev = 0
    for i in range(len(data)):
        output[i] = alpha * data[i] + (1 - alpha) * y_prev
        y_prev = output[i]
    return output

def apply_adsr(data, attack=0.01, decay=0.1, sustain=0.5, release=0.2, rate=44100):
    """Applies an ADSR envelope to the audio data."""
    length = len(data)
    env = np.ones(length)
    
    a_samples = int(attack * rate)
    d_samples = int(decay * rate)
    r_samples = int(release * rate)
    
    # Attack: Linear ramp from 0 to 1
    if a_samples > 0:
        a_samples = min(a_samples, length)
        env[:a_samples] = np.linspace(0, 1, a_samples)
    
    # Decay: Linear ramp from 1 to sustain level
    if d_samples > 0 and a_samples < length:
        d_end = min(a_samples + d_samples, length)
        env[a_samples:d_end] = np.linspace(1, sustain, d_end - a_samples)
        # Sustain: Constant level until the last release part
        env[d_end:] = sustain
    
    # Release: Linear ramp from current level to 0
    if r_samples > 0 and r_samples < length:
        r_start = length - r_samples
        env[r_start:] = np.linspace(env[r_start], 0, r_samples)
    
    return data * env
