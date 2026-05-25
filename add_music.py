"""Generate ambient music and mix with video."""
import subprocess
import os
import sys

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
INPUT_VIDEO = os.path.join(VIDEO_DIR, "浪漫四川之旅.mp4")
OUTPUT_VIDEO = os.path.join(VIDEO_DIR, "浪漫四川之旅_配乐版.mp4")
AUDIO_OUT = os.path.join(VIDEO_DIR, "_bgm.wav")

def run_ffmpeg(cmd, description=""):
    print(f"  {description}...")
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding='utf-8', errors='replace'
        )
    except Exception as e:
        print(f"    异常: {e}")
        return False
    if result.returncode != 0:
        err = (result.stderr or "") + (result.stdout or "")
        for line in err.split('\n')[-8:]:
            if line.strip():
                print(f"    {line.strip()[:200]}")
        return False
    return True

# Get video duration
result = subprocess.run(
    [FFMPEG, "-i", INPUT_VIDEO],
    capture_output=True, text=True, encoding='utf-8', errors='replace'
)
import re
m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", result.stderr or "")
if m:
    h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
    duration = h * 3600 + mi * 60 + s
else:
    duration = 60.0

DUR = duration + 1  # Extra second for fadeout
print(f"视频时长: {duration:.1f}s, 生成 {DUR:.0f}s 背景音乐")

# Generate ambient music using pentatonic scale (Chinese feel)
# Pentatonic: C3(131), D3(147), E3(165), G3(196), A3(220)
# Plus octaves: C4(262), D4(294), E4(330), G4(392), A4(440)

# We'll create layered sine waves with gentle envelopes
# Layer 1: Soft bass drone (low C + G)
# Layer 2: Gentle melodic pad (slowly fading pentatonic notes)
# Layer 3: High shimmer (very soft high octave)

# Approach: Use aeval to generate samples, or use multiple sine sources mixed

# Strategy: create individual note segments and mix them
# Each "note" is a sine wave at a pentatonic frequency with a soft envelope

notes = [
    # (freq, start_time, duration, volume)
    # Bass drone - continuous
    (130.8, 0, DUR, 0.08),    # C3
    (196.0, 0, DUR, 0.06),    # G3

    # Gentle melody - overlapping pentatonic notes
    (261.6, 4, 6, 0.10),     # C4
    (329.6, 8, 6, 0.10),     # E4
    (293.7, 12, 6, 0.09),    # D4
    (392.0, 16, 6, 0.10),    # G4
    (440.0, 20, 6, 0.09),    # A4
    (523.2, 24, 6, 0.08),    # C5
    (440.0, 28, 6, 0.08),    # A4
    (392.0, 32, 6, 0.09),    # G4
    (329.6, 36, 6, 0.09),    # E4
    (293.7, 40, 6, 0.08),    # D4
    (261.6, 44, 6, 0.09),    # C4

    # Second pass - higher register
    (329.6, 6, 5, 0.07),     # E4
    (392.0, 10, 5, 0.07),    # G4
    (440.0, 14, 5, 0.07),    # A4
    (523.2, 18, 5, 0.07),    # C5
    (587.3, 22, 5, 0.06),    # D5
    (523.2, 26, 5, 0.06),    # C5
    (440.0, 30, 5, 0.07),    # A4
    (392.0, 34, 5, 0.07),    # G4
    (329.6, 38, 5, 0.07),    # E4
    (293.7, 42, 5, 0.07),    # D4
    (261.6, 46, 5, 0.07),    # C4

    # High shimmer - very soft
    (523.2, 7, 3, 0.04),     # C5
    (587.3, 15, 3, 0.04),    # D5
    (659.3, 23, 3, 0.04),    # E5
    (784.0, 31, 3, 0.04),    # G5
    (880.0, 39, 3, 0.03),    # A5
]

# Build ffmpeg command to generate all sine waves and mix them
# We'll create each sine wave, apply fade in/out, then amix them together

# Generate each note as a separate audio stream
inputs = []
filter_parts = []
labels = []

for idx, (freq, start, dur, vol) in enumerate(notes):
    label = f"n{idx}"
    # Generate silence before and after the note
    inputs.extend([
        "-f", "lavfi",
        "-i", f"sine=frequency={freq}:duration={dur}:sample_rate=48000"
    ])
    # Apply volume and fades
    fade_in = min(1.5, dur / 3)
    fade_out = min(2.0, dur / 2)
    filter_parts.append(
        f"[{idx}:a]afade=t=in:d={fade_in:.1f},afade=t=out:st={dur - fade_out:.1f}:d={fade_out:.1f},"
        f"volume={vol},adelay={int(start * 1000)}|{int(start * 1000)}[a{idx}]"
    )
    labels.append(f"[a{idx}]")

# Mix all together
num_notes = len(notes)
mix_inputs = "".join(labels)
# Normalize to prevent clipping
filter_parts.append(f"{mix_inputs}amix=inputs={num_notes}:normalize=0,volume=0.7,afade=t=out:st={DUR - 2}:d=2[ambient]")

filter_str = ";".join(filter_parts)

gen_cmd = [
    FFMPEG, "-y",
    *inputs,
    "-filter_complex", filter_str,
    "-map", "[ambient]",
    "-ac", "2",
    "-ar", "48000",
    "-sample_fmt", "s16",
    AUDIO_OUT
]

if not run_ffmpeg(gen_cmd, f"生成背景音乐 ({num_notes} 个音符, {DUR:.0f}s)"):
    print("背景音乐生成失败，尝试简化版...")
    # Fallback: simple drone
    simple_cmd = [
        FFMPEG, "-y",
        "-f", "lavfi",
        "-i", f"sine=frequency=196:duration={DUR}:sample_rate=48000",
        "-f", "lavfi",
        "-i", f"sine=frequency=261.6:duration={DUR}:sample_rate=48000",
        "-filter_complex",
        f"[0:a]volume=0.06[a0];[1:a]volume=0.04,afade=t=in:d=2,afade=t=out:st={DUR-2}:d=2[a1];"
        f"[a0][a1]amix=inputs=2:normalize=0,volume=0.5[out]",
        "-map", "[out]",
        "-ac", "2", "-ar", "48000",
        AUDIO_OUT
    ]
    if not run_ffmpeg(simple_cmd, "简化版背景音"):
        print("背景音乐生成完全失败")
        exit(1)

# Mix audio with video
print("\n合成配乐版视频...")
mix_cmd = [
    FFMPEG, "-y",
    "-i", INPUT_VIDEO,
    "-i", AUDIO_OUT,
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "192k",
    "-map", "0:v:0",
    "-map", "1:a:0",
    "-shortest",
    OUTPUT_VIDEO
]

if run_ffmpeg(mix_cmd, "合成最终视频"):
    os.remove(AUDIO_OUT)
    size_mb = os.path.getsize(OUTPUT_VIDEO) / 1024 / 1024
    print(f"\n✓ 完成! 配乐版: {OUTPUT_VIDEO}")
    print(f"  文件大小: {size_mb:.1f} MB")
else:
    print("合成失败")
