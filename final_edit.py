"""Final edit: filter by date, varied transitions, multiple BGM options."""
import subprocess
import json
import os
import random
import shutil
import re
import sys
from datetime import datetime

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
QUALITY_FILE = os.path.join(VIDEO_DIR, "quality_analysis.json")
BGM_DIR = os.path.join(VIDEO_DIR, "bgm_selection")
TEMP_DIR = os.path.join(VIDEO_DIR, "_temp_final")

# BGM options selected by user
BGM_OPTIONS = {
    "mixkit_493": os.path.join(BGM_DIR, "mixkit_493.mp3"),
    "mixkit_599": os.path.join(BGM_DIR, "mixkit_599.mp3"),
    "fsm_9pur": os.path.join(BGM_DIR, "fsm_9pur.mp3"),
}

CUTOFF_DATE = "2026-01-01"
TARGET_DUR = 60.0
TITLE_DUR = 2.0
CROSSFADE = 0.25

# Varied transitions for visual interest
TRANSITIONS = [
    "fade",
    "fadeblack",
    "wiperight",
    "wipeleft",
    "wipeup",
    "wipedown",
    "smoothleft",
    "smoothright",
    "smoothup",
    "smoothdown",
    "circlecrop",
    "rectcrop",
]

os.makedirs(TEMP_DIR, exist_ok=True)

def run_ffmpeg(cmd, description=""):
    print(f"  {description}...", end=" ", flush=True)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            encoding='utf-8', errors='replace'
        )
    except Exception as e:
        print(f"异常: {e}")
        return False
    if result.returncode != 0:
        err = (result.stderr or "")[-400:]
        print(f"失败")
        for line in err.split('\n')[-3:]:
            if line.strip():
                print(f"    {line.strip()[:200]}")
        return False
    print("OK")
    return True

def get_video_date(path):
    """Get creation_date from video metadata."""
    try:
        result = subprocess.run(
            [FFMPEG, "-i", path],
            capture_output=True, text=True,
            encoding='utf-8', errors='replace'
        )
        stderr = result.stderr or ""
        m = re.search(r'creation_time\s*:\s*(\d{4}-\d{2}-\d{2})', stderr)
        if m:
            return m.group(1)
        # Fallback to file modification time
        return datetime.fromtimestamp(os.path.getmtime(path)).strftime('%Y-%m-%d')
    except:
        return "unknown"

# Load quality analysis
with open(QUALITY_FILE) as f:
    all_videos = json.load(f)

print(f"总视频: {len(all_videos)}")

# Filter by date and score
valid = []
skipped_old = 0
skipped_score = 0

for v in all_videos:
    # Check date
    date = get_video_date(v['path'])
    if date < CUTOFF_DATE:
        skipped_old += 1
        continue
    # Check score
    if v['score'] < 60:
        skipped_score += 1
        continue
    valid.append(v)

print(f"过滤掉 {skipped_old} 个旧视频, {skipped_score} 个低分视频")
print(f"剩余 {len(valid)} 个高质量视频 (>=2026-01-01, score>=60)")

# Separate cameras
action = [v for v in valid if v['folder'] == 'action']
pocket = [v for v in valid if v['folder'] == 'pocket']
print(f"Action: {len(action)}, Pocket: {len(pocket)}")

# Sort by score
action.sort(key=lambda x: x['score'], reverse=True)
pocket.sort(key=lambda x: x['score'], reverse=True)

# Select 25 clips: ~17 pocket + ~8 action
NUM_CLIPS = 25
pocket_picks = min(17, len(pocket))
action_picks = NUM_CLIPS - pocket_picks
action_picks = min(action_picks, len(action))
pocket_picks = NUM_CLIPS - action_picks

selected = []

