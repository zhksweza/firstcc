import subprocess
import json
import os
import random
import shutil
import sys

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
OUTPUT = os.path.join(VIDEO_DIR, "浪漫四川之旅.mp4")
TEMP_DIR = os.path.join(VIDEO_DIR, "_temp_clips")
QUALITY_FILE = os.path.join(VIDEO_DIR, "quality_analysis.json")

os.makedirs(TEMP_DIR, exist_ok=True)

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
        for line in err.split('\n')[-5:]:
            if line.strip():
                print(f"    {line.strip()[:200]}")
        return False
    return True

# Load quality analysis
with open(QUALITY_FILE) as f:
    all_videos = json.load(f)

# Filter: score >= 60
good = [v for v in all_videos if v['score'] >= 60]
print(f"从 {len(all_videos)} 个视频中选出 {len(good)} 个高分片段 (score >= 60)")

# Separate by camera
action = [v for v in good if v['folder'] == 'action']
pocket = [v for v in good if v['folder'] == 'pocket']
print(f"  Action: {len(action)}, Pocket: {len(pocket)}")

# Select strategy: pick top-scored + spread across both cameras
# Sort each by score
action.sort(key=lambda x: x['score'], reverse=True)
pocket.sort(key=lambda x: x['score'], reverse=True)

# Pick: every Nth from pocket (more scenic), plus best action shots for variety
# Target: ~12 pocket + ~8 action = 20 clips for ~2.5s each = 50s + 2s title + transitions ~= 60s
NUM_CLIPS = 22
pocket_picks = min(14, len(pocket))
action_picks = NUM_CLIPS - pocket_picks
action_picks = min(action_picks, len(action))
pocket_picks = NUM_CLIPS - action_picks

selected = []

# Spread pocket picks across top results (not just top N, for diversity)
step_p = len(pocket) // pocket_picks if pocket_picks > 0 else 1
for i in range(0, min(len(pocket), pocket_picks * step_p), max(1, step_p)):
    if len(selected) < pocket_picks:
        selected.append(pocket[i % len(pocket)])
# Fill remaining from pocket top
for v in pocket:
    if len(selected) >= pocket_picks + action_picks:
        break
    if v not in selected:
        selected.append(v)

# Add action clips (diverse spread)
step_a = len(action) // action_picks if action_picks > 0 else 1
for i in range(0, min(len(action), action_picks * step_a), max(1, step_a)):
    if len([s for s in selected if s['folder'] == 'action']) < action_picks:
        if action[i % len(action)] not in selected:
            selected.append(action[i % len(action)])

# Shuffle to alternate between cameras
random.seed(42)
random.shuffle(selected)

NUM_CLIPS = len(selected)
TITLE_DUR = 2.0
TARGET_DUR = 60.0
CROSSFADE = 0.3

# Calculate per-clip duration
total_clip_time = TARGET_DUR - TITLE_DUR + NUM_CLIPS * CROSSFADE
clip_dur = total_clip_time / NUM_CLIPS

print(f"\n最终选出 {NUM_CLIPS} 段:")
for i, v in enumerate(selected):
    print(f"  {i+1:2d}. [{v['folder']}] {v['name']} score={v['score']:.0f} dur={v['duration']:.0f}s sharp={v['sharpness']:.0f} sat={v['saturation']:.0f}")

print(f"\n每段 {clip_dur:.1f}s, 淡入淡出 {CROSSFADE}s")
print(f"预期总时长: {TITLE_DUR + NUM_CLIPS*clip_dur - NUM_CLIPS*CROSSFADE:.1f}s")

# Step 1: Trim each selected clip
trimmed_clips = []
for i, v in enumerate(selected):
    path = v['path']
    dur = v['duration']
    name = v['name']
    out_name = f"clip_{i:03d}.mp4"
    out_path = os.path.join(TEMP_DIR, out_name)

    # Pick good segment: 20%-70% into the clip
    if dur > clip_dur + 3:
        start_pct = 0.2 + random.random() * 0.45
        start_time = min(start_pct * dur, dur - clip_dur - 1)
    else:
        start_time = max(0, (dur - clip_dur) / 2)
    start_time = max(0, start_time)

    # Add slight speed ramp for romantic feel on some clips
    # Use setpts for slow-mo (0.9x) on high-scoring pocket clips
    speed_filter = "setpts=1.0*PTS"
    actual_dur = clip_dur
    if v['score'] >= 73 and v['folder'] == 'pocket' and dur > clip_dur * 1.2:
        speed_filter = "setpts=1.05*PTS"
        actual_dur = clip_dur * 1.05  # Slightly longer to account for slow-down

    cmd = [
        FFMPEG, "-y",
        "-ss", str(start_time),
        "-i", path,
        "-t", str(actual_dur + 0.5),
        "-vf", f"scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1,{speed_filter}",
        "-r", "30",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-an",
        out_path
    ]

    success = run_ffmpeg(cmd, f"裁剪 {i+1}/{NUM_CLIPS}: {name} (score={v['score']:.0f}, 从 {start_time:.1f}s)")
    if success:
        trimmed_clips.append(out_path)
    else:
        print(f"  -> 跳过 {name}")

