var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#tag",{opacity:[0,1],y:[-10,0],duration:400,ease:"outQuad"},100);
tl.add("#tag",{opacity:[1,0],duration:300},X.outAt(0.35)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
