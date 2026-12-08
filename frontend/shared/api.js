/* Shared API & state utilities for Elite19 – CompareBite */
(function (global) {
  'use strict';

  var API_BASE = (window.location.protocol === 'file:' || (window.location.port && window.location.port !== '8000'))
    ? 'http://127.0.0.1:8000'
    : '';

  function apiUrl(path) {
    return API_BASE + path;
  }

  function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  async function apiGet(path) {
    var resp = await fetch(apiUrl(path));
    if (!resp.ok) {
      var detail = 'Request failed (' + resp.status + ')';
      try {
        var errJson = await resp.json();
        if (errJson && errJson.detail) detail = errJson.detail;
      } catch (e) {}
      throw new Error(detail);
    }
    return resp.json();
  }

  async function apiPost(path, body) {
    var resp = await fetch(apiUrl(path), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      var detail = 'Request failed (' + resp.status + ')';
      try {
        var errJson = await resp.json();
        if (errJson && errJson.detail) detail = errJson.detail;
      } catch (e) {}
      throw new Error(detail);
    }
    return resp.json();
  }

  function getStoredLocality() {
    try {
      return localStorage.getItem('cb_locality') || 'Indiranagar';
    } catch (e) {
      return 'Indiranagar';
    }
  }

  function setStoredLocality(loc) {
    try {
      if (loc && loc.trim()) {
        localStorage.setItem('cb_locality', loc.trim());
      } else {
        localStorage.removeItem('cb_locality');
      }
    } catch (e) {}
    updateHeaderLocalityUI(loc);
  }

  function updateHeaderLocalityUI(loc) {
    var text = (loc && loc.trim()) ? loc.trim() : 'All Localities';
    var el = document.getElementById('header-locality');
    if (el) el.textContent = text;
  }

  function getComparePair() {
    try {
      var raw = localStorage.getItem('cb_compare_pair');
      return raw ? JSON.parse(raw) : { a: null, b: null };
    } catch (e) {
      return { a: null, b: null };
    }
  }

  function setComparePair(pair) {
    try {
      localStorage.setItem('cb_compare_pair', JSON.stringify(pair));
    } catch (e) {}
  }

  function addToCompare(restaurant) {
    var pair = getComparePair();
    var entry = {
      id: restaurant.restaurant_id,
      name: restaurant.name,
      location: restaurant.location || '',
    };
    if (pair.a && pair.a.id === entry.id) return pair;
    if (pair.b && pair.b.id === entry.id) return pair;
    if (!pair.a) {
      pair.a = entry;
    } else if (!pair.b) {
      pair.b = entry;
    } else {
      pair.a = pair.b;
      pair.b = entry;
    }
    setComparePair(pair);
    return pair;
  }

  function isInCompare(restaurantId) {
    var pair = getComparePair();
    return Boolean((pair.a && pair.a.id === restaurantId) || (pair.b && pair.b.id === restaurantId));
  }

  function getQueryParam(key) {
    var params = new URLSearchParams(window.location.search);
    return params.get(key);
  }

  function formatCost(cost) {
    if (cost === null || cost === undefined || isNaN(Number(cost))) return 'Price not listed';
    return '₹' + Math.round(Number(cost)) + ' for two';
  }

  function formatRating(rate) {
    if (rate === null || rate === undefined || isNaN(Number(rate))) return 'Rating N/A';
    return Number(rate).toFixed(1);
  }

  function attachMobileNav() {
    var header = document.querySelector('header');
    if (!header) return;
    var nav = header.querySelector('nav');
    if (!nav) return;

    // Ensure mobile navigation menu button exists for small screens
    var existingBtn = document.getElementById('mobile-menu-toggle');
    if (existingBtn) return;

    var rightBox = header.querySelector('.flex.items-center.gap-gutter-sm');
    if (!rightBox) return;

    var btn = document.createElement('button');
    btn.id = 'mobile-menu-toggle';
    btn.type = 'button';
    btn.setAttribute('aria-label', 'Toggle navigation');
    btn.className = 'lg:hidden inline-flex items-center justify-center rounded border border-light-outline-variant bg-light-surface-container-lowest p-gutter-xs text-light-on-surface';
    btn.innerHTML = '<span class="material-symbols-outlined text-title-lg" aria-hidden="true">menu</span>';

    var drawer = document.createElement('nav');
    drawer.id = 'mobile-nav-drawer';
    drawer.className = 'hidden lg:hidden border-t border-light-outline-variant bg-light-surface-container-lowest px-gutter-md py-gutter-sm flex flex-col gap-gutter-xs';
    drawer.innerHTML = nav.innerHTML;
    drawer.querySelectorAll('a').forEach(function (a) {
      a.className = 'block py-gutter-xs font-label text-label-lg text-light-on-surface hover:text-light-primary';
    });

    btn.addEventListener('click', function () {
      drawer.classList.toggle('hidden');
    });
    rightBox.appendChild(btn);
    header.appendChild(drawer);
  }

  document.addEventListener('DOMContentLoaded', function () {
    updateHeaderLocalityUI(getStoredLocality());
    attachMobileNav();
  });

  global.CompareBite = {
    apiGet: apiGet,
    apiPost: apiPost,
    escapeHtml: escapeHtml,
    getStoredLocality: getStoredLocality,
    setStoredLocality: setStoredLocality,
    updateHeaderLocalityUI: updateHeaderLocalityUI,
    getComparePair: getComparePair,
    setComparePair: setComparePair,
    addToCompare: addToCompare,
    isInCompare: isInCompare,
    getQueryParam: getQueryParam,
    formatCost: formatCost,
    formatRating: formatRating,
  };
})(window);
