#!/usr/bin/env python3
import sys
import json
import time
import requests

def get_devtools_targets():
    r = requests.get('http://127.0.0.1:9222/json')
    return r.json()

if __name__ == '__main__':
    targets = get_devtools_targets()
    print(f"Found {len(targets)} targets")
    for t in targets:
        if 'aistudio' in t.get('url', ''):
            print(f"AI Studio Tab: {t.get('title')} ({t.get('id')}) -> {t.get('url')}")
