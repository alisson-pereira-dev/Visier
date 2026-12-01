var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#tag",{opacity:0,y:-10},{opacity:1,y:0,duration:0.4,ease:"power2.out"},0.1);
tl.to("#tag",{opacity:0,duration:0.3},X.outAt(0.35));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
