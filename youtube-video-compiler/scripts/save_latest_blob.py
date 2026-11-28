#!/usr/bin/env python3
import sys
import base64
import re
from pathlib import Path

def main():
    if len(sys.argv) < 3:
        print("Usage: save_latest_blob.py <output_json_path> <dest_image_path>")
        sys.exit(1)
    json_path = Path(sys.argv[1])
    dest_path = Path(sys.argv[2])
    with open(json_path) as f:
        text = f.read()
    m = re.search(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)', text)
    if not m:
        print("Error: No base64 data found")
        sys.exit(1)
    data = base64.b64decode(m.group(1))
    with open(dest_path, "wb") as f:
        f.write(data)
    print(f"SAVED {dest_path.name} ({len(data)} bytes)")

if __name__ == '__main__':
    main()
