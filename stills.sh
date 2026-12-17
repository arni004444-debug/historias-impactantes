#!/bin/sh
# usage: stills.sh dir  -> /tmp/st/m_dir.jpg
d=$1; rm -f /tmp/st/${d}_*.jpg
T=$(python3 -c "
import json;t=json.load(open('$d/timeline.json'));print(','.join(f\"{b['s']+(b['speech_end']-b['s'])*0.7:.2f}\" for b in t['beats']))")
python3 engine/render.py $d /tmp/st/$d.mp4 --stills $T >/dev/null 2>&1 || echo FAIL $d
python3 - <<PY
import cv2, glob, re
fs=sorted(glob.glob('/tmp/st/${d}_*.jpg'), key=lambda f: float(re.findall(r'_([\d.]+)\.jpg',f)[0]))
ims=[cv2.resize(cv2.imread(f),(216,384)) for f in fs]
while len(ims)%7: ims.append(ims[0]*0)
cv2.imwrite('/tmp/st/m_${d}.jpg', cv2.vconcat([cv2.hconcat(ims[i:i+7]) for i in range(0,len(ims),7)]))
PY
