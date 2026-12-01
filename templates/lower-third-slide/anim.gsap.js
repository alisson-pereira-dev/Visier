var X = visierApply(); var tl = gsap.timeline({paused:true});
var dir = X.V.align === "right" ? 1 : -1;
tl.fromTo("#bar",{scaleY:0},{scaleY:1,duration:0.35,ease:"power3.out"},0.05)
  .fromTo("#title",{x:60*dir,opacity:0},{x:0,opacity:1,duration:0.5,ease:"power3.out"},0.15);
if (document.getElementById("sub")) tl.fromTo("#sub",{x:40*dir,opacity:0},{x:0,opacity:1,duration:0.45,ease:"power3.out"},0.3);
tl.to("#lt",{x:40*dir,opacity:0,duration:0.35,ease:"power2.in"},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
