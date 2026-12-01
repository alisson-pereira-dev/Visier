function visierBars(X){var rows=document.getElementById("rows");
var pairs=String(X.p("values")).split(",").map(function(s){var p=s.split(":");return {k:(p[0]||"").trim(),v:parseFloat(p[1])||0};}).filter(function(p){return p.k;}).slice(0,6);
var max=Math.max.apply(null,pairs.map(function(p){return p.v;}).concat([1]));
return pairs.map(function(p){var r=document.createElement("div");r.className="row";
r.innerHTML='<span></span><div class="track"><div class="fill"></div></div><span></span>';
r.children[0].textContent=p.k;r.children[2].textContent=p.v+(X.p("unit")||"");rows.appendChild(r);
var f=r.querySelector(".fill");f.style.width=(p.v/max*100)+"%";return f;});}
var X = visierApply(); var fills = visierBars(X); var tl = anime.createTimeline({autoplay:false});
tl.add("#card",{opacity:[0,1],y:[30,0],duration:400,ease:"outQuad"},0);
tl.add(fills,{scaleX:[0,1],duration:800,ease:"outCubic",delay:anime.stagger(120)},300);
tl.add("#card",{opacity:[1,0],duration:350},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
