var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#card",{scale:[0.85,1],opacity:[0,1],duration:400,ease:"outBack(1.6)"},50);
tl.add("#card",{scale:[1,0.92],opacity:[1,0],duration:300,ease:"inQuad"},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
