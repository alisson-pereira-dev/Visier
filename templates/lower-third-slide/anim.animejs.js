var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
var dir = X.V.align === "right" ? 1 : -1;
tl.add("#bar",{scaleY:[0,1],duration:350,ease:"outCubic"},50)
  .add("#title",{x:[60*dir,0],opacity:[0,1],duration:500,ease:"outCubic"},150);
if (document.getElementById("sub")) tl.add("#sub",{x:[40*dir,0],opacity:[0,1],duration:450,ease:"outCubic"},300);
tl.add("#lt",{x:[0,40*dir],opacity:[1,0],duration:350,ease:"inQuad"},X.outAt(0.4)*1000);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
