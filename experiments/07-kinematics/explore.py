"""Build a self-contained explorer using recorded samples and the fixed chain."""

import json
import sys
from pathlib import Path

import numpy as np
from lab07 import fk, names, read

out = Path(sys.argv[1])
samples = []
for row in read(out / "Workspace.csv"):
    angles = [float(row[n + "_deg"]) for n in names]
    points = []
    fk(np.deg2rad(angles), points)
    samples.append(
        [
            np.round(points, 3).tolist(),
            np.round(angles, 2).tolist(),
            int(row["contacts"]),
        ]
    )
page = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Synapse 07 · Explore the workspace</title>
<style>
body{max-width:1100px;margin:3% auto;padding:0 4%;font:16px/1.5 system-ui;background:#f5f8f8;color:#19364d}
h1{font-size:clamp(26px,4vw,44px);letter-spacing:-1px;margin:4px 0}b{color:#006960}header{letter-spacing:2px;font-weight:750;color:#00796e}
button,input{padding:9px 12px;font:inherit;border-radius:7px;border:1px solid #b8c9cb;color:inherit;background:white}button{cursor:pointer}button:hover{background:#e3f6f3}
nav{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin:18px 0}
main{display:grid;grid-template-columns:1fr 1fr;gap:12px}
canvas{width:100%;background:white;border-radius:12px;cursor:crosshair}
section{padding:16px;background:#14344a;color:white;border-radius:10px;margin-top:12px;font-variant-numeric:tabular-nums}
small{display:block;font-size:15px;margin-top:9px} @media(max-width:650px){main{grid-template-columns:1fr}}
</style>
<header>SYNAPSE &nbsp; / &nbsp; 07</header><h1>Explore the SO-101 workspace</h1>
Click a point in either view to see the same pose in both. The line joins the projected joint origins to the tool.
<nav><button onclick="pick(2865)">Farthest reach</button><button onclick="pick(467)">Folded arm</button>
<label>Sample <input id="num" type="number" min="1" max="3000" value="2865" onchange="pick(Number(this.value))"></label>
<label><input id="hide" type="checkbox" onchange="pick(this.checked && data[current-1][2]?2865:current)"> Hide contact poses</label></nav>
<p><b>● No reported contact</b> &nbsp; <strong style="color:#b94a16">● Reported contact</strong> &nbsp; <strong style="color:#7339be">● Selected tool</strong></p>
<main><canvas width="1100" height="1180" aria-label="Top XY projection"></canvas><canvas width="1100" height="1180" aria-label="Side XZ projection"></canvas></main>
<section aria-live="polite" id="readout"></section>
<p>Static configurations only. A line between joint origins shows the chain, without link thickness or collision volumes. No path has been tested.</p>
<script>
const data=DATA, panels=[...document.querySelectorAll('canvas')],check=document.querySelector('#hide')
let current=2865
function project(p,i){return [p[0]+460,(i===1?550:675)-p[i]]}
function pick(n){
 if(!Number.isInteger(n)||n<1||n>3000)n=current
 current=n;document.querySelector('#num').value=n
 let [chain,q,count]=data[n-1],p=chain.at(-1)
 if(count)check.checked=false
 document.querySelector('#readout').innerHTML='<strong>#'+n+' &nbsp; · &nbsp; '+count+' contacts &nbsp; · &nbsp; XYZ ('+p.map(v=>v.toFixed(2)).join(', ')+') mm &nbsp; · &nbsp; Radius '+Math.hypot(p[0],p[1]).toFixed(2)+' mm</strong><small>'+q.map((v,j)=>['Pan','Lift','Elbow','Flex','Roll','Jaw'][j]+' '+v+'°').join(' &nbsp; · &nbsp; ')+'</small>'
 panels.forEach((el,j)=>{
 let i=j+1,c=el.getContext('2d')
 c.clearRect(0,0,1100,1180)
 c.fillStyle='#17354b';c.font='bold 34px system-ui';c.fillText(j?'Side   /   XZ  (mm)':'Top   /   XY  (mm)',38,54)
 c.font='25px system-ui'
 for(let k=-400;k<=600;k+=200){
 let x=460+k,y=(j?675:550)-k
 c.fillStyle=k?'#dfe9ec':'#a3b7c0'
 if(k<600)c.fillRect(x,85,2,970)
 if(y>80)c.fillRect(60,y,1000,2)
 c.fillStyle='#45657a'
 if(k<600)c.fillText(k,x-14,1100)
 if(y>80)c.fillText(k,2,y-7)
 }
 c.fillText('X →',969,1100);c.fillText(j?'Z ↑':'Y ↑',970,52)
 data.forEach(([a,_,h])=>{if(h&&check.checked)return
 let [x,y]=project(a.at(-1),i);c.fillStyle=h?'#c4542080':'#007d7366';c.beginPath();c.arc(x,y,4,0,7);c.fill()})
 c.lineWidth=7;c.strokeStyle='#122e45';c.beginPath()
 chain.forEach(p=>c.lineTo(...project(p,i)));c.stroke()
 chain.forEach((p,k)=>{c.fillStyle=k===6?'#7339be':'#132f47';c.beginPath();c.arc(...project(p,i),k===6?14:9,0,7);c.fill();c.lineWidth=3;c.strokeStyle='white';c.stroke()})
 el.onclick=e=>{let r=el.getBoundingClientRect(),x=(e.clientX-r.left)*1100/r.width,y=(e.clientY-r.top)*1180/r.height,best=Infinity,id=n
 data.forEach(([a,_,h],k)=>{if(h&&check.checked)return
 let [u,v]=project(a.at(-1),i),dist=Math.hypot(x-u,y-v);if(dist<best){best=dist;id=k+1}})
 pick(id)}
 })
}
pick(2865)
</script></html>"""
(out / "Explore.html").write_text(
    page.replace("DATA", json.dumps(samples, separators=(",", ":")))
)
