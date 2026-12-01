function visierBars(X){var rows=document.getElementById("rows");
var pairs=String(X.p("values")).split(",").map(function(s){var p=s.split(":");return {k:(p[0]||"").trim(),v:parseFloat(p[1])||0};}).filter(function(p){return p.k;}).slice(0,6);
var max=Math.max.apply(null,pairs.map(function(p){return p.v;}).concat([1]));
return pairs.map(function(p){var r=document.createElement("div");r.className="row";
r.innerHTML='<span></span><div class="track"><div class="fill"></div></div><span></span>';
r.children[0].textContent=p.k;r.children[2].textContent=p.v+(X.p("unit")||"");rows.appendChild(r);
var f=r.querySelector(".fill");f.style.width=(p.v/max*100)+"%";return f;});}
var X = visierApply(); var fills = visierBars(X); var tl = gsap.timeline({paused:true});
tl.fromTo("#card",{opacity:0,y:30},{opacity:1,y:0,duration:0.4,ease:"power2.out"},0);
tl.fromTo(fills,{scaleX:0},{scaleX:1,duration:0.8,ease:"power3.out",stagger:0.12},0.3);
tl.to("#card",{opacity:0,duration:0.35},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
