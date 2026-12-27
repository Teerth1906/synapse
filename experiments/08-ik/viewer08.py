import base64
import json
import sys
from io import BytesIO
from pathlib import Path

import bench as b
import numpy as np
from fk07 import read
from lab08 import verified
from PIL import Image

out = Path(sys.argv[1])
m = b.model
m.vis.global_.offwidth = 900
m.vis.global_.offheight = 620
c = b.mj.MjvCamera()
b.mj.mjv_defaultCamera(c)
c.elevation = -18
items = []
with b.mj.Renderer(m, 620, 900) as renderer:
    for row in read(out / "Results.csv"):
        q = np.deg2rad(
            [float(row[k + "_deg"]) for k in ["pan", "lift", "elbow", "flex", "roll"]]
        )
        p, pairs, err = verified(q)
        assert not pairs
        # Frame each verified pose from the side.
        c.azimuth = 105 - np.rad2deg(q[0])
        points = np.vstack([b.data.xpos, p * 0.001])
        c.lookat[:] = (points.max(0) + points.min(0)) / 2
        c.distance = max(0.60, np.linalg.norm(np.ptp(points, axis=0)) * 1.55)
        renderer.update_scene(b.data, camera=c)
        buf = BytesIO()
        Image.fromarray(renderer.render()).save(buf, "JPEG", quality=90)
        row["img"] = base64.b64encode(buf.getvalue()).decode()
        items.append(row)
html = """<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Synapse 08 · Verified poses</title><style>
body{font:17px/1.55 system-ui;color:#15374b;max-width:1120px;margin:4% auto;padding:0 4%;background:#f6f9f9}
header,b{color:#00776a;font-weight:750}header{letter-spacing:2px}h1{line-height:1.1;font-size:clamp(28px,4vw,44px);margin:14px 0}
main{display:grid;grid-template-columns:1.6fr 1fr;gap:28px;align-items:center}img{width:100%;border-radius:12px}select,button{font:inherit;padding:9px 13px;border-radius:7px;border:1px solid #bccbd2;color:inherit;background:white}
button{cursor:pointer}nav{margin:25px 0;display:flex;gap:10px;flex-wrap:wrap}article{font-variant-numeric:tabular-nums}strong{font-size:34px}small{color:#4c6976}hr{border:0;border-top:1px solid #d2ddde} @media(max-width:780px){main{display:block}}
</style><header>SYNAPSE &nbsp; / &nbsp; 08</header><h1>Which pose reached the target?</h1>
Each image shows one verified endpoint. The viewpoint adjusts with the arm.
<nav><select aria-label="Target" id="target" onchange="show(this.value)"></select><button onclick="show(15)">Three starts · #1543</button><button onclick="show(20)">Largest error · #2064</button></nav>
<main><img alt="Verified SO-101 pose" id="pose"><article id="info" aria-live="polite"></article></main>
<p><small>World coordinates in millimetres. Jaw fixed at 0°. No contact reported at these endpoints. The search did not test the motion between them.</small></p>
<script>
const rows=DATA,select=document.querySelector('#target')
rows.forEach((r,i)=>select.add(new Option('Target '+r.sample,i)))
function show(i){
select.selectedIndex=Number(i)
const r=rows[i],xyz=s=>['x','y','z'].map(k=>Number(r[s+'_'+k+'_mm']).toFixed(2)).join(', ')
document.querySelector('#pose').src='data:image/jpeg;base64,'+r.img
document.querySelector('#info').innerHTML='<b>Target #'+r.sample+' · Start '+r.selected_start+'</b><br><strong>'+Number(r.error_mm).toFixed(3)+' mm</strong> final error<hr>Neutral error &nbsp; '+Number(r.neutral_error_mm).toFixed(3)+' mm<p><b>Requested XYZ</b><br>'+xyz('target')+'</p><p><b>Verified XYZ</b><br>'+xyz('actual')+'</p><hr>'+['pan','lift','elbow','flex','roll'].map(k=>k+' '+Number(r[k+'_deg']).toFixed(2)+'°').join(' &nbsp; · &nbsp; ')
}
show(15)
</script></html>"""
(out / "Explore.html").write_text(html.replace("DATA", json.dumps(items)))