# Spread pocket picks
step_p = max(1, len(pocket) // pocket_picks)
for i in range(0, len(pocket), step_p):
    if len(selected) < pocket_picks:
        selected.append(pocket[i])

# Spread action picks
step_a = max(1, len(action) // action_picks) if action_picks > 0 else 1
for i in range(0, len(action), step_a):
    if len([s for s in selected if s['folder'] == 'action']) < action_picks:
        selected.append(action[i])

# Shuffle to alternate cameras
random.seed(42)
random.shuffle(selected)

NUM_CLIPS = len(selected)
clip_dur = (TARGET_DUR - TITLE_DUR + NUM_CLIPS * CROSSFADE) / NUM_CLIPS

print(f"\n选出 {NUM_CLIPS} 段, 每段 {clip_dur:.1f}s")
for i, v in enumerate(selected):
    print(f"  {i+1:2d}. [{v['folder']}] {v['name']} score={v['score']:.0f} {v['duration']:.0f}s")

# Step 1: Trim clips
trimmed_clips = []
for i, v in enumerate(selected):
    path = v['path']
    dur = v['duration']
    out_path = os.path.join(TEMP_DIR, f"clip_{i:03d}.mp4")

    if dur > clip_dur + 3:
        start_pct = 0.2 + random.random() * 0.45
        start_time = min(start_pct * dur, dur - clip_dur - 1)
    else:
        start_time = max(0, (dur - clip_dur) / 2)
    start_time = max(0, start_time)

    cmd = [
        FFMPEG, "-y",
        "-ss", str(start_time),
        "-i", path,
        "-t", str(clip_dur + 0.5),
        "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1",
        "-r", "30",
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        "-an",
        out_path
    ]

    if run_ffmpeg(cmd, f"裁剪 {i+1}/{NUM_CLIPS}: {v['name']}"):
        trimmed_clips.append(out_path)

print(f"\n成功裁剪 {len(trimmed_clips)} 段")

if len(trimmed_clips) < 3:
    print("太少片段，退出")
    exit(1)

# Step 2: Create title card
title_path = os.path.join(TEMP_DIR, "title.mp4")
# Use single lavfi with color -> drawtext chained
filter_desc = (
    f"color=c=black:s=1920x1080:d={TITLE_DUR}:r=30,"
    f"drawtext=text='浪 漫 四 川 之 旅':fontcolor=white:fontsize=72:"
    f"x=(w-text_w)/2:y=(h-text_h)/2:fontfile='C\\:/Windows/Fonts/simhei.ttf'"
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
title_ok = run_ffmpeg(cmd, "创建片头")

if not title_ok:
    # Fallback: English title
    filter_desc = f"color=c=black:s=1920x1080:d={TITLE_DUR}:r=30,drawtext=text='Romantic Sichuan':fontcolor=white:fontsize=60:x=(w-text_w)/2:y=(h-text_h)/2"
    cmd[2] = filter_desc
    run_ffmpeg(cmd, "创建片头 (英文)")

# Step 3: Build xfade filter with varied transitions
fps = 30
inputs = ["-i", title_path]
for tc in trimmed_clips:
    inputs.extend(["-i", tc])

filter_parts = []
prev_label = "[0:v]"
NUM_USED = len(trimmed_clips)

for i in range(1, NUM_USED + 1):
    next_label = f"[x{i}]" if i < NUM_USED else "[vout]"
    offset = TITLE_DUR + (i - 1) * clip_dur - i * CROSSFADE

    # Cycle through transitions
    transition = TRANSITIONS[(i - 1) % len(TRANSITIONS)]

    filter_parts.append(
        f"{prev_label}[{i}:v]xfade=transition={transition}:duration={CROSSFADE}:offset={offset:.2f}{next_label}"
    )
    prev_label = next_label

filter_str = ";".join(filter_parts)

# Render base video (no audio)
base_video = os.path.join(TEMP_DIR, "base_video.mp4")
base_cmd = [
    FFMPEG, "-y",
    *inputs,
    "-filter_complex", filter_str,
    "-map", "[vout]",
    "-c:v", "libx264", "-preset", "medium", "-crf", "20",
    "-pix_fmt", "yuv420p",
    "-r", str(fps),
    base_video
]

print(f"\n渲染基础视频 ({NUM_USED + 1} 片段, {len(TRANSITIONS)} 种转场)...")
if not run_ffmpeg(base_cmd, "渲染基础视频"):
    print("基础视频渲染失败！")
    exit(1)

# Step 4: Mix with each BGM to create multiple versions
print("\n合成配乐版本...")
for name, bgm_path in BGM_OPTIONS.items():
    if not os.path.exists(bgm_path):
        print(f"  跳过 {name}: 找不到 {bgm_path}")
        continue

    output = os.path.join(VIDEO_DIR, f"浪漫四川之旅_{name}.mp4")

    # Trim BGM to match video duration + fadeout
    mix_cmd = [
        FFMPEG, "-y",
        "-i", base_video,
        "-i", bgm_path,
        "-filter_complex",
        (
            f"[1:a]atrim=0:{TARGET_DUR + 2},afade=t=out:st={TARGET_DUR - 3}:d=3[bgm];"
            f"[bgm]volume=0.55[outa]"
        ),
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k",
        "-map", "0:v:0",
        "-map", "[outa]",
        "-shortest",
        output
    ]

    if run_ffmpeg(mix_cmd, f"合成 {name}"):
        size_mb = os.path.getsize(output) / 1024 / 1024
        print(f"    ✓ {output} ({size_mb:.1f} MB)")

# Cleanup
shutil.rmtree(TEMP_DIR)

print("\n" + "="*60)
print("全部完成！输出文件：")
for name in BGM_OPTIONS:
    f = os.path.join(VIDEO_DIR, f"浪漫四川之旅_{name}.mp4")
    if os.path.exists(f):
        size_mb = os.path.getsize(f) / 1024 / 1024
        print(f"  {f} ({size_mb:.1f} MB)")
print("="*60)
