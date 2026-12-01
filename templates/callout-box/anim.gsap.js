var X = visierApply(); var tl = gsap.timeline({paused:true});
tl.fromTo("#card",{scale:0.85,opacity:0},{scale:1,opacity:1,duration:0.4,ease:"back.out(1.6)"},0.05);
tl.to("#card",{scale:0.92,opacity:0,duration:0.3,ease:"power2.in"},X.outAt(0.35));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
