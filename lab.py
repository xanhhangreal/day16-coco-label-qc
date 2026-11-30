
import csv
import json
import math
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent
MAPPING = {"car": "car", "bus": "large_vehicle", "truck": "large_vehicle"}
TOLERANCE = 1

# Independent, hand-calculated expectations for the six synthetic cases.
CASES = [
    ("single_bus", "bus", 0, [15, 10, 30, 20], ("converted", "large_vehicle", False, (15, 10, 45, 30))),
    ("crowd_bus", "bus", 1, [10, 8, 70, 30], ("review", "", True, (10, 8, 80, 38))),
    ("single_truck", "truck", 0, [10, 10, 25, 15], ("converted", "large_vehicle", False, (10, 10, 35, 25))),
    ("touch_edge", "car", 0, [80, 10, 20, 20], ("converted", "car", False, (80, 10, 100, 30))),
    ("out_of_bounds", "car", 0, [80, 10, 25, 20], ("review", "car", False, (80, 10, 105, 30))),
    ("zero_width", "car", 0, [80, 10, 0, 20], ("blocked", "", False, (80, 10, 80, 30))),
]

def coordinates(box):
    if not isinstance(box, list) or len(box) != 4 or not all(
        isinstance(v, (int, float)) and math.isfinite(v) for v in box
    ):
        return ()
    x, y, w, h = box
    result = (x, y, x + w, y + h)
    return result if all(map(math.isfinite, result)) else ()

def decision(source, crowd, box, width, height, method):
    xyxy = coordinates(box)
    target = MAPPING[source]
    if method == "baseline":
        return ("converted", target, False, xyxy) if xyxy else ("blocked", "", False, ())
    if not xyxy or box[2] <= 0 or box[3] <= 0:
        return "blocked", "", False, xyxy
    if crowd == 1:
        return "review", "", True, xyxy
    if crowd != 0:
        return "review", "", False, xyxy
    x1, y1, x2, y2 = xyxy
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height:
        return "review", target, False, xyxy
    return "converted", target, False, xyxy

def matches(actual, expected):
    return actual[:3] == expected[:3] and len(actual[3]) == len(expected[3]) and all(
        abs(a - b) <= TOLERANCE for a, b in zip(actual[3], expected[3])
    )

def write_csv(path, header, rows):
    with (ROOT / path).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header.split(","))
        writer.writerows(rows)