print(f"\n成功裁剪 {len(trimmed_clips)} 段")

if len(trimmed_clips) < 3:
    print("裁剪成功的片段太少，退出")
    exit(1)

# Step 2: Create title card
title_path = os.path.join(TEMP_DIR, "title.mp4")
fonts_to_try = [
    "C\\:/Windows/Fonts/simhei.ttf",
    "C\\:/Windows/Fonts/msyh.ttc",
    "C\\:/Windows/Fonts/simsun.ttc",
]

title_ok = False
for font in fonts_to_try:
    # Use a single lavfi input with color -> drawtext chained
    # Colon in font path must be escaped as \:
    filter_desc = (
        f"color=c=black:s=1920x1080:d={TITLE_DUR}:r=30,"
        f"drawtext=text='浪 漫 四 川 之 旅':fontcolor=white:fontsize=72:"
        f"x=(w-text_w)/2:y=(h-text_h)/2:fontfile='{font}'"
    )
    cmd = [
        FFMPEG, "-y",
        "-f", "lavfi",
        "-i", filter_desc,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-an",
        title_path
    ]
    if run_ffmpeg(cmd, f"创建片头 ({os.path.basename(font.replace(chr(92)+':', ''))})"):
        title_ok = True
        break

if not title_ok:
    # Fallback: simple text without specifying font
    filter_desc = (
        f"color=c=black:s=1920x1080:d={TITLE_DUR}:r=30,"
        f"drawtext=text='Lang Man Si Chuan':fontcolor=white:fontsize=60:"
        f"x=(w-text_w)/2:y=(h-text_h)/2:fontsize=48"
    )
    cmd = [
        FFMPEG, "-y",
        "-f", "lavfi",
        "-i", filter_desc,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-an",
        title_path
    ]
    run_ffmpeg(cmd, "创建片头 (英文备用)")
    print("  (中文字体加载失败，使用英文标题)")

# Step 3: Build xfade filter chain
fps = 30
inputs = ["-i", title_path]
for tc in trimmed_clips:
    inputs.extend(["-i", tc])

filter_parts = []
prev_label = "[0:v]"
cum_dur = TITLE_DUR

NUM_USED = len(trimmed_clips)

for i in range(1, NUM_USED + 1):
    next_label = f"[x{i}]" if i < NUM_USED else "[vout]"
    # offset_i = T + (i-1)*D - i*fade
    offset = TITLE_DUR + (i - 1) * clip_dur - i * CROSSFADE
    filter_parts.append(
        f"{prev_label}[{i}:v]xfade=transition=fade:duration={CROSSFADE}:offset={offset:.2f}{next_label}"
    )
    prev_label = next_label

filter_str = ";".join(filter_parts)

final_cmd = [
    FFMPEG, "-y",
    *inputs,
    "-filter_complex", filter_str,
    "-map", "[vout]",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-pix_fmt", "yuv420p",
    "-r", str(fps),
    OUTPUT
]

print(f"\n渲染最终成片 ({NUM_USED + 1} 个片段, 淡入淡出串联)...")
success = run_ffmpeg(final_cmd, "渲染中")

if success:
    shutil.rmtree(TEMP_DIR)
    size_mb = os.path.getsize(OUTPUT) / 1024 / 1024
    print(f"\n✓ 完成! 输出: {OUTPUT}")
    print(f"  文件大小: {size_mb:.1f} MB")
    # Get actual duration
    try:
        result = subprocess.run(
            [FFMPEG, "-i", OUTPUT],
            capture_output=True, text=True,
            encoding='utf-8', errors='replace'
        )
        stderr_output = result.stderr or ""
        for line in stderr_output.split('\n'):
            if 'Duration' in line:
                print(f"  时长: {line.split('Duration:')[1].split(',')[0].strip()}")
                break
    except Exception:
        pass
else:
    print("\n✗ 渲染失败，请检查上面的错误信息。")
