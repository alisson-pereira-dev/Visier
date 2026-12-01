var X = visierApply(); var words = visierSplitWords(document.getElementById("title"));
var tl = gsap.timeline({paused:true});
if (document.getElementById("kicker")) tl.fromTo("#kicker",{y:20,opacity:0},{y:0,opacity:1,duration:0.4,ease:"power2.out"},0.05);
tl.fromTo(words,{y:"0.6em",opacity:0},{y:0,opacity:1,duration:0.5,ease:"power3.out",stagger:0.08},0.15);
tl.to(".box",{opacity:0,y:-20,duration:0.35,ease:"power2.in"},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
