"""Gera os efeitos sonoros do app desktop por síntese (sem assets de terceiros).

Uso: python tools/generate_sounds.py
Saída: src/ui_desktop/assets/sounds/*.wav (16-bit mono, 44.1 kHz). Licença: CC0.
"""
from pathlib import Path
import wave

import numpy as np

SR = 44100
OUT = Path(__file__).resolve().parent.parent / "src" / "ui_desktop" / "assets" / "sounds"
rng = np.random.default_rng(7)


def envelope(n, attack=0.01, release=0.1):
    env = np.ones(n)
    a, r = int(attack * SR), int(release * SR)
    env[:a] = np.linspace(0, 1, a)
    env[-r:] = np.linspace(1, 0, r)
    return env


def lowpass(x, alpha):
    y = np.zeros_like(x)
    for i in range(1, len(x)):
        y[i] = y[i - 1] + alpha * (x[i] - y[i - 1])
    return y


def save(name, x, gain=0.6):
    x = x / (np.max(np.abs(x)) or 1) * gain
    data = (x * 32767).astype(np.int16)
    OUT.mkdir(parents=True, exist_ok=True)
    with wave.open(str(OUT / name), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def whistle():
    t = np.arange(int(0.55 * SR)) / SR
    f = 2900 + 120 * np.sin(2 * np.pi * 32 * t)  # trinado do apito
    phase = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(phase) + 0.25 * np.sin(2 * phase) + 0.05 * rng.standard_normal(len(t))
    return x * envelope(len(t), 0.02, 0.08)


def swish():
    n = int(0.35 * SR)
    noise = rng.standard_normal(n)
    hp = noise - lowpass(noise, 0.15)
    env = np.exp(-np.linspace(0, 6, n)) * envelope(n, 0.005, 0.05)
    return hp * env


def crowd(seconds=2.2):
    n = int(seconds * SR)
    x = lowpass(rng.standard_normal(n), 0.08)
    swell = np.sin(np.linspace(0, np.pi, n)) ** 0.7
    chatter = 1 + 0.3 * np.sin(2 * np.pi * 3.1 * np.arange(n) / SR)
    return x * swell * chatter


def buzzer():
    t = np.arange(int(0.9 * SR)) / SR
    x = np.sign(np.sin(2 * np.pi * 220 * t)) * 0.6 + np.sin(2 * np.pi * 440 * t) * 0.4
    return lowpass(x, 0.3) * envelope(len(t), 0.01, 0.05)


def click():
    n = int(0.04 * SR)
    t = np.arange(n) / SR
    return np.sin(2 * np.pi * 1200 * t) * np.exp(-t * 120)


if __name__ == "__main__":
    save("whistle.wav", whistle(), 0.5)
    save("swish.wav", swish(), 0.55)
    save("crowd.wav", crowd(), 0.45)
    save("buzzer.wav", buzzer(), 0.45)
    save("click.wav", click(), 0.3)
    print("Sons gerados em", OUT)
