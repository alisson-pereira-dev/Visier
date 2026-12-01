"""Generates the starter template catalogue. Run once; afterwards templates are edited by hand."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "templates"
FORMATS = ["9:16", "4:5", "1:1", "16:9"]

BASE_CSS = """
html,body{margin:0;background:transparent}
#root{position:relative;width:__W__px;height:__H__px;overflow:hidden;background:transparent}
.clip{position:absolute;inset:0}
.box{position:absolute;left:var(--x);top:var(--y);width:var(--w);height:var(--h);display:flex;flex-direction:column;
 justify-content:flex-end;align-items:var(--align);text-align:var(--text-align);box-sizing:border-box}
"""


def page(body, css):
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=__W__, height=__H__"/>
<!--VISIER:HEAD-->
<style>{BASE_CSS}{css}</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="__DURATION__" data-width="__W__" data-height="__H__">
<div id="scene" class="clip" data-start="0" data-duration="__DURATION__">
{body}
</div>
</div>
<!--VISIER:SCRIPT-->
</body>
</html>
"""


T = {}

T["lower-third-slide"] = dict(
    name="Lower third (slide)",
    category="lower-third",
    description="Name and role over a talking head: accent bar, title and optional subtitle slide in from the side.",
    slots=["lower-third-left", "lower-third-right"],
    duration={"min": 2.0, "max": 10.0},
    maxLines=3,
    params={
        "title": {"type": "text", "maxChars": 36, "required": True, "help": "Person or topic name"},
        "subtitle": {"type": "text", "maxChars": 48, "help": "Role or short description"},
        "accent": {"type": "color", "default": "brand.primary"},
    },
    layoutText=["title", "subtitle"],
    css=""".lt{display:inline-flex;flex-direction:column;align-items:var(--align);gap:calc(var(--unit)*0.5);position:relative;
 padding:var(--unit) calc(var(--unit)*1.5)}
.bar{position:absolute;left:0;top:0;bottom:0;width:calc(var(--unit)*0.7);background:var(--p-accent);transform-origin:50% 100%}
.title{font:800 var(--font-px)/1.1 var(--title-font);color:var(--c-text);text-shadow:0 2px 12px rgba(0,0,0,.45)}
.sub{font:600 calc(var(--font-px)*0.62)/1.2 var(--body-font);color:var(--c-text);opacity:.92;text-shadow:0 2px 10px rgba(0,0,0,.45)}""",
    body="""<div class="box"><div class="lt" id="lt"><div class="bar" id="bar"></div>
<div class="title" id="title" data-param="title"></div><div class="sub" id="sub" data-param="subtitle" data-if="subtitle"></div></div></div>""",
    gsap="""var X = visierApply(); var tl = gsap.timeline({paused:true});
var dir = X.V.align === "right" ? 1 : -1;
tl.fromTo("#bar",{scaleY:0},{scaleY:1,duration:0.35,ease:"power3.out"},0.05)
  .fromTo("#title",{x:60*dir,opacity:0},{x:0,opacity:1,duration:0.5,ease:"power3.out"},0.15);
if (document.getElementById("sub")) tl.fromTo("#sub",{x:40*dir,opacity:0},{x:0,opacity:1,duration:0.45,ease:"power3.out"},0.3);
tl.to("#lt",{x:40*dir,opacity:0,duration:0.35,ease:"power2.in"},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
var dir = X.V.align === "right" ? 1 : -1;
tl.add("#bar",{scaleY:[0,1],duration:350,ease:"outCubic"},50)
  .add("#title",{x:[60*dir,0],opacity:[0,1],duration:500,ease:"outCubic"},150);
if (document.getElementById("sub")) tl.add("#sub",{x:[40*dir,0],opacity:[0,1],duration:450,ease:"outCubic"},300);
tl.add("#lt",{x:[0,40*dir],opacity:[1,0],duration:350,ease:"inQuad"},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["title-reveal"] = dict(
    name="Title reveal",
    category="title",
    description="Large title revealed word by word, with an optional kicker above it. For openings and chapter titles.",
    slots=["title-center", "title-top"],
    duration={"min": 1.5, "max": 8.0},
    maxLines=3,
    params={
        "title": {"type": "text", "maxChars": 48, "required": True},
        "kicker": {"type": "text", "maxChars": 28, "help": "Small line above the title"},
        "accent": {"type": "color", "default": "brand.secondary"},
    },
    layoutText=["title"],
    css=""".box{justify-content:center}
.kicker{font:700 calc(var(--font-px)*0.38)/1.2 var(--body-font);letter-spacing:.14em;text-transform:uppercase;color:var(--p-accent);
 margin-bottom:var(--unit)}
.title{font:900 var(--font-px)/1.05 var(--title-font);color:var(--c-text);text-shadow:0 4px 24px rgba(0,0,0,.5)}""",
    body="""<div class="box"><div class="kicker" id="kicker" data-param="kicker" data-if="kicker"></div>
<div class="title" id="title" data-param="title"></div></div>""",
    gsap="""var X = visierApply(); var words = visierSplitWords(document.getElementById("title"));
var tl = gsap.timeline({paused:true});
if (document.getElementById("kicker")) tl.fromTo("#kicker",{y:20,opacity:0},{y:0,opacity:1,duration:0.4,ease:"power2.out"},0.05);
tl.fromTo(words,{y:"0.6em",opacity:0},{y:0,opacity:1,duration:0.5,ease:"power3.out",stagger:0.08},0.15);
tl.to(".box",{opacity:0,y:-20,duration:0.35,ease:"power2.in"},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var words = visierSplitWords(document.getElementById("title"));
var tl = anime.createTimeline({autoplay:false});
if (document.getElementById("kicker")) tl.add("#kicker",{y:[20,0],opacity:[0,1],duration:400,ease:"outQuad"},50);
tl.add(words,{y:["0.6em","0em"],opacity:[0,1],duration:500,ease:"outCubic",delay:anime.stagger(80)},150);
tl.add(".box",{opacity:[1,0],y:[0,-20],duration:350,ease:"inQuad"},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["callout-box"] = dict(
    name="Callout box",
    category="callout",
    description="Short highlighted note that pops in beside the speaker, with an accent edge. For key facts and tips.",
    slots=["callout-left", "callout-right"],
    duration={"min": 1.5, "max": 8.0},
    maxLines=3,
    params={
        "text": {"type": "text", "maxChars": 70, "required": True},
        "accent": {"type": "color", "default": "brand.primary"},
    },
    layoutText=["text"],
    css=""".box{justify-content:center}
.card{background:var(--c-surface);color:var(--c-text);border-radius:var(--radius);padding:calc(var(--unit)*1.2) calc(var(--unit)*1.6);
 border-left:calc(var(--unit)*0.6) solid var(--p-accent);font:700 var(--font-px)/1.2 var(--body-font);box-shadow:0 10px 30px rgba(0,0,0,.35)}""",
    body="""<div class="box"><div class="card" id="card" data-param="text"></div></div>""",
    gsap="""var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#card",{scale:0.85,opacity:0},{scale:1,opacity:1,duration:0.4,ease:"back.out(1.6)"},0.05);
tl.to("#card",{scale:0.92,opacity:0,duration:0.3,ease:"power2.in"},X.outAt(0.35));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#card",{scale:[0.85,1],opacity:[0,1],duration:400,ease:"outBack(1.6)"},50);
tl.add("#card",{scale:[1,0.92],opacity:[1,0],duration:300,ease:"inQuad"},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["counter-number"] = dict(
    name="Number counter",
    category="counter",
    description="Animated number counting up to a value, with prefix, suffix and label. For statistics.",
    slots=["title-center", "callout-left", "callout-right"],
    duration={"min": 1.5, "max": 8.0},
    maxLines=2,
    params={
        "from": {"type": "number", "default": 0, "min": -1e12, "max": 1e12},
        "to": {"type": "number", "required": True, "min": -1e12, "max": 1e12},
        "decimals": {"type": "number", "default": 0, "min": 0, "max": 3},
        "prefix": {"type": "text", "maxChars": 4, "default": ""},
        "suffix": {"type": "text", "maxChars": 6, "default": ""},
        "label": {"type": "text", "maxChars": 32},
        "locale": {"type": "text", "maxChars": 12, "default": "pt-BR", "help": "Number format, e.g. pt-BR, en-US"},
        "accent": {"type": "color", "default": "brand.secondary"},
    },
    layoutText=["label"],
    css=""".box{justify-content:center}
.num{font:900 calc(var(--font-px)*1.8)/1 var(--title-font);color:var(--p-accent);font-variant-numeric:tabular-nums;
 text-shadow:0 4px 24px rgba(0,0,0,.45)}
.label{font:700 var(--font-px)/1.2 var(--body-font);color:var(--c-text);margin-top:calc(var(--unit)*0.6);text-shadow:0 2px 12px rgba(0,0,0,.45)}""",
    body="""<div class="box" id="wrap"><div class="num" id="num"></div><div class="label" data-param="label" data-if="label"></div></div>""",
    gsap="""var X = visierApply(); var el = document.getElementById("num");
var fmt = function (v) { var d = X.p("decimals") || 0; return (X.p("prefix")||"") + Number(v).toLocaleString(X.p("locale")||"pt-BR",{minimumFractionDigits:d,maximumFractionDigits:d}) + (X.p("suffix")||""); };
var o = {v: X.p("from") || 0}; el.textContent = fmt(o.v);
var tl = gsap.timeline({paused:true});
tl.fromTo("#wrap",{opacity:0,y:20},{opacity:1,y:0,duration:0.35,ease:"power2.out"},0);
tl.fromTo(o,{v:X.p("from")||0},{v:X.p("to"),duration:Math.min(1.6,X.d*0.5),ease:"power2.out",onUpdate:function(){el.textContent=fmt(o.v);}},0.15);
tl.to("#wrap",{opacity:0,duration:0.3},X.outAt(0.35));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var el = document.getElementById("num");
var fmt = function (v) { var d = X.p("decimals") || 0; return (X.p("prefix")||"") + Number(v).toLocaleString(X.p("locale")||"pt-BR",{minimumFractionDigits:d,maximumFractionDigits:d}) + (X.p("suffix")||""); };
var o = {v: X.p("from") || 0}; el.textContent = fmt(o.v);
var tl = anime.createTimeline({autoplay:false});
tl.add("#wrap",{opacity:[0,1],y:[20,0],duration:350,ease:"outQuad"},0);
tl.add(o,{v:[X.p("from")||0,X.p("to")],duration:Math.min(1600,X.d*500),ease:"outQuad",onUpdate:function(){el.textContent=fmt(o.v);}},150);
tl.add("#wrap",{opacity:[1,0],duration:300},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["bar-chart"] = dict(
    name="Bar chart",
    category="chart",
    description="Simple animated bar chart from 'Label:value' pairs, with a title. For comparisons up to 6 items.",
    slots=["fullscreen-card"],
    duration={"min": 3.0, "max": 12.0},
    maxLines=2,
    sizeRole="subtitle",
    params={
        "title": {"type": "text", "maxChars": 40, "required": True},
        "values": {
            "type": "text",
            "maxChars": 160,
            "required": True,
            "help": "Pairs like 'Jan:10, Feb:25, Mar:40' (max 6)",
        },
        "unit": {"type": "text", "maxChars": 6, "default": ""},
        "accent": {"type": "color", "default": "brand.primary"},
    },
    layoutText=["title"],
    css=""".box{justify-content:center;align-items:stretch}
.card{background:var(--c-surface);border-radius:var(--radius);padding:calc(var(--unit)*2);box-shadow:0 10px 30px rgba(0,0,0,.35)}
.title{font:800 var(--font-px)/1.15 var(--title-font);color:var(--c-text);margin-bottom:calc(var(--unit)*1.5);text-align:left}
.rows{display:flex;flex-direction:column;gap:var(--unit);align-self:stretch}
.row{display:grid;grid-template-columns:22% 1fr 18%;align-items:center;gap:var(--unit);font:600 calc(var(--font-px)*0.55)/1.2 var(--body-font);color:var(--c-text)}
.track{height:calc(var(--font-px)*0.6);background:rgba(255,255,255,.12);border-radius:999px;overflow:hidden}
.fill{height:100%;background:var(--p-accent);border-radius:999px;transform-origin:0 50%}""",
    body="""<div class="box"><div class="card" id="card"><div class="title" data-param="title"></div><div class="rows" id="rows"></div></div></div>""",
    common="""function visierBars(X){var rows=document.getElementById("rows");
var pairs=String(X.p("values")).split(",").map(function(s){var p=s.split(":");return {k:(p[0]||"").trim(),v:parseFloat(p[1])||0};}).filter(function(p){return p.k;}).slice(0,6);
var max=Math.max.apply(null,pairs.map(function(p){return p.v;}).concat([1]));
return pairs.map(function(p){var r=document.createElement("div");r.className="row";
r.innerHTML='<span></span><div class="track"><div class="fill"></div></div><span></span>';
r.children[0].textContent=p.k;r.children[2].textContent=p.v+(X.p("unit")||"");rows.appendChild(r);
var f=r.querySelector(".fill");f.style.width=(p.v/max*100)+"%";return f;});}""",
    gsap="""var X = visierApply(); var fills = visierBars(X); var tl = gsap.timeline({paused:true});
tl.fromTo("#card",{opacity:0,y:30},{opacity:1,y:0,duration:0.4,ease:"power2.out"},0);
tl.fromTo(fills,{scaleX:0},{scaleX:1,duration:0.8,ease:"power3.out",stagger:0.12},0.3);
tl.to("#card",{opacity:0,duration:0.35},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var fills = visierBars(X); var tl = anime.createTimeline({autoplay:false});
tl.add("#card",{opacity:[0,1],y:[30,0],duration:400,ease:"outQuad"},0);
tl.add(fills,{scaleX:[0,1],duration:800,ease:"outCubic",delay:anime.stagger(120)},300);
tl.add("#card",{opacity:[1,0],duration:350},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["shape-burst"] = dict(
    name="Shape burst",
    category="shape",
    description="Concentric rings and dots burst from the slot centre. A decorative accent for emphasis moments.",
    slots=["title-center", "callout-left", "callout-right"],
    duration={"min": 0.8, "max": 4.0},
    maxLines=1,
    params={
        "color": {"type": "color", "default": "brand.secondary"},
        "count": {"type": "number", "default": 8, "min": 3, "max": 16},
    },
    layoutText=[],
    css=""".box{justify-content:center;align-items:center}
svg{width:min(var(--w),var(--h)*3);height:auto;overflow:visible}""",
    body="""<div class="box"><svg id="svg" viewBox="-100 -100 200 200"></svg></div>""",
    common="""function visierBurst(X){var svg=document.getElementById("svg");var ns="http://www.w3.org/2000/svg";var c=X.p("color");
var ring=function(r){var e=document.createElementNS(ns,"circle");e.setAttribute("r",r);e.setAttribute("fill","none");
e.setAttribute("stroke",c);e.setAttribute("stroke-width","3");svg.appendChild(e);return e;};
var rings=[ring(30),ring(55)];var n=X.p("count")||8;var dots=[];
for(var i=0;i<n;i++){var d=document.createElementNS(ns,"circle");d.setAttribute("r","5");d.setAttribute("fill",c);svg.appendChild(d);
var a=i/n*Math.PI*2;dots.push({el:d,x:Math.cos(a)*80,y:Math.sin(a)*80});}
return {rings:rings,dots:dots};}""",
    gsap="""var X = visierApply(); var s = visierBurst(X); var tl = gsap.timeline({paused:true});
tl.fromTo(s.rings,{scale:0,opacity:1,transformOrigin:"50% 50%"},{scale:1.4,opacity:0,duration:0.8,ease:"power2.out",stagger:0.1},0);
s.dots.forEach(function(d){tl.fromTo(d.el,{attr:{cx:0,cy:0},opacity:1},{attr:{cx:d.x,cy:d.y},opacity:0,duration:0.7,ease:"power3.out"},0.05);});
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var s = visierBurst(X); var tl = anime.createTimeline({autoplay:false});
tl.add(s.rings,{scale:[0,1.4],opacity:[1,0],duration:800,ease:"outQuad",delay:anime.stagger(100)},0);
s.dots.forEach(function(d){tl.add(d.el,{cx:[0,d.x],cy:[0,d.y],opacity:[1,0],duration:700,ease:"outCubic"},50);});
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["transition-wipe"] = dict(
    name="Wipe transition",
    category="transition",
    description="A colour panel sweeps across the frame and out again, hiding a cut at its midpoint.",
    slots=["fullscreen-card"],
    duration={"min": 0.5, "max": 1.6},
    maxLines=1,
    params={
        "color": {"type": "color", "default": "brand.primary"},
        "direction": {"type": "choice", "options": ["left", "right", "up", "down"], "default": "left"},
    },
    layoutText=[],
    css=""".panel{position:absolute;inset:0;background:var(--p-color)}""",
    body="""<div class="panel" id="panel"></div>""",
    gsap="""var X = visierApply(); var dir = X.p("direction");
var axis = (dir==="left"||dir==="right")?"xPercent":"yPercent"; var sign=(dir==="left"||dir==="up")?-1:1;
var a = {}, b = {}, c = {}; a[axis]=-100*sign; b[axis]=0; c[axis]=100*sign;
var tl = gsap.timeline({paused:true}); var half = X.d/2;
tl.fromTo("#panel",a,Object.assign({duration:half,ease:"power3.in"},b),0).to("#panel",Object.assign({duration:half,ease:"power3.out"},c),half);
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var dir = X.p("direction");
var horiz = (dir==="left"||dir==="right"); var sign=(dir==="left"||dir==="up")?-1:1; var prop = horiz?"translateX":"translateY";
var tl = anime.createTimeline({autoplay:false}); var half = X.d*500;
var p1={duration:half,ease:"inCubic"}; p1[prop]=[(-100*sign)+"%","0%"];
var p2={duration:half,ease:"outCubic"}; p2[prop]=["0%",(100*sign)+"%"];
tl.add("#panel",p1,0).add("#panel",p2,half);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["handle-tag"] = dict(
    name="Handle tag",
    category="social-frame",
    description="Small persistent tag with the creator's handle in a top corner. Brand signature for social clips.",
    slots=["corner-top-left", "corner-top-right"],
    duration={"min": 2.0, "max": 600.0},
    maxLines=1,
    params={
        "handle": {"type": "text", "maxChars": 28, "required": True, "help": "@name"},
        "accent": {"type": "color", "default": "brand.primary"},
    },
    layoutText=["handle"],
    css=""".box{justify-content:flex-start}
.tag{display:inline-flex;align-items:center;gap:calc(var(--unit)*0.6);background:rgba(0,0,0,.45);color:var(--c-text);
 border-radius:999px;padding:calc(var(--unit)*0.5) var(--unit);font:700 calc(var(--font-px)*0.8)/1 var(--body-font)}
.dot{width:calc(var(--unit)*0.8);height:calc(var(--unit)*0.8);border-radius:50%;background:var(--p-accent)}""",
    body="""<div class="box"><div class="tag" id="tag"><span class="dot"></span><span data-param="handle"></span></div></div>""",
    gsap="""var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#tag",{opacity:0,y:-10},{opacity:1,y:0,duration:0.4,ease:"power2.out"},0.1);
tl.to("#tag",{opacity:0,duration:0.3},X.outAt(0.35));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#tag",{opacity:[0,1],y:[-10,0],duration:400,ease:"outQuad"},100);
tl.add("#tag",{opacity:[1,0],duration:300},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["end-screen"] = dict(
    name="End screen",
    category="end-screen",
    description="Closing call to action with title and subtitle over a darkened frame.",
    slots=["endscreen-main"],
    duration={"min": 2.0, "max": 10.0},
    maxLines=3,
    params={
        "title": {"type": "text", "maxChars": 40, "required": True, "help": "e.g. 'Follow for part 2'"},
        "subtitle": {"type": "text", "maxChars": 48},
        "accent": {"type": "color", "default": "brand.primary"},
    },
    layoutText=["title", "subtitle"],
    css=""".shade{position:absolute;inset:0;background:rgba(0,0,0,.55)}
.box{justify-content:center}
.title{font:900 var(--font-px)/1.1 var(--title-font);color:var(--c-text)}
.line{width:calc(var(--unit)*6);height:calc(var(--unit)*0.5);background:var(--p-accent);margin:var(--unit) 0;border-radius:999px}
.sub{font:600 calc(var(--font-px)*0.6)/1.25 var(--body-font);color:var(--c-text);opacity:.9}""",
    body="""<div class="shade" id="shade"></div><div class="box" id="box"><div class="title" id="title" data-param="title"></div>
<div class="line" id="line"></div><div class="sub" id="sub" data-param="subtitle" data-if="subtitle"></div></div>""",
    gsap="""var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#shade",{opacity:0},{opacity:1,duration:0.4},0)
  .fromTo("#title",{y:30,opacity:0},{y:0,opacity:1,duration:0.5,ease:"power3.out"},0.2)
  .fromTo("#line",{scaleX:0},{scaleX:1,duration:0.4,ease:"power2.out"},0.45);
if (document.getElementById("sub")) tl.fromTo("#sub",{opacity:0},{opacity:1,duration:0.4},0.6);
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#shade",{opacity:[0,1],duration:400},0)
  .add("#title",{y:[30,0],opacity:[0,1],duration:500,ease:"outCubic"},200)
  .add("#line",{scaleX:[0,1],duration:400,ease:"outQuad"},450);
if (document.getElementById("sub")) tl.add("#sub",{opacity:[0,1],duration:400},600);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

T["quote-card"] = dict(
    name="Quote card",
    category="kinetic-text",
    description="A memorable line from the video set in large type, word by word, with the speaker's name.",
    slots=["fullscreen-card", "title-center"],
    duration={"min": 2.5, "max": 10.0},
    maxLines=4,
    params={
        "quote": {"type": "text", "maxChars": 120, "required": True},
        "author": {"type": "text", "maxChars": 40},
        "accent": {"type": "color", "default": "brand.secondary"},
    },
    layoutText=["quote"],
    css=""".box{justify-content:center}
.q{font:800 var(--font-px)/1.15 var(--title-font);color:var(--c-text);text-shadow:0 4px 24px rgba(0,0,0,.5)}
.mark{font:900 calc(var(--font-px)*2)/0.6 var(--title-font);color:var(--p-accent)}
.a{font:600 calc(var(--font-px)*0.5)/1.2 var(--body-font);color:var(--p-accent);margin-top:var(--unit)}""",
    body="""<div class="box"><div class="mark" id="mark">&ldquo;</div><div class="q" id="q" data-param="quote"></div>
<div class="a" id="a" data-param="author" data-if="author"></div></div>""",
    gsap="""var X = visierApply(); var words = visierSplitWords(document.getElementById("q"));
var tl = gsap.timeline({paused:true});
tl.fromTo("#mark",{opacity:0,scale:0.6},{opacity:1,scale:1,duration:0.4,ease:"back.out(2)"},0);
tl.fromTo(words,{opacity:0,y:"0.3em"},{opacity:1,y:0,duration:0.35,ease:"power2.out",stagger:Math.min(0.12,(X.d*0.4)/Math.max(1,words.length))},0.2);
if (document.getElementById("a")) tl.fromTo("#a",{opacity:0},{opacity:1,duration:0.4},">-0.1");
tl.to(".box",{opacity:0,duration:0.35},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;""",
    anime="""var X = visierApply(); var words = visierSplitWords(document.getElementById("q"));
var tl = anime.createTimeline({autoplay:false}); var step = Math.min(120,(X.d*400)/Math.max(1,words.length));
tl.add("#mark",{opacity:[0,1],scale:[0.6,1],duration:400,ease:"outBack(2)"},0);
tl.add(words,{opacity:[0,1],y:["0.3em","0em"],duration:350,ease:"outQuad",delay:anime.stagger(step)},200);
if (document.getElementById("a")) tl.add("#a",{opacity:[0,1],duration:400},200+step*words.length+200);
tl.add(".box",{opacity:[1,0],duration:350},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);""",
)

for tid, t in T.items():
    d = ROOT / tid
    d.mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": tid,
        "name": t["name"],
        "category": t["category"],
        "version": "1.0.0",
        "author": "Visier contributors",
        "license": "MIT",
        "description": t["description"],
        "engines": ["animejs", "gsap"],
        "formats": FORMATS,
        "slots": t["slots"],
        "duration": t["duration"],
        "maxLines": t["maxLines"],
        "layoutText": t["layoutText"],
        "params": t["params"],
        **({"sizeRole": t["sizeRole"]} if t.get("sizeRole") else {}),
        "renderCostSecondsPerSecond": 4.5,
    }
    (d / "template.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (d / "index.html").write_text(page(t["body"], t["css"]), encoding="utf-8")
    common = t.get("common", "")
    (d / "anim.gsap.js").write_text((common + "\n" if common else "") + t["gsap"] + "\n", encoding="utf-8")
    (d / "anim.animejs.js").write_text((common + "\n" if common else "") + t["anime"] + "\n", encoding="utf-8")
    params_doc = "\n".join(
        f"| `{k}` | {v.get('type', 'text')} | {'yes' if v.get('required') else 'no'} | "
        f"{v.get('maxChars', '')} | {v.get('default', '')} | {v.get('help', '')} |"
        for k, v in t["params"].items()
    )
    (d / "README.md").write_text(
        f"""# {t["name"]}

{t["description"]}

- Category: {t["category"]}
- Slots: {", ".join("`" + s + "`" for s in t["slots"])}
- Duration: {t["duration"]["min"]} to {t["duration"]["max"]} s
- Engines: Anime.js and GSAP (chosen by the project)
- Formats: {", ".join(FORMATS)}

| Param | Type | Required | Max chars | Default | Notes |
| --- | --- | --- | --- | --- | --- |
{params_doc}

Colours default to the brand kit (`brand.primary`, `brand.secondary`). Position and type size come from the
layout engine; the template never sets them itself.
""",
        encoding="utf-8",
    )
print("templates:", ", ".join(T))
