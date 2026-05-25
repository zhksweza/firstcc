import subprocess
import json
import os
import re

FFMPEG = r"E:\Anaconda\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
VIDEO_DIR = r"E:\desktop\四川"

def get_duration(filepath):
    """Get video duration in seconds using ffmpeg."""
    try:
        cmd = [FFMPEG, "-i", filepath]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        stderr = result.stderr
        # Parse Duration: 00:00:05.12
        m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", stderr)
        if m:
            h, mi, s = int(m.group(1)), int(m.group(2)), float(m.group(3))
            return h * 3600 + mi * 60 + s
        return 0
    except Exception as e:
        print(f"Error: {filepath} - {e}")
        return 0

def main():
    videos = []
    for root, dirs, files in os.walk(VIDEO_DIR):
        for f in files:
            if f.lower().endswith(('.mp4', '.mov', '.avi', '.mkv')):
                videos.append(os.path.join(root, f))

    videos.sort()
    print(f"Total videos: {len(videos)}")
    print()

    total_duration = 0
    video_info = []

    for i, v in enumerate(videos):
        dur = get_duration(v)
        name = os.path.basename(v)
        folder = os.path.basename(os.path.dirname(v))
        video_info.append((v, dur, name, folder))
        total_duration += dur
        if (i + 1) % 20 == 0:
            print(f"  Processed {i+1}/{len(videos)}...")

    # Sort by duration (longest first) to prioritize content-rich clips
    video_info.sort(key=lambda x: x[1], reverse=True)

    print(f"\nTotal footage: {total_duration:.0f}s ({total_duration/60:.1f} min)")
    print(f"\nTop 40 longest clips:")
    for i, (path, dur, name, folder) in enumerate(video_info[:40]):
        print(f"  {i+1}. [{folder}] {name} - {dur:.1f}s")

    # Save for next step
    with open(os.path.join(VIDEO_DIR, "video_info.json"), "w") as fp:
        json.dump([(v, d, n, f) for v, d, n, f in video_info], fp, ensure_ascii=False)

    print(f"\nSaved video_info.json")

if __name__ == "__main__":
    main()
