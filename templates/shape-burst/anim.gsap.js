function visierBurst(X){var svg=document.getElementById("svg");var ns="http://www.w3.org/2000/svg";var c=X.p("color");
var ring=function(r){var e=document.createElementNS(ns,"circle");e.setAttribute("r",r);e.setAttribute("fill","none");
e.setAttribute("stroke",c);e.setAttribute("stroke-width","3");svg.appendChild(e);return e;};
var rings=[ring(30),ring(55)];var n=X.p("count")||8;var dots=[];
for(var i=0;i<n;i++){var d=document.createElementNS(ns,"circle");d.setAttribute("r","5");d.setAttribute("fill",c);svg.appendChild(d);
var a=i/n*Math.PI*2;dots.push({el:d,x:Math.cos(a)*80,y:Math.sin(a)*80});}
return {rings:rings,dots:dots};}
var X = visierApply(); var s = visierBurst(X); var tl = gsap.timeline({paused:true});
tl.fromTo(s.rings,{scale:0,opacity:1,transformOrigin:"50% 50%"},{scale:1.4,opacity:0,duration:0.8,ease:"power2.out",stagger:0.1},0);
s.dots.forEach(function(d){tl.fromTo(d.el,{attr:{cx:0,cy:0},opacity:1},{attr:{cx:d.x,cy:d.y},opacity:0,duration:0.7,ease:"power3.out"},0.05);});
tl.set({}, {}, X.d);
window.__timelines = window.__timelines || {};
window.__timelines["main"] = tl;
