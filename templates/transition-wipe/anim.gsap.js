var X = visierApply(); var dir = X.p("direction");
var axis = (dir==="left"||dir==="right")?"xPercent":"yPercent"; var sign=(dir==="left"||dir==="up")?-1:1;
var a = {}, b = {}, c = {}; a[axis]=-100*sign; b[axis]=0; c[axis]=100*sign;
var tl = gsap.timeline({paused:true}); var half = X.d/2;
tl.fromTo("#panel",a,Object.assign({duration:half,ease:"power3.in"},b),0).to("#panel",Object.assign({duration:half,ease:"power3.out"},c),half);
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
