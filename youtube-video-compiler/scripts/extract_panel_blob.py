#!/usr/bin/env python3
import sys
import json
import base64
import re
from pathlib import Path

def main():
    if len(sys.argv) < 3:
        print("Usage: extract_panel_blob.py <json_dump_path> <dest_panel_id>")
        sys.exit(1)
    json_path = Path(sys.argv[1])
    target_id = sys.argv[2]
    panel_dir = Path("/home/sifu/Documents/youtube-scripts/stories/dungeon-short-seller/production/assets/panels")
    
    with open(json_path) as f:
        text = f.read()
    
    m = re.findall(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)', text)
    if not m:
        print("Error: No base64 images found")
        sys.exit(1)
    
    # Get the latest image (last in array)
    latest_b64 = m[-1]
    data = base64.b64decode(latest_b64)
    dest = panel_dir / f"{target_id}.jpg"
    with open(dest, "wb") as f:
        f.write(data)
    print(f"SUCCESS: {dest.name} saved ({len(data)} bytes)")

if __name__ == '__main__':
    main()
