/* Marzouk — the only JavaScript in the shop: typeahead, variant picking, qty autosubmit. */
(function () {
  "use strict";

  function money(piastres) {
    return "E£" + (piastres / 100).toLocaleString("en-EG", {
      minimumFractionDigits: 2, maximumFractionDigits: 2
    });
  }

  /* ---------- variant selection on the product page ---------- */
  var form = document.querySelector("[data-variant-form]");
  var data = document.querySelector("script[data-variants]");
  if (form && data) {
    var variants = [];
    try { variants = JSON.parse(data.textContent) || []; } catch (e) { variants = []; }
    var hidden = form.querySelector("[data-variant-input]");
    var priceEl = document.querySelector("[data-price]");
    var stockEl = document.querySelector("[data-stock-line]");
    var submit = form.querySelector("button[type=submit]");
    var selects = Array.prototype.slice.call(form.querySelectorAll("select[data-axis]"));

    function pick() {
      /* Single-variant products have no axes to choose: keep the server-rendered
         price, stock line and button state instead of blanking them out. */
      if (!selects.length) {
        if (variants.length === 1 && hidden) hidden.value = variants[0].id;
        return;
      }
      var chosen = {};
      selects.forEach(function (s) { chosen[s.getAttribute("data-axis")] = s.value; });
      var match = variants.filter(function (v) {
        return Object.keys(chosen).every(function (k) { return v.options[k] === chosen[k]; });
      })[0];
      if (!match) {
        if (hidden) hidden.value = "";
        if (stockEl) stockEl.textContent = "That combination is not available.";
        if (submit) submit.disabled = true;
        return;
      }
      if (hidden) hidden.value = match.id;
      if (priceEl) priceEl.textContent = money(match.price);
      if (stockEl) {
        if (match.stock <= 0) stockEl.textContent = "Sold out in this option";
        else if (match.stock <= 5) stockEl.textContent = "Only " + match.stock + " left";
        else stockEl.textContent = "In stock — ready to ship";
      }
      if (submit) submit.disabled = match.stock <= 0;
    }
    selects.forEach(function (s) { s.addEventListener("change", pick); });
    pick();
  }

  /* ---------- quantity inputs submit their own row ---------- */
  document.querySelectorAll("input[data-autosubmit]").forEach(function (input) {
    input.addEventListener("change", function () {
      if (input.form) input.form.submit();
    });
  });

  /* ---------- search typeahead ---------- */
  var input = document.querySelector("input[data-suggest]");
  var panel = document.querySelector("[data-suggest-panel]");
  if (input && panel) {
    var timer = null, index = -1, items = [];

    function close() { panel.hidden = true; panel.innerHTML = ""; items = []; index = -1; }

    function render(rows) {
      if (!rows.length) { close(); return; }
      items = rows;
      panel.innerHTML = rows.map(function (row) {
        return '<a href="/p/' + row.slug + '"><span>' + row.title + "</span><span>" + row.price + "</span></a>";
      }).join("");
      panel.hidden = false;
      index = -1;
    }

    input.addEventListener("input", function () {
      var q = input.value.trim();
      clearTimeout(timer);
      if (q.length < 2) { close(); return; }
      timer = setTimeout(function () {
        fetch("/api/suggest?q=" + encodeURIComponent(q), { headers: { Accept: "application/json" } })
          .then(function (r) { return r.ok ? r.json() : { items: [] }; })
          .then(function (body) { render(body.items || []); })
          .catch(close);
      }, 130);
    });

    input.addEventListener("keydown", function (event) {
      if (panel.hidden) return;
      var links = panel.querySelectorAll("a");
      if (event.key === "ArrowDown") {
        event.preventDefault();
        index = Math.min(index + 1, links.length - 1);
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        index = Math.max(index - 1, 0);
      } else if (event.key === "Enter" && index >= 0) {
        event.preventDefault();
        links[index].click();
        return;
      } else if (event.key === "Escape") {
        close();
        return;
      } else {
        return;
      }
      links.forEach(function (l, i) { l.classList.toggle("active", i === index); });
    });

    document.addEventListener("click", function (event) {
      if (!panel.contains(event.target) && event.target !== input) close();
    });
  }
})();
