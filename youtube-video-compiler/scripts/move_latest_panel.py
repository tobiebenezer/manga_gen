#!/usr/bin/env python3
import sys
import shutil
from pathlib import Path

def main():
    if len(sys.argv) < 2:
        print("Usage: move_latest_panel.py <target_panel_id>")
        sys.exit(1)
    target_id = sys.argv[1]
    downloads = Path.home() / "Downloads"
    dest_dir = Path("/home/sifu/Documents/youtube-scripts/stories/dungeon-short-seller/production/assets/panels")
    
    # Find most recent jpg in Downloads
    jpgs = sorted([p for p in downloads.glob("*.jpg")], key=lambda p: p.stat().st_mtime, reverse=True)
    if not jpgs:
        print("No jpgs in Downloads")
        sys.exit(1)
    
    latest = jpgs[0]
    dest = dest_dir / f"{target_id}.jpg"
    shutil.move(str(latest), str(dest))
    print(f"MOVED {latest.name} -> {dest.name} ({dest.stat().st_size} bytes)")

if __name__ == '__main__':
    main()
