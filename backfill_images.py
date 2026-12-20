import json
from pipeline import atomic_write_json, DATA_FILE
from og_image import add_images

feed = json.load(open(DATA_FILE, encoding="utf-8"))
todo = [e for e in feed if not e.get("image")]
add_images(todo)
atomic_write_json(DATA_FILE, feed, indent=2, ensure_ascii=False)
print("done")