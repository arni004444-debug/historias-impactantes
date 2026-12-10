"""Helper to tally votes. Feed it JSON rows from Windsor get_data and the stored comment ids.

usage: python3 engine/votes.py rows.json
rows.json: {"instagram": [{"comment_id":..., "comment_text":..., "comment_like_count":...}],
            "youtube":   [{"comment_text":..., "comment_like_count":...}],
            "tiktok":    [{"comment_text":..., "comment_likes":...}],
            "ig_option_comment_ids": {"A": "...", "B": "..."}}
Rules: Instagram = likes on our own "A"/"B" comments + 1 per viewer comment that says A or B.
YouTube/TikTok = 1 per viewer comment that says A or B (plus its likes).
"""
import json, re, sys

def vote_of(text):
    t = (text or "").strip().upper()
    t = re.sub(r"[^\wÁÉÍÓÚÑ ]", " ", t)
    words = t.split()
    if not words:
        return None
    if words[0] in ("A", "B") and len(words) <= 6:
        return words[0]
    if "OPCION A" in t or "OPCIÓN A" in t or "LA A" in t:
        return "A"
    if "OPCION B" in t or "OPCIÓN B" in t or "LA B" in t:
        return "B"
    return None

def main(path):
    d = json.load(open(path))
    tot = {"A": 0, "B": 0}
    ids = d.get("ig_option_comment_ids", {})
    for r in d.get("instagram", []):
        if r.get("comment_id") in ids.values():
            k = [k for k, v in ids.items() if v == r["comment_id"]][0]
            tot[k] += int(r.get("comment_like_count") or 0)
            continue
        v = vote_of(r.get("comment_text"))
        if v:
            tot[v] += 1 + int(r.get("comment_like_count") or 0)
    for key, likes in (("youtube", "comment_like_count"), ("tiktok", "comment_likes")):
        for r in d.get(key, []):
            v = vote_of(r.get("comment_text"))
            if v:
                tot[v] += 1 + int(r.get(likes) or 0)
    win = "A" if tot["A"] >= tot["B"] else "B"
    print(json.dumps({"totals": tot, "winner": win}))

if __name__ == "__main__":
    main(sys.argv[1])
