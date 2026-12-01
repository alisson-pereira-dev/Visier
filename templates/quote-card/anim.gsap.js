var X = visierApply(); var words = visierSplitWords(document.getElementById("q"));
var tl = gsap.timeline({paused:true});
tl.fromTo("#mark",{opacity:0,scale:0.6},{opacity:1,scale:1,duration:0.4,ease:"back.out(2)"},0);
tl.fromTo(words,{opacity:0,y:"0.3em"},{opacity:1,y:0,duration:0.35,ease:"power2.out",stagger:Math.min(0.12,(X.d*0.4)/Math.max(1,words.length))},0.2);
if (document.getElementById("a")) tl.fromTo("#a",{opacity:0},{opacity:1,duration:0.4},">-0.1");
tl.to(".box",{opacity:0,duration:0.35},X.outAt(0.4));
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
