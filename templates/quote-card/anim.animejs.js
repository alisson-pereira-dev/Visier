var X = visierApply(); var words = visierSplitWords(document.getElementById("q"));
var tl = anime.createTimeline({autoplay:false}); var step = Math.min(120,(X.d*400)/Math.max(1,words.length));
tl.add("#mark",{opacity:[0,1],scale:[0.6,1],duration:400,ease:"outBack(2)"},0);
tl.add(words,{opacity:[0,1],y:["0.3em","0em"],duration:350,ease:"outQuad",delay:anime.stagger(step)},200);
if (document.getElementById("a")) tl.add("#a",{opacity:[0,1],duration:400},200+step*words.length+200);
tl.add(".box",{opacity:[1,0],duration:350},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