def run():
    subset = json.loads((ROOT / "data/coco_subset.json").read_text(encoding="utf-8"))
    samples = subset["images"]
    assert len({i["id"] for i in samples}) == len(samples) == 60
    inputs = []
    manifest = []
    for image in samples:
        sample_id = f"coco-{image['id']}"
        manifest.append([sample_id, f"COCO Consortium / Flickr ({image.get('author', 'author unverified')})", image["attribution_url"], "2017 validation",
                         image["id"], "2026-11-30", "https://creativecommons.org/licenses/by/2.0/ | https://cocodataset.org/dataset/termsofuse.htm",
                         "allowed", "lab conversion and overlay", "2026-11-30", "Codex (COCO license metadata)", "yes" if image.get("author") else "review",
                         "bounding box overlay on copy", image["checksum"], "pool", "unknown"])
        for ann in image["annotations"]:
            inputs.append((f"coco-{ann['id']}", sample_id, subset["classes"][str(ann["category_id"])],
                           ann["iscrowd"], ann["bbox"], image["width"], image["height"], "", None))
    real_count = len(inputs)
    for tag, source, crowd, box, expected in CASES:
        sample_id = f"synthetic-{tag}"
        manifest.append([sample_id, "Day16-E synthetic fixture", "", "v1", tag, "2026-11-30",
                         "Lab-generated fixture", "allowed", "lab", "2026-11-30", "Codex", "yes", "synthetic", "", "dev", tag])
        inputs.append((sample_id, sample_id, source, crowd, box, 100, 50, tag, expected))

    rows = []
    summary = {}
    assert len({row[0] for row in inputs}) == len(inputs)
    for method in ("baseline", "proposed"):
        counts = Counter()
        errors = crowd_total = crowd_accepted = passed = 0
        for ann_id, sample_id, source, crowd, box, width, height, tag, expected in inputs:
            result = decision(source, crowd, box, width, height, method)
            status, target, ignore, xyxy = result
            reason = (
                "No usable coordinates" if not xyxy else
                "Class lookup only" if method == "baseline" else
                "Non-positive box size" if status == "blocked" else
                "Crowd region, retain for review" if ignore else
                "Box exceeds image bounds" if status == "review" and target else
                "Unknown crowd flag" if status == "review" else
                "Valid individual vehicle"
            )
            rows.append([ann_id, sample_id, method, source, status, target, str(ignore).lower(), width, height,
                         *(xyxy or ("",)*4), reason, tag])
            if expected is not None:
                passed += matches(result, expected)
                continue
            counts[status] += 1
            crowd_total += crowd == 1
            crowd_accepted += crowd == 1 and status == "converted" and not ignore
            if xyxy:
                x1, y1, x2, y2 = xyxy
                valid = 0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height
                errors += not valid
                if valid:
                    assert all(abs(a-b) <= TOLERANCE for a, b in zip(box, (x1,y1,x2-x1,y2-y1)))
        summary[method] = dict(status={s: counts[s] for s in ("converted","review","blocked")},
                               box_errors=errors, crowd_accepted=crowd_accepted, crowd_total=crowd_total,
                               synthetic_passed=passed, synthetic_total=len(CASES))
    for ann_id, sample_id, source, _, _, width, height, tag, expected in inputs:
        if expected is not None:
            status, target, ignore, xyxy = expected
            rows.append([ann_id, sample_id, "expected", source, status, target, str(ignore).lower(), width, height,
                         *xyxy, "Hand-calculated fixture", tag])

    (ROOT / "evidence").mkdir(exist_ok=True)
    write_csv("data_manifest.csv", "sample_id,source_name,source_url,source_version,source_item_id,access_date,license_ref,rights_status,approved_use,rights_checked_on,rights_checked_by,share_allowed,transformations,checksum,role,group_id", manifest)
    write_csv("evidence/mapping.csv", "source_class,target_class,action,rule,version",
              [[source, target, "converted", "Individual with valid in-frame box", "v1"] for source, target in MAPPING.items()]
              + [[source, "", "review", "Crowd: keep box and ignore. Unknown crowd flag: keep box for review.", "v1"] for source in MAPPING]
              + [[source, target, "review", "Out of frame: retain mapped class and coordinates for review", "v1"] for source, target in MAPPING.items()]
              + [[source, "", "blocked", "Missing, non-finite, or non-positive box", "v1"] for source in MAPPING])
    write_csv("evidence/annotations.csv", "annotation_id,sample_id,method,source_class,status,target_class,ignore,width,height,x1,y1,x2,y2,reason,case_tag", rows)
    report = dict(images=len(samples), annotations=real_count, methods=summary)
    (ROOT / "evidence/results.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    return report

def demo(crowd):
    subset = json.loads((ROOT / "data/coco_subset.json").read_text(encoding="utf-8"))
    for item in subset["images"]:
        for ann in item["annotations"]:
            w, h = item["width"], item["height"]
            if subset["classes"][str(ann["category_id"])] == "bus" and ann["iscrowd"] == crowd:
                if not crowd and decision("bus", 0, ann["bbox"], w, h, "proposed")[0] != "converted":
                    continue
                with Image.open(ROOT / "data/images" / item["file_name"]) as source_image:
                    canvas = Image.new("RGB", (2*w+12, h+88), "#152034")
                    draw = ImageDraw.Draw(canvas)
                    for side, method in enumerate(("baseline", "proposed")):
                        start = side*(w+12)
                        canvas.paste(source_image, (start, 48))
                        status, target, ignore, (x1,y1,x2,y2) = decision("bus", crowd, ann["bbox"], w,h,method)
                        draw.rectangle((start+x1,48+y1,start+x2,48+y2), outline="#ffb347" if ignore else "#55ffd2", width=4)
                        draw.text((start+8, 8), f"{method}  |  source=bus  |  iscrowd={crowd}", fill="white")
                        draw.text((start+8, 25), f"{status}  |  class={target or '-'}  |  ignore={str(ignore).lower()}", fill="white")
                    draw.text((8,h+54), f"COCO image {item['id']} | annotation {ann['id']} | CC BY 2.0 | box overlay", fill="white")
                    draw.text((8,h+69), f"{item.get('author', 'Flickr')} | {item['attribution_url']}", fill="white")
                    return canvas
    raise LookupError("No matching bus annotation")

if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
    for crowd in (0, 1):
        demo(crowd).save(ROOT / f"evidence/bus_iscrowd_{crowd}.png")

