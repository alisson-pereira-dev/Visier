var X = visierApply(); var dir = X.p("direction");
var horiz = (dir==="left"||dir==="right"); var sign=(dir==="left"||dir==="up")?-1:1; var prop = horiz?"translateX":"translateY";
var tl = anime.createTimeline({autoplay:false}); var half = X.d*500;
var p1={duration:half,ease:"inCubic"}; p1[prop]=[(-100*sign)+"%","0%"];
var p2={duration:half,ease:"outCubic"}; p2[prop]=["0%",(100*sign)+"%"];
tl.add("#panel",p1,0).add("#panel",p2,half);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
