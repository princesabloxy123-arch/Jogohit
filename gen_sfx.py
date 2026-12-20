#!/usr/bin/env python3
"""Generate layered tactical shooter WAV sound effects."""
import os
import wave
import numpy as np
from scipy.signal import butter, lfilter

SR = 44100
OUT_DIR = "/workspace/assets/audio"
os.makedirs(OUT_DIR, exist_ok=True)


def save_wav(name: str, data: np.ndarray) -> None:
    peak = np.max(np.abs(data))
    if peak > 0:
        data = data / peak * 0.85
    pcm = np.clip(data * 32767.0, -32768, 32767).astype(np.int16)
    path = os.path.join(OUT_DIR, name)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    print(f"Wrote {path} ({len(pcm)/SR:.2f}s)")


def bandpass(sig: np.ndarray, low: float, high: float, order: int = 3) -> np.ndarray:
    b, a = butter(order, [low / (SR / 2), high / (SR / 2)], btype="band")
    return lfilter(b, a, sig)


def lowpass(sig: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    b, a = butter(order, cutoff / (SR / 2), btype="low")
    return lfilter(b, a, sig)


def highpass(sig: np.ndarray, cutoff: float, order: int = 3) -> np.ndarray:
    b, a = butter(order, cutoff / (SR / 2), btype="high")
    return lfilter(b, a, sig)


def make_gunshot(pitch_mul: float = 1.0, punch: float = 1.0, dur: float = 0.16) -> np.ndarray:
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(int(pitch_mul * 1000))
    # Crisp supersonic muzzle crack (very fast attack, tight decay for 11 RPS clarity)
    crack = rng.uniform(-1, 1, len(t)) * np.exp(-t * 78.0)
    crack = bandpass(crack, 1100 * pitch_mul, 8200 * pitch_mul)
    # Sharp punchy mid-high snap
    snap = highpass(rng.uniform(-1, 1, len(t)), 2400 * pitch_mul) * np.exp(-t * 115.0) * 1.15
    # Heavy chest-thumping sub-bass kick
    freq = 220 * pitch_mul * np.exp(-t * 38.0) + 46 * pitch_mul
    phase = 2 * np.pi * np.cumsum(freq) / SR
    thump = np.sin(phase) * np.exp(-t * 29.0) * 1.55 * punch
    # Low-mid rifle body punch
    boom = lowpass(rng.uniform(-1, 1, len(t)), 520 * pitch_mul) * np.exp(-t * 32.0) * 1.05 * punch
    # Crisp metallic bolt cycle clack
    bolt_t = np.maximum(0.0, t - 0.016)
    bolt = (
        np.sin(2 * np.pi * 2650 * pitch_mul * bolt_t) * np.exp(-bolt_t * 165.0)
        + 0.45 * np.sin(2 * np.pi * 4300 * pitch_mul * bolt_t) * np.exp(-bolt_t * 210.0)
    ) * (t >= 0.016) * 0.34
    # Short urban concrete slapback tail (tight so rapid bursts stay clean)
    tail = bandpass(rng.uniform(-1, 1, len(t)), 320, 2100) * np.exp(-t * 21.0) * 0.42
    sig = np.tanh((crack * 2.1 + snap + thump + boom + bolt + tail) * 1.85)
    return sig


def make_dodge() -> np.ndarray:
    dur = 0.28
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(42)
    noise = rng.uniform(-1, 1, len(t))
    # Cloth/air whoosh sweep
    env = np.sin(np.pi * (t / dur)) ** 1.3 * np.exp(-t * 4.5)
    whoosh = bandpass(noise, 320, 1900) * env * 1.2
    # Subtle boot scuff
    scuff = lowpass(noise, 260) * np.exp(-t * 18.0) * 0.55
    return whoosh + scuff


def make_reload() -> np.ndarray:
    dur = 0.52
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(99)
    sig = np.zeros_like(t)
    # Mag release click at 0.04s
    for start, f1, f2, amp in [
        (0.03, 1800, 950, 0.55),
        (0.22, 1200, 2600, 0.75),  # mag seat
        (0.37, 2900, 1400, 0.85),  # bolt rack
    ]:
        mask = t >= start
        dt = t[mask] - start
        click = (
            np.sin(2 * np.pi * f1 * dt) * np.exp(-dt * 95)
            + 0.6 * np.sin(2 * np.pi * f2 * dt) * np.exp(-dt * 120)
            + 0.35 * highpass(rng.uniform(-1, 1, len(dt)), 1500) * np.exp(-dt * 75)
        )
        sig[mask] += click * amp
    return np.tanh(sig * 1.2)


def make_hit_enemy() -> np.ndarray:
    dur = 0.12
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(7)
    thud = np.sin(2 * np.pi * (240 * np.exp(-t * 30) + 70) * t) * np.exp(-t * 45)
    tick = np.sin(2 * np.pi * 1950 * t) * np.exp(-t * 95) * 0.55
    grit = bandpass(rng.uniform(-1, 1, len(t)), 1200, 4200) * np.exp(-t * 60) * 0.45
    return thud * 0.8 + tick + grit


def make_hit_player() -> np.ndarray:
    dur = 0.24
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    rng = np.random.default_rng(13)
    sub = np.sin(2 * np.pi * (140 * np.exp(-t * 14) + 42) * t) * np.exp(-t * 14)
    crunch = lowpass(rng.uniform(-1, 1, len(t)), 900) * np.exp(-t * 22) * 0.7
    return np.tanh((sub * 1.1 + crunch) * 1.4)


def make_enemy_down() -> np.ndarray:
    dur = 0.30
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = 280 * np.exp(-t * 9.0) + 52
    phase = 2 * np.pi * np.cumsum(freq) / SR
    drop = np.sin(phase) * np.exp(-t * 11.0)
    confirm = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 38.0) * 0.35
    return drop * 0.9 + confirm


