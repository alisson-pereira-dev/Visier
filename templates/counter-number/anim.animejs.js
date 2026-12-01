var X = visierApply(); var el = document.getElementById("num");
var fmt = function (v) { var d = X.p("decimals") || 0; return (X.p("prefix")||"") + Number(v).toLocaleString(X.p("locale")||"pt-BR",{minimumFractionDigits:d,maximumFractionDigits:d}) + (X.p("suffix")||""); };
var o = {v: X.p("from") || 0}; el.textContent = fmt(o.v);
var tl = anime.createTimeline({autoplay:false});
tl.add("#wrap",{opacity:[0,1],y:[20,0],duration:350,ease:"outQuad"},0);
tl.add(o,{v:[X.p("from")||0,X.p("to")],duration:Math.min(1600,X.d*500),ease:"outQuad",onUpdate:function(){el.textContent=fmt(o.v);}},150);
tl.add("#wrap",{opacity:[1,0],duration:300},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
