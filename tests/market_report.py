"""Aggregate saved HTTP responses and fixed visual ratings. No model fitting."""
import csv
import hashlib
import json
from statistics import correlation, mean, median
from pathlib import Path

root = Path("dataset")
ratings = [9,8,9,8,8,6,8,8,8,8,5,8,8,8,9,7,6,6,8,7,8,8,8,6,8,5,7,8,7,9,8,8,8,8,6,9,7,7,8,7,9,8,7,6,7,7,9,7,8,9,8,7,5,8,7,5,8,9,7,8,5,5,9,6,5,7,9,7,7,7,7,6,6,8,8,8,7,6,8,8,7,8,7,8,9,7,9,5,6,8,7,7,8,9,8,9,8,7,7,8]
manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
assert len(manifest) == len(set(row["sha256"] for row in manifest)) == 150
# The fixed visual ratings apply only to this ordered sample.
fingerprint = hashlib.sha256("".join(row["sha256"] for row in manifest[:100]).encode()).hexdigest()
if fingerprint != "46ada2285d7400bf21341b8956e00ced2e6819105ab9cb4cb471bbcb6b74c1fa":
    raise ValueError("New sample requires independent ratings")


challenge_id = hashlib.sha256("".join(row["sha256"] for row in manifest[100:]).encode()).hexdigest()
if challenge_id != "3f7f9b77f4b2cd39ca0215ea7c7bcfaa9a6c4624f26cd03365b3804471c82228":
    raise ValueError("Check visual notes for additional photos")
ratings.extend(row["visual"] for row in manifest[100:])


def ranks(values):
    ordered = sorted(values)
    return [ordered.index(v) + (ordered.count(v) + 1) / 2 for v in values]


rows = []
for i, (entry, visual) in enumerate(zip(manifest, ratings), 1):
    name = f"{i:03}.jpg"
    def get(stage):
        result = json.loads((root / "measurements" / f"{stage}{i:03}.json").read_text(encoding="utf8"))
        assert result["sha256"] == entry["sha256"]
        return result

    assert hashlib.sha256((root / "photos" / name).read_bytes()).hexdigest() == entry["sha256"]
    a, b, c = get("fixed" if i <= 100 else "challenge"), get("v3"), get("back")
    old, new = a["quality_score"], b["quality_score"]
    assert new == c["quality_score"] and new["version"] == 3
    assert a["fill_rate"] == b["fill_rate"] == c["fill_rate"]
    assert a["subject_method"] == b["subject_method"] == c["subject_method"]
    assert old["score"] == new["rule_score"]
    rows.append(dict(file=name, group="review" if i <= 60 else "holdout" if i <= 100 else "challenge",
                     observation=entry.get("note", ""), method=b["subject_method"],
                     width=b["image_width"], height=b["image_height"], visual=visual,
                     before=old["score"], after=new["score"], repeat=c["quality_score"]["score"],
                     before_ms=a["ms"], after_ms=b["ms"], rule_score=new["rule_score"],
                     musiq=b["musiq"], opinion_limit=new["opinion_limit"],
                     scene_loss=round(min(new["rule_score"], new["opinion_limit"] or 10)-new["score"], 1),
                     glare=b["glare_risk"], bars=b["bar_fraction"], edges=b["edge_contacts"],
                     fill_after=round(100*b["fill_rate"], 1), old_penalty=" | ".join(old["penalties"]),
                     new_penalty=" | ".join(new["penalties"]), sha256=entry["sha256"]))
with open("docs/market.csv", "w", encoding="utf-8-sig", newline="") as out:
    writer = csv.DictWriter(out, fieldnames=rows[0], delimiter=";")
    writer.writeheader()
    writer.writerows(rows)

for part in (rows[:100], rows[60:100], rows[100:], rows):
    v = [r["visual"] for r in part]
    print(len(v), "visual pass", sum(x>=6 for x in v), mean(v))
    for k in ("before","after"):
        scores = [r[k] for r in part]
        errors = [abs(x-y) for x,y in zip(scores,v)]
        print(k, "avg MAE rank pass falsePass falseReject", mean(scores), mean(errors),
              round(correlation(ranks(scores), ranks(v)),3), sum(x>=6 for x in scores),
              sum(x>=6>y for x,y in zip(scores,v)), sum(y>=6>x for x,y in zip(scores,v)))
    print("closer/worse", [sum(round(abs(r["after"]-r["visual"])-abs(r["before"]-r["visual"]),1)*s>0 for r in part) for s in (-1,1)])
ms = sorted(r["after_ms"] for r in rows)
print("median p95 max",median(ms),ms[142],ms[-1])
