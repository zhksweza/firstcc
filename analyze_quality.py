"""
Analyze video quality by sampling frames and checking:
- Sharpness (Laplacian variance)
- Brightness (mean pixel value)
- Contrast (std deviation)
- Color saturation
- Motion blur (difference between consecutive frames)
"""
import subprocess
import json
import os
import re
import numpy as np
import cv2

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"
INFO_FILE = os.path.join(VIDEO_DIR, "video_info.json")

def extract_frame(filepath, time_sec):
    """Extract a single frame at given time as numpy array."""
    try:
        cmd = [
            FFMPEG, "-y",
            "-ss", str(time_sec),
            "-i", filepath,
            "-vframes", "1",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", "640x360",  # Small for speed
            "-"
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        if result.returncode != 0:
            return None
        raw = result.stdout
        if len(raw) < 640 * 360 * 3:
            return None
        frame = np.frombuffer(raw, dtype=np.uint8).reshape(360, 640, 3)
        return frame
    except:
        return None

def extract_two_frames(filepath, time1, time2):
    """Extract two consecutive frames to check for motion blur / shakiness."""
    try:
        cmd = [
            FFMPEG, "-y",
            "-ss", str(time1),
            "-i", filepath,
            "-vframes", "2",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", "640x360",
            "-"
        ]
        result = subprocess.run(cmd, capture_output=True, timeout=15)
        if result.returncode != 0:
            return None, None
        raw = result.stdout
        size = 640 * 360 * 3
        if len(raw) < size * 2:
            return None, None
        f1 = np.frombuffer(raw[:size], dtype=np.uint8).reshape(360, 640, 3)
        f2 = np.frombuffer(raw[size:size*2], dtype=np.uint8).reshape(360, 640, 3)
        return f1, f2
    except:
        return None, None

def analyze_sharpness(frame_gray):
    """Laplacian variance = sharpness. Higher is sharper."""
    return cv2.Laplacian(frame_gray, cv2.CV_64F).var()

def analyze_brightness(frame_gray):
    """Mean brightness. 80-180 is good. Too dark or too bright is bad."""
    return np.mean(frame_gray)

def analyze_contrast(frame_gray):
    """Standard deviation = contrast."""
    return np.std(frame_gray)

def analyze_color(frame_rgb):
    """Average saturation in HSV space."""
    hsv = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2HSV)
    return np.mean(hsv[:, :, 1])

def analyze_motion(frame1_gray, frame2_gray):
    """Optical flow magnitude between two frames. Low = stable, high = shaky."""
    diff = cv2.absdiff(frame1_gray, frame2_gray)
    return np.mean(diff)

def score_video(metrics):
    """Score a video from 0-100 based on quality metrics."""
    score = 50  # baseline

    # Sharpness: penalize blurry (< 50), reward sharp (> 200)
    if metrics['sharpness'] < 30:
        score -= 30  # Very blurry
    elif metrics['sharpness'] < 80:
        score -= 10  # Somewhat soft
    elif metrics['sharpness'] > 300:
        score += 10  # Very sharp
    elif metrics['sharpness'] > 150:
        score += 5

    # Brightness: penalize extreme dark/bright
    b = metrics['brightness']
    if b < 40:
        score -= 25  # Too dark
    elif b < 70:
        score -= 10  # Somewhat dark
    elif b > 220:
        score -= 20  # Overexposed
    elif b > 190:
        score -= 5   # Very bright
    elif 100 < b < 170:
        score += 5   # Good exposure

    # Contrast: reward high contrast (texture/detail)
    c = metrics['contrast']
    if c < 20:
        score -= 15  # Flat
    elif c > 60:
        score += 8   # Nice contrast
    elif c > 40:
        score += 3

    # Color saturation
    s = metrics['saturation']
    if s < 30:
        score -= 10  # Washed out
    elif s > 80:
        score += 5   # Vibrant

    # Motion: penalize shaky footage
    m = metrics['motion']
    if m > 25:
        score -= 25  # Very shaky
    elif m > 15:
        score -= 10  # Some shake
    elif m < 8:
        score += 5   # Stable

    return max(0, min(100, score))

