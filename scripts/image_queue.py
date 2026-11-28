"""Read generation jobs without rewriting prompts or invoking a provider."""
import json
from pathlib import Path


def asset_path(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute():
        raise ValueError(f"Expected a relative asset path: {name!r}")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path == root:
        raise ValueError(f"Path escapes production: {name}")
    return path


def image_queue(production, parts="all"):
    root = production.resolve()
    packs = root / "prompts"
    files = sorted(packs.glob("p*.json")) if parts == "all" else [packs / f"{p}.json" for p in parts.split(",")]
    if not files:
        raise ValueError("No final prompt packs. Run Manhwa Recap Storyboard v3 first.")
    jobs, owners = {}, {}
    for file in files:
        if file.parent.resolve() != packs or not file.is_file():
            raise ValueError(f"Missing or invalid prompt pack: {file.name}")
        for job in json.loads(file.read_text(encoding="utf-8"))["assets"]:
            key = job["asset_id"]
            if not isinstance(key, str) or not key.strip() or not job["prompt"].strip():
                raise ValueError(f"Missing asset ID or prompt in {file.name}")
            output = asset_path(root, job["output"])
            if (key in jobs and jobs[key] != job) or (output in owners and owners[output] != key):
                raise ValueError(f"Conflicting prompt or output for {key}")
            if not isinstance(job["references"], list):
                raise ValueError(f"Expected ordered references for {key}")
            for ref in job["references"]:
                asset_path(root, ref["path"])
                if not ref["role"].strip():
                    raise ValueError(f"Missing reference role for {key}")
            jobs[key] = job
            owners[output] = key

    queue = {"ready": [], "blocked": [], "existing_for_review": []}
    for job in jobs.values():
        output = asset_path(root, job["output"])
        if output.is_file() and output.stat().st_size:
            queue["existing_for_review"].append(job["asset_id"])
            continue
        missing = []
        for ref in job["references"]:
            path = asset_path(root, ref["path"])
            if not path.is_file() or not path.stat().st_size:
                missing.append(ref["path"])
        if missing:
            queue["blocked"].append({"asset_id": job["asset_id"], "missing": missing})
        else:
            queue["ready"].append(job)
    return queue
