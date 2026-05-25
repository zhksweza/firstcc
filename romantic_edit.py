"""Romantic edit: girlfriend + scenery interleaved, fsm_9pur music."""
import subprocess
import json
import os
import random
import shutil
import sys

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
FACE_FILE = os.path.join(VIDEO_DIR, "face_detection.json")
BGM_PATH = os.path.join(VIDEO_DIR, "bgm_selection", "fsm_9pur.mp3")
OUTPUT = os.path.join(VIDEO_DIR, "浪漫四川之旅_最终版.mp4")
TEMP_DIR = os.path.join(VIDEO_DIR, "_temp_romantic")

TARGET_DUR = 60.0
TITLE_DUR = 2.0
CROSSFADE = 0.3

os.makedirs(TEMP_DIR, exist_ok=True)

def run_ffmpeg(cmd, description=""):
    print(f"  {description}...", end=" ", flush=True)
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace')
    except Exception as e:
        print(f"异常: {e}")
        return False
    if result.returncode != 0:
        print("失败")
        err = (result.stderr or "")[-300:]
        for line in err.split('\n')[-3:]:
            if line.strip():
                print(f"    {line.strip()[:200]}")
        return False
    print("OK")
    return True

# Load face detection
with open(FACE_FILE) as f:
    all_videos = json.load(f)

# Separate by type
portraits = [v for v in all_videos if v['clip_type'] == 'PORTRAIT']
maybes = [v for v in all_videos if v['clip_type'] == 'MAYBE']
sceneries = [v for v in all_videos if v['clip_type'] == 'SCENERY']

# Sort by score
portraits.sort(key=lambda x: (x['score'], x['face_area']), reverse=True)
maybes.sort(key=lambda x: x['score'], reverse=True)
sceneries.sort(key=lambda x: x['score'], reverse=True)

print(f"女友镜头: {len(portraits)}, 可能: {len(maybes)}, 风景: {len(sceneries)}")

# Build sequence: S → P → S → P → S → P ...
# ~28 clips total: 14 scenery + 14 portrait
# Give girlfriend clips slightly more time (1.2x)

NUM_SCENERY = 13
NUM_PORTRAIT = 13
GF_BONUS = 1.15  # girlfriend clips are 15% longer

# Pick top scenery and portraits
picked_scenery = sceneries[:NUM_SCENERY]
picked_portrait = portraits[:NUM_PORTRAIT]

# Fill from maybes if needed
if len(picked_portrait) < NUM_PORTRAIT:
    needed = NUM_PORTRAIT - len(picked_portrait)
    picked_portrait.extend(maybes[:needed])

# Calculate durations
# Total = title + sum(scenery_dur) + sum(portrait_dur * bonus) - (N-1) * crossfade
# scenery_dur = S, portrait_dur = S / bonus
# TITLE + NUM_SCENERY*S + NUM_PORTRAIT*S/bonus - (NUM_SCENERY+NUM_PORTRAIT-1)*crossfade = TARGET
N = NUM_SCENERY + NUM_PORTRAIT
clip_dur_base = (TARGET_DUR - TITLE_DUR + (N - 1) * CROSSFADE) / (NUM_SCENERY + NUM_PORTRAIT / GF_BONUS)
scenery_dur = clip_dur_base
portrait_dur = clip_dur_base * GF_BONUS

print(f"\n编排方案: {NUM_SCENERY} 风景 + {NUM_PORTRAIT} 女友 = {N} 段")
print(f"风景每段 {scenery_dur:.1f}s, 女友每段 {portrait_dur:.1f}s (+15%)")
expected = TITLE_DUR + NUM_SCENERY*scenery_dur + NUM_PORTRAIT*portrait_dur - (N-1)*CROSSFADE
print(f"预期时长: {expected:.1f}s")

# Build sequence: start with scenery, alternate
sequence = []
si, pi = 0, 0
for i in range(N):
    if i % 2 == 0 and si < len(picked_scenery):
        seq_dur = scenery_dur
        sequence.append(('SCENERY', picked_scenery[si], seq_dur))
        si += 1
    elif pi < len(picked_portrait):
        seq_dur = portrait_dur
        sequence.append(('PORTRAIT', picked_portrait[pi], seq_dur))
        pi += 1
    elif si < len(picked_scenery):
        seq_dur = scenery_dur
        sequence.append(('SCENERY', picked_scenery[si], seq_dur))
        si += 1
    else:
        seq_dur = portrait_dur
        sequence.append(('PORTRAIT', picked_portrait[pi], seq_dur))
        pi += 1

print(f"\n最终顺序:")
for i, (typ, v, dur) in enumerate(sequence):
    icon = "👩" if typ == "PORTRAIT" else "🏔️"
    print(f"  {i+1:2d}. {icon} [{v['folder']}] {v['name']} score={v['score']:.0f} {dur:.1f}s")

