var X = visierApply(); var tl = anime.createTimeline({autoplay:false});
tl.add("#shade",{opacity:[0,1],duration:400},0)
  .add("#title",{y:[30,0],opacity:[0,1],duration:500,ease:"outCubic"},200)
  .add("#line",{scaleX:[0,1],duration:400,ease:"outQuad"},450);
if (document.getElementById("sub")) tl.add("#sub",{opacity:[0,1],duration:400},600);
window.__hfAnime = window.__hfAnime || [];
window.__hfAnime.push(tl);
