(function () {
  var preview = document.body.getAttribute("data-mode") === "preview";
  var prefix = (function () {
    var s = document.querySelector('script[src*="app.js"]');
    return s ? s.getAttribute("src").replace(/assets\/app\.js$/, "") : "/";
  })();
  function link(slug) { return prefix + "reviews/" + slug + (preview ? ".html" : "/"); }

  // Click-to-play: swap the thumbnail for YouTube's privacy-enhanced player (live site only).
  function play(box) {
    if (!box || !box.getAttribute("data-yt") || box.querySelector("iframe")) return;
    var f = document.createElement("iframe");
    f.src = "https://www.youtube-nocookie.com/embed/" + box.getAttribute("data-yt") + "?autoplay=1&rel=0&playsinline=1&modestbranding=1";
    f.title = box.getAttribute("data-title") || "YouTube video";
    f.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
    f.allowFullscreen = true;
    f.referrerPolicy = "strict-origin-when-cross-origin";
    box.innerHTML = "";
    box.appendChild(f);
  }
  document.querySelectorAll(".player[data-yt]").forEach(function (box) {
    var btn = box.querySelector(".player-btn");
    if (btn) btn.addEventListener("click", function () { play(box); });
  });
  // "Watch the video" buttons start the player on the page; in the preview they open YouTube.
  document.querySelectorAll("[data-play]").forEach(function (a) {
    a.addEventListener("click", function (e) {
      var box = document.getElementById(a.getAttribute("data-play"));
      if (preview || !box || !box.getAttribute("data-yt")) return;
      e.preventDefault();
      play(box);
      box.scrollIntoView({ behavior: "smooth", block: "center" });
    });
  });

  // Site search in the header, with thumbnails.
  var q = document.getElementById("q"), out = document.getElementById("results");
  if (q && out && window.DV_INDEX) {
    q.addEventListener("input", function () {
      var v = q.value.trim().toLowerCase();
      out.innerHTML = "";
      if (v.length < 2) { out.hidden = true; return; }
      var words = v.split(/\s+/);
      var hits = window.DV_INDEX.filter(function (r) {
        return words.every(function (w) { return r.q.indexOf(w) > -1; });
      }).slice(0, 8);
      if (!hits.length) {
        var p = document.createElement("p");
        p.textContent = "No review found yet";
        out.appendChild(p);
      }
      hits.forEach(function (r) {
        var a = document.createElement("a");
        a.href = link(r.s);
        var img = document.createElement("img");
        img.src = prefix + "assets/thumbs/" + r.i + ".jpg";
        img.alt = "";
        img.width = 72; img.height = 40;
        var t = document.createElement("span");
        t.textContent = r.t;
        var s = document.createElement("small");
        s.textContent = r.k + " · " + r.c;
        t.appendChild(s);
        a.appendChild(img); a.appendChild(t);
        out.appendChild(a);
      });
      out.hidden = false;
    });
    q.addEventListener("keydown", function (e) {
      if (e.key === "Enter") { var f = out.querySelector("a"); if (f) location.href = f.href; }
      if (e.key === "Escape") out.hidden = true;
    });
    document.addEventListener("click", function (e) { if (!out.contains(e.target) && e.target !== q) out.hidden = true; });
  }

  // Filter pills and "Show more" on the home page and the all reviews page.
  document.querySelectorAll("[data-pager]").forEach(function (grid) {
    var size = parseInt(grid.getAttribute("data-pager"), 10) || 9;
    var shown = size, filter = "all";
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".card"));
    var sec = grid.parentNode;
    var more = sec.querySelector("[data-more]");
    var pills = sec.querySelectorAll("[data-pill]");
    function match(c) {
      if (filter === "all") return true;
      if (filter === "cmp") return c.getAttribute("data-cmp") === "1";
      if (filter === "u500") { var p = c.getAttribute("data-p"); return p !== "" && +p <= 500; }
      return c.getAttribute("data-cat") === filter.slice(4);
    }
    function render() {
      var n = 0;
      cards.forEach(function (c) {
        var ok = match(c);
        if (ok) n++;
        c.hidden = !ok || n > shown;
      });
      if (more) more.parentNode.hidden = n <= shown;
    }
    pills.forEach(function (b) {
      b.addEventListener("click", function () {
        filter = b.getAttribute("data-pill");
        shown = size;
        pills.forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        render();
      });
    });
    if (more) more.addEventListener("click", function () { shown += size; render(); });
    render();
  });

  // Filter box on category pages.
  var f = document.querySelector("[data-filter]");
  if (f) f.addEventListener("input", function () {
    var v = f.value.trim().toLowerCase(), n = 0;
    document.querySelectorAll(".grid .card").forEach(function (c) {
      c.hidden = !!v && c.getAttribute("data-search").indexOf(v) === -1;
      if (!c.hidden) n++;
    });
    var e = document.querySelector("[data-empty]");
    if (e) e.hidden = n > 0;
  });
})();
