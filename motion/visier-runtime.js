/* Visier template runtime. Applies window.VISIER (params, brand, layout box) to the DOM.
   Templates never hard-code colours, fonts or positions: they read CSS variables set here. */
function visierApply() {
  var V = window.VISIER;
  var root = document.getElementById("root");
  var b = V.box;
  var s = root.style;
  s.setProperty("--x", b[0] + "px");
  s.setProperty("--y", b[1] + "px");
  s.setProperty("--w", b[2] + "px");
  s.setProperty("--h", b[3] + "px");
  s.setProperty("--font-px", V.fontPx + "px");
  s.setProperty("--unit", Math.round(V.height * 0.0125) + "px");
  s.setProperty("--radius", Math.round(V.height * (V.brand.radius || 0.012)) + "px");
  s.setProperty("--align", V.align === "center" ? "center" : V.align === "right" ? "flex-end" : "flex-start");
  s.setProperty("--text-align", V.align);
  s.setProperty("--title-font", "'" + V.brand.fonts.title + "', 'DejaVu Sans', Arial, sans-serif");
  s.setProperty("--body-font", "'" + V.brand.fonts.body + "', 'DejaVu Sans', Arial, sans-serif");
  Object.keys(V.brand.colors).forEach(function (k) {
    s.setProperty("--c-" + k, V.brand.colors[k]);
  });
  Object.keys(V.params).forEach(function (k) {
    var v = V.params[k];
    if (typeof v === "string" && /^#[0-9a-fA-F]{6}$/.test(v)) s.setProperty("--p-" + k, v);
    document.querySelectorAll('[data-param="' + k + '"]').forEach(function (el) {
      el.textContent = v == null ? "" : String(v);
    });
  });
  document.querySelectorAll("[data-if]").forEach(function (el) {
    var v = V.params[el.getAttribute("data-if")];
    if (!v) el.remove();
  });
  return {
    V: V,
    d: V.duration,
    p: function (k) { return V.params[k]; },
    // Exit starts this many seconds before the end so the clip ends on an empty frame.
    outAt: function (len) { return Math.max(0.1, V.duration - (len || 0.45)); }
  };
}

/* Split an element's text into word spans (inline-block, so transforms work). */
function visierSplitWords(el) {
  var words = (el.textContent || "").split(/\s+/).filter(Boolean);
  el.textContent = "";
  return words.map(function (w, i) {
    var span = document.createElement("span");
    span.className = "w";
    span.style.display = "inline-block";
    span.textContent = w;
    el.appendChild(span);
    if (i < words.length - 1) el.appendChild(document.createTextNode(" "));
    return span;
  });
}

