var X = visierApply(); var words = visierSplitWords(document.getElementById("title"));
var tl = anime.createTimeline({autoplay:false});
if (document.getElementById("kicker")) tl.add("#kicker",{y:[20,0],opacity:[0,1],duration:400,ease:"outQuad"},50);
tl.add(words,{y:["0.6em","0em"],opacity:[0,1],duration:500,ease:"outCubic",delay:anime.stagger(80)},150);
tl.add(".box",{opacity:[1,0],y:[0,-20],duration:350,ease:"inQuad"},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