def main():
    with open(INFO_FILE) as f:
        videos = json.load(f)

    results = []
    total = len(videos)

    for idx, (path, dur, name, folder) in enumerate(videos):
        if dur < 2:
            continue  # Skip very short clips

        print(f"[{idx+1}/{total}] {folder}/{name} ({dur:.0f}s)...", end=" ")

        # Sample frames at 30%, 50%, 70%
        positions = [dur * 0.3, dur * 0.5, dur * 0.7]
        frames = []
        for pos in positions:
            frame = extract_frame(path, pos)
            if frame is not None:
                frames.append(frame)

        if len(frames) < 2:
            print("SKIP (can't extract frames)")
            continue

        # Also get motion sample near middle
        mid = dur * 0.5
        f1, f2 = extract_two_frames(path, mid, mid + 0.5)
        if f1 is None:
            f1, f2 = extract_two_frames(path, mid, mid + 1.0)

        # Analyze each frame and average
        sharpness_vals, brightness_vals, contrast_vals, saturation_vals = [], [], [], []
        for frame in frames:
            gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
            sharpness_vals.append(analyze_sharpness(gray))
            brightness_vals.append(analyze_brightness(gray))
            contrast_vals.append(analyze_contrast(gray))
            saturation_vals.append(analyze_color(frame))

        metrics = {
            'sharpness': np.mean(sharpness_vals),
            'brightness': np.mean(brightness_vals),
            'contrast': np.mean(contrast_vals),
            'saturation': np.mean(saturation_vals),
            'motion': 0,
        }

        if f1 is not None and f2 is not None:
            g1 = cv2.cvtColor(f1, cv2.COLOR_RGB2GRAY)
            g2 = cv2.cvtColor(f2, cv2.COLOR_RGB2GRAY)
            metrics['motion'] = analyze_motion(g1, g2)

        metrics['score'] = score_video(metrics)
        results.append((path, dur, name, folder, metrics))

        status = "GOOD" if metrics['score'] >= 60 else ("OK" if metrics['score'] >= 40 else "POOR")
        print(f"score={metrics['score']:.0f} [{status}] sharp={metrics['sharpness']:.0f} bright={metrics['brightness']:.0f} contrast={metrics['contrast']:.0f} sat={metrics['saturation']:.0f} motion={metrics['motion']:.0f}")

    # Sort by score
    results.sort(key=lambda x: x[4]['score'], reverse=True)

    print("\n" + "="*80)
    print("RECOMMENDED CLIPS (score >= 55)")
    print("="*80)
    good = [r for r in results if r[4]['score'] >= 55]
    for i, (path, dur, name, folder, m) in enumerate(good):
        print(f"  {i+1:2d}. [{folder}] {name} - score:{m['score']:.0f} dur:{dur:.0f}s sharp:{m['sharpness']:.0f} bright:{m['brightness']:.0f} motion:{m['motion']:.0f}")

    print(f"\n  → {len(good)} clips worth using")

    print("\n" + "="*80)
    print("MARGINAL CLIPS (score 35-54, use only if needed)")
    print("="*80)
    marginal = [r for r in results if 35 <= r[4]['score'] < 55]
    for i, (path, dur, name, folder, m) in enumerate(marginal):
        print(f"  {i+1:2d}. [{folder}] {name} - score:{m['score']:.0f} dur:{dur:.0f}s")

    print(f"\n  → {len(marginal)} marginal clips")

    print("\n" + "="*80)
    print("SKIP CLIPS (score < 35)")
    print("="*80)
    bad = [r for r in results if r[4]['score'] < 35]
    for i, (path, dur, name, folder, m) in enumerate(bad):
        reasons = []
        if m['sharpness'] < 50: reasons.append("blurry")
        if m['brightness'] < 50: reasons.append("dark")
        if m['brightness'] > 210: reasons.append("overexposed")
        if m['motion'] > 20: reasons.append("shaky")
        if m['contrast'] < 20: reasons.append("flat")
        if m['saturation'] < 30: reasons.append("washed")
        reason = ", ".join(reasons[:3])
        print(f"  {i+1:2d}. [{folder}] {name} - score:{m['score']:.0f} [{reason}]")

    print(f"\n  → {len(bad)} clips to skip")

    # Save results
    out_file = os.path.join(VIDEO_DIR, "quality_analysis.json")
    save_data = []
    for path, dur, name, folder, m in results:
        save_data.append({
            'path': path, 'duration': dur, 'name': name, 'folder': folder,
            'score': round(m['score'], 1),
            'sharpness': round(m['sharpness'], 1),
            'brightness': round(m['brightness'], 1),
            'contrast': round(m['contrast'], 1),
            'saturation': round(m['saturation'], 1),
            'motion': round(m['motion'], 1),
        })
    with open(out_file, 'w') as f:
        json.dump(save_data, f, ensure_ascii=False, indent=2)
    print(f"\nAnalysis saved to: {out_file}")

if __name__ == "__main__":
    main()
