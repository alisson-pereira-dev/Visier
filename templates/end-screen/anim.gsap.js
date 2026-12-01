var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#shade",{opacity:0},{opacity:1,duration:0.4},0)
  .fromTo("#title",{y:30,opacity:0},{y:0,opacity:1,duration:0.5,ease:"power3.out"},0.2)
  .fromTo("#line",{scaleX:0},{scaleX:1,duration:0.4,ease:"power2.out"},0.45);
if (document.getElementById("sub")) tl.fromTo("#sub",{opacity:0},{opacity:1,duration:0.4},0.6);
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
