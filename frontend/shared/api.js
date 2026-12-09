/* Shared API & state utilities for Elite19 – CompareBite */
(function (global) {
  'use strict';

  var isLocalHost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  var API_BASE = window.location.protocol === 'file:' || (isLocalHost && window.location.port && window.location.port !== '8000')
    ? 'http://127.0.0.1:8000'
    : '';

  var RETRY_DELAYS = [600, 1500];
  var FOOD_IMAGE_GROUPS = [
    {
      terms: ['dosa', 'south indian', 'north indian', 'indian', 'biryani', 'curry'],
      images: [
        'https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=960&q=82',
        'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=960&q=82',
      ],
    },
    {
      terms: ['pizza', 'italian', 'pasta'],
      images: ['https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?auto=format&fit=crop&w=960&q=82'],
    },
    {
      terms: ['burger', 'american', 'bbq'],
      images: ['https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=960&q=82'],
    },
    {
      terms: ['sushi', 'japanese', 'asian', 'chinese'],
      images: ['https://images.unsplash.com/photo-1579871494447-9811cf80d66c?auto=format&fit=crop&w=960&q=82'],
    },
    {
      terms: ['salad', 'healthy', 'mediterranean'],
      images: ['https://images.unsplash.com/photo-1546069901-ba9599a7e63c?auto=format&fit=crop&w=960&q=82'],
    },
    {
      terms: ['coffee', 'cafe', 'tea'],
      images: ['https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=960&q=82'],
    },
    {
      terms: ['dessert', 'ice cream', 'bakery', 'cake', 'sweet'],
      images: ['https://images.unsplash.com/photo-1578985545062-69928b1d9587?auto=format&fit=crop&w=960&q=82'],
    },
  ];

  function getFoodImage(value) {
    var text = String(value || '').toLowerCase();
    var hash = 0;
    for (var i = 0; i < text.length; i++) {
      hash = (hash * 31 + text.charCodeAt(i)) | 0;
    }

    var group = FOOD_IMAGE_GROUPS.find(function (item) {
      return item.terms.some(function (term) { return text.indexOf(term) !== -1; });
    });
    var images = group ? group.images : FOOD_IMAGE_GROUPS[(hash >>> 0) % FOOD_IMAGE_GROUPS.length].images;
    return images[(hash >>> 0) % images.length];
  }

  function apiUrl(path) {
    return API_BASE + path;
  }

  function wait(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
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
    for (var attempt = 0; attempt <= RETRY_DELAYS.length; attempt++) {
      var resp;
      try {
        resp = await fetch(apiUrl(path));
      } catch (error) {
        if (attempt === RETRY_DELAYS.length) throw error;
        await wait(RETRY_DELAYS[attempt]);
        continue;
      }

      if (resp.ok) return resp.json();
      if ([502, 503, 504].indexOf(resp.status) !== -1 && attempt < RETRY_DELAYS.length) {
        await wait(RETRY_DELAYS[attempt]);
        continue;
      }

      var detail = 'Request failed (' + resp.status + ')';
      try {
        var errJson = await resp.json();
        if (errJson && errJson.detail) detail = errJson.detail;
      } catch (e) {}
      throw new Error(detail);
    }
    throw new Error('The request could not be completed.');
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

  function getCurrentLocality() {
    return new Promise(function (resolve, reject) {
      if (!navigator.geolocation) {
        reject(new Error('Location is unavailable. Use a secure HTTPS connection or enter a locality manually.'));
        return;
      }

      navigator.geolocation.getCurrentPosition(
        async function (position) {
          try {
            var params = new URLSearchParams({
              format: 'jsonv2',
              lat: String(position.coords.latitude),
              lon: String(position.coords.longitude),
              zoom: '16',
              addressdetails: '1',
            });
            var response;
            try {
              response = await fetch('https://nominatim.openstreetmap.org/reverse?' + params.toString(), {
                headers: { 'Accept-Language': 'en' },
                referrerPolicy: 'strict-origin-when-cross-origin',
              });
            } catch (error) {
              throw new Error('Could not reach OpenStreetMap. Enter a locality manually.');
            }
            if (!response.ok) {
              throw new Error('OpenStreetMap could not look up this location. Enter a locality manually.');
            }

            var result = await response.json();
            var address = result && result.address;
            var locality = address && (
              address.neighbourhood
              || address.suburb
              || address.quarter
              || address.city_district
              || address.residential
              || address.town
              || address.city
              || address.village
              || address.municipality
            );
            if (typeof locality !== 'string' || !locality.trim()) {
              throw new Error('No nearby locality was found. Enter a locality manually.');
            }
            resolve(locality.trim());
          } catch (error) {
            reject(error);
          }
        },
        function (error) {
          var message = error && error.code === 1
            ? 'Location permission was denied. Enter a locality manually.'
            : error && error.code === 3
              ? 'Location lookup timed out. Try again or enter a locality manually.'
              : 'Unable to get your location. Enter a locality manually.';
          reject(new Error(message));
        },
        { enableHighAccuracy: false, timeout: 12000, maximumAge: 60000 }
      );
    });
  }

  function attachMobileNav() {
    var header = document.querySelector('header');
    if (!header) return;
    var nav = header.querySelector('nav');
    if (!nav) return;

    var existingBtn = document.getElementById('mobile-menu-toggle');
    if (existingBtn) return;

    var rightBox = header.querySelector('div.flex.items-center.gap-gutter-sm');
    if (!rightBox) return;

    var btn = document.createElement('button');
    btn.id = 'mobile-menu-toggle';
    btn.type = 'button';
    btn.setAttribute('aria-label', 'Toggle navigation');
    btn.setAttribute('aria-controls', 'mobile-nav-drawer');
    btn.setAttribute('aria-expanded', 'false');
    btn.className = 'cb-mobile-menu-toggle';
    btn.innerHTML = '<span class="material-symbols-outlined text-title-lg" aria-hidden="true">menu</span>';

    var drawer = document.createElement('nav');
    drawer.id = 'mobile-nav-drawer';
    drawer.className = 'cb-mobile-nav-drawer';
    drawer.hidden = true;
    drawer.innerHTML = nav.innerHTML;
    drawer.querySelectorAll('a').forEach(function (a) {
      a.removeAttribute('class');
    });

    btn.addEventListener('click', function () {
      drawer.hidden = !drawer.hidden;
      btn.setAttribute('aria-expanded', String(!drawer.hidden));
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !drawer.hidden) {
        drawer.hidden = true;
        btn.setAttribute('aria-expanded', 'false');
        btn.focus();
      }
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
    getFoodImage: getFoodImage,
    getCurrentLocality: getCurrentLocality,
  };
})(window);