def make_player_down() -> np.ndarray:
    dur = 0.75
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    freq = 520 * np.exp(-t * 3.8) + 65
    phase = 2 * np.pi * np.cumsum(freq) / SR
    alarm = (np.sin(phase) + 0.4 * np.sin(phase * 1.5)) * np.exp(-t * 3.2)
    pulse = 0.65 + 0.35 * np.sin(2 * np.pi * 9 * t)
    return np.tanh(alarm * pulse * 1.2)


def make_wave_start() -> np.ndarray:
    dur = 0.85
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    # Industrial brass/synth warning swell
    f1, f2 = 110.0, 164.81
    env = np.minimum(1.0, t / 0.08) * np.exp(-np.maximum(0, t - 0.15) * 3.0)
    horn = (
        np.sin(2 * np.pi * f1 * t) * 0.6
        + np.sin(2 * np.pi * f2 * t) * 0.45
        + np.sin(2 * np.pi * f1 * 2 * t) * 0.25
    ) * env
    beep = np.sin(2 * np.pi * 880 * t) * np.exp(-t * 28.0) * 0.35
    return np.tanh((horn + beep) * 1.3)


def make_wave_clear() -> np.ndarray:
    dur = 0.90
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    sig = np.zeros_like(t)
    notes = [(0.0, 329.63), (0.11, 392.00), (0.22, 493.88), (0.34, 659.25)]
    for start, freq in notes:
        mask = t >= start
        dt = t[mask] - start
        env = np.minimum(1.0, dt / 0.015) * np.exp(-dt * 4.5)
        sig[mask] += (np.sin(2 * np.pi * freq * dt) + 0.3 * np.sin(2 * np.pi * freq * 2 * dt)) * env * 0.4
    return sig


def make_ui_click() -> np.ndarray:
    dur = 0.07
    t = np.linspace(0, dur, int(SR * dur), endpoint=False)
    return (np.sin(2 * np.pi * 1450 * t) * np.exp(-t * 95) + np.sin(2 * np.pi * 720 * t) * np.exp(-t * 70) * 0.5)


if __name__ == "__main__":
    save_wav("gunshot_p1.wav", make_gunshot(1.06, 1.08, 0.14))
    save_wav("gunshot_p2.wav", make_gunshot(1.22, 0.95, 0.13))
    save_wav("gunshot_enemy.wav", make_gunshot(0.84, 1.12, 0.18))
    save_wav("dodge.wav", make_dodge())
    save_wav("reload.wav", make_reload())
    save_wav("hit_enemy.wav", make_hit_enemy())
    save_wav("hit_player.wav", make_hit_player())
    save_wav("enemy_down.wav", make_enemy_down())
    save_wav("player_down.wav", make_player_down())
    save_wav("wave_start.wav", make_wave_start())
    save_wav("wave_clear.wav", make_wave_clear())
    save_wav("ui_click.wav", make_ui_click())
