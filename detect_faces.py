"""Detect faces in videos to find girlfriend clips vs scenery clips."""
import subprocess
import json
import os
import sys
import numpy as np
import cv2

if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
QUALITY_FILE = os.path.join(VIDEO_DIR, "quality_analysis.json")

# Load quality analysis
with open(QUALITY_FILE) as f:
    all_videos = json.load(f)

# Filter: score >= 60, date >= 2026-01-01 (from previous analysis)
# The 6 old ones are: DJI_0054 through DJI_0058, DJI_0061
old_names = {'DJI_0054.MP4', 'DJI_0055.MP4', 'DJI_0056.MP4', 'DJI_0057.MP4', 'DJI_0058.MP4', 'DJI_0061.MP4'}
valid = [v for v in all_videos if v['score'] >= 60 and v['name'] not in old_names]

print(f"有效视频: {len(valid)}")

# Load OpenCV face detector
face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
profile_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')

def extract_frame(filepath, time_sec):
    """Extract a frame at given time."""
    try:
        cmd = [
            FFMPEG, "-y",
            "-ss", str(time_sec),
            "-i", filepath,
            "-vframes", "1",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", "640x360",
            "-"
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        if result.returncode != 0 or len(result.stdout) < 640 * 360 * 3:
            return None
        return np.frombuffer(result.stdout, dtype=np.uint8).reshape(360, 640, 3)
    except:
        return None

def detect_faces(frame_rgb):
    """Detect faces in frame. Returns (num_faces, largest_face_area_pct)."""
    gray = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2GRAY)

    # Try frontal face first
    faces = face_cascade.detectMultiScale(gray, 1.1, 3, minSize=(40, 40))

    # If no frontal faces, try profile
    if len(faces) == 0:
        faces = profile_cascade.detectMultiScale(gray, 1.1, 3, minSize=(40, 40))

    if len(faces) == 0:
        return 0, 0.0

    # Find largest face
    frame_area = gray.shape[0] * gray.shape[1]
    max_area = max(w * h for (x, y, w, h) in faces)
    area_pct = (max_area / frame_area) * 100

    return len(faces), area_pct

print("\n分析每个视频中的人物...")
print("(检测 25%, 50%, 75% 三个位置的面部)")
print("="*60)

results = []
for idx, v in enumerate(valid):
    path = v['path']
    dur = v['duration']
    name = v['name']

    if dur < 3:
        continue

    # Sample at 30%, 50%, 70%
    positions = [dur * 0.3, dur * 0.5, dur * 0.7]
    all_faces = []
    all_areas = []

    for pos in positions:
        frame = extract_frame(path, pos)
        if frame is not None:
            n, area = detect_faces(frame)
            all_faces.append(n)
            all_areas.append(area)

    if not all_faces:
        continue

    avg_faces = np.mean(all_faces)
    max_faces = max(all_faces)
    avg_area = np.mean(all_areas)

    # Classify
    if max_faces >= 1 and avg_area > 1.5:
        clip_type = "PORTRAIT"  # Has girlfriend
    elif max_faces >= 1 and avg_area > 0.5:
        clip_type = "MAYBE"     # Might have person
    else:
        clip_type = "SCENERY"   # Landscape/scenery

    v['face_count'] = round(avg_faces, 1)
    v['face_area'] = round(avg_area, 1)
    v['clip_type'] = clip_type
    results.append(v)

    icon = {"PORTRAIT": "👩", "MAYBE": "❓", "SCENERY": "🏔️"}[clip_type]
    print(f"  [{idx+1:3d}] {icon} {clip_type:8s} | {name:45s} | faces={avg_faces:.1f} area={avg_area:.1f}% | score={v['score']:.0f}")

# Summary
portraits = [r for r in results if r['clip_type'] == 'PORTRAIT']
maybes = [r for r in results if r['clip_type'] == 'MAYBE']
sceneries = [r for r in results if r['clip_type'] == 'SCENERY']

print(f"\n{'='*60}")
print(f"分析结果:")
print(f"  有女朋友镜头 (PORTRAIT): {len(portraits)} 段")
print(f"  可能有人物 (MAYBE):      {len(maybes)} 段")
print(f"  纯风景镜头 (SCENERY):    {len(sceneries)} 段")

# Save results
out_file = os.path.join(VIDEO_DIR, "face_detection.json")
with open(out_file, 'w') as f:
    json.dump(results, f, ensure_ascii=False, indent=2)
print(f"\n保存到: {out_file}")

# Show top portraits
print(f"\n最佳女朋友镜头 (score排序):")
portraits.sort(key=lambda x: x['score'], reverse=True)
for i, v in enumerate(portraits[:15]):
    print(f"  {i+1:2d}. [{v['folder']}] {v['name']} score={v['score']:.0f} faces={v['face_count']:.1f} area={v['face_area']:.1f}%")
