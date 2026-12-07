import json
import os
import urllib.parse
import urllib.request

ROOT = r"d:\POD\social-automation"
env = {}
for line in open(r"d:\POD\.env", encoding="utf-8"):
    if "=" in line and not line.strip().startswith("#"):
        k, v = line.strip().split("=", 1)
        env[k.strip()] = v.strip()

key = env["PEXELS_API_KEY"]
existing_vids = {v["id"] for v in json.load(open(os.path.join(ROOT, "content", "video_pool.json"), encoding="utf-8"))}

# Also check any video IDs already used in content_queue.json
for it in json.load(open(os.path.join(ROOT, "content_queue.json"), encoding="utf-8")):
    src = it.get("source") or {}
    if src.get("kind") == "video":
        existing_vids.add(src["id"])

candidates = []
seen = set(existing_vids)

for query in ["german shepherd", "german shepherd dog", "german shepherd puppy"]:
    for page in range(1, 6):
        url = f"https://api.pexels.com/videos/search?query={urllib.parse.quote(query)}&per_page=40&page={page}"
        req = urllib.request.Request(url, headers={"Authorization": key, "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
            vids = data.get("videos", [])
            if not vids:
                break
            for v in vids:
                vid = v["id"]
                if vid in seen:
                    continue
                seen.add(vid)
                page_url = (v.get("url") or "").lower()
                # Prefer videos explicitly mentioning shepherd/dog/puppy in the Pexels slug
                if any(w in page_url for w in ("german-shepherd", "shepherd", "dog", "puppy")):
                    # Pick best mp4 dimensions
                    files = [f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4"]
                    if not files:
                        continue
                    best = max(files, key=lambda f: f.get("height") or 0)
                    candidates.append({
                        "id": vid,
                        "duration": v.get("duration", 10),
                        "page": v.get("url", ""),
                        "photographer": v.get("user", {}).get("name", "Pexels"),
                        "w": best.get("width", 1080),
                        "h": best.get("height", 1920),
                        "is_gsd": "german-shepherd" in page_url or "shepherd" in page_url,
                    })

# Sort so explicit German Shepherd videos come first
candidates.sort(key=lambda x: (not x["is_gsd"], -x["h"]))
out_path = os.path.join(ROOT, "content", "video_pool_batch2.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(candidates, f, indent=1, ensure_ascii=False)

gsd_count = sum(1 for c in candidates if c["is_gsd"])
print(f"Saved {len(candidates)} new candidate videos ({gsd_count} explicitly German Shepherd) to {out_path}")
for c in candidates[:15]:
    print(f"  {c['id']} ({c['w']}x{c['h']}, {c['duration']}s): {c['page']}")