# Step 1: Trim clips
trimmed = []
for i, (typ, v, dur) in enumerate(sequence):
    path = v['path']
    video_dur = v['duration']
    out_path = os.path.join(TEMP_DIR, f"clip_{i:03d}.mp4")

    if video_dur > dur + 3:
        start_pct = 0.2 + random.random() * 0.4
        start_time = min(start_pct * video_dur, video_dur - dur - 1)
    else:
        start_time = max(0, (video_dur - dur) / 2)
    start_time = max(0, start_time)

    # For portraits: try to show face area (if face was found at certain positions)
    # For now just use varied sampling

    cmd = [
        FFMPEG, "-y",
        "-ss", str(start_time),
        "-i", path,
        "-t", str(dur + 0.5),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
        "-r", "30",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-an",
        out_path
    ]

    icon = "👩" if typ == "PORTRAIT" else "🏔️"
    if run_ffmpeg(cmd, f"裁剪 {i+1}/{N} {icon} {v['name']}"):
        trimmed.append(out_path)

N = len(trimmed)
print(f"\n成功裁剪 {N} 段")

# Step 2: Title card
title_path = os.path.join(TEMP_DIR, "title.mp4")
filter_desc = (
    f"color=c=black:s=1920x1080:d={TITLE_DUR}:r=30,"
    f"drawtext=text='四 川':fontcolor=white:fontsize=96:"
    f"x=(w-text_w)/2:y=(h-text_h)/2:fontfile='C\\:/Windows/Fonts/simhei.ttf'"
)
cmd = [
    FFMPEG, "-y", "-f", "lavfi", "-i", filter_desc,
    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
    "-pix_fmt", "yuv420p", "-an", title_path
]
run_ffmpeg(cmd, "创建片头")

# Step 3: Build xfade with romantic transitions
# Use softer, more romantic transitions
romantic_transitions = [
    "fade",
    "fadeblack",
    "smoothleft",
    "smoothright",
    "smoothup",
    "smoothdown",
    "fade",
    "fadeblack",
    "smoothleft",
    "smoothright",
    "fade",
    "fade",
]

fps = 30
inputs = ["-i", title_path]
for tc in trimmed:
    inputs.extend(["-i", tc])

filter_parts = []
prev_label = "[0:v]"

# Recalculate actual durations for offset computation
# We need to use the actual clip durations, not the planned ones
# For simplicity, recalculate based on actual trimmed count
actual_durs = []
for i, (typ, v, dur) in enumerate(sequence[:len(trimmed)]):
    actual_durs.append(dur)

for i in range(1, len(trimmed) + 1):
    next_label = f"[x{i}]" if i < len(trimmed) else "[vout]"
    offset = TITLE_DUR + sum(actual_durs[:i-1]) - i * CROSSFADE
    transition = romantic_transitions[(i - 1) % len(romantic_transitions)]
    filter_parts.append(
        f"{prev_label}[{i}:v]xfade=transition={transition}:duration={CROSSFADE}:offset={offset:.2f}{next_label}"
    )
    prev_label = next_label

filter_str = ";".join(filter_parts)

# Render base video
base_video = os.path.join(TEMP_DIR, "base_video.mp4")
base_cmd = [
    FFMPEG, "-y", *inputs,
    "-filter_complex", filter_str,
    "-map", "[vout]",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-pix_fmt", "yuv420p", "-r", str(fps),
    base_video
]

print(f"\n渲染基础视频 ({len(trimmed)+1} 片段)...")
if not run_ffmpeg(base_cmd, "渲染"):
    print("渲染失败！")
    exit(1)

# Step 4: Mix with BGM
print(f"\n合成配乐 (fsm_9pur)...")
mix_cmd = [
    FFMPEG, "-y",
    "-i", base_video,
    "-i", BGM_PATH,
    "-filter_complex",
    f"[1:a]atrim=0:{TARGET_DUR + 2},afade=t=out:st={TARGET_DUR - 3}:d=3,volume=0.55[outa]",
    "-c:v", "copy",
    "-c:a", "aac", "-b:a", "192k",
    "-map", "0:v:0",
    "-map", "[outa]",
    "-shortest",
    OUTPUT
]

if run_ffmpeg(mix_cmd, "合成最终视频"):
    shutil.rmtree(TEMP_DIR)
    size_mb = os.path.getsize(OUTPUT) / 1024 / 1024
    print(f"\n{'='*60}")
    print(f"✓ 完成! {OUTPUT}")
    print(f"  大小: {size_mb:.1f} MB")
    print(f"  女友镜头: {sum(1 for t,_,_ in sequence if t=='PORTRAIT')} 段")
    print(f"  风景镜头: {sum(1 for t,_,_ in sequence if t=='SCENERY')} 段")
    print(f"  配乐: Serene Groove Vibes Chillhop")
    print(f"{'='*60}")
else:
    print("合成失败")
