/* Shared API & state utilities for CompareBite */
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

  function createAutocomplete(input, menu, onSelect, emptyMessage, showAllOnFocus) {
    var options = [];
    var filterOptions = true;
    var message = '';
    var showAll = false;

    function hide() {
      menu.hidden = true;
      input.setAttribute('aria-expanded', 'false');
    }

    function render() {
      menu.textContent = '';
      var query = input.value.trim().toLowerCase();
      var visibleOptions = filterOptions && query && !showAll
        ? options.filter(function (option) {
          return (option.label + ' ' + option.detail).toLowerCase().indexOf(query) !== -1;
        })
        : options;

      if (message) {
        var messageEl = document.createElement('div');
        messageEl.className = 'cb-autocomplete-message';
        messageEl.setAttribute('role', 'status');
        messageEl.textContent = message;
        menu.appendChild(messageEl);
      } else if (!visibleOptions.length) {
        if (emptyMessage && options.length) {
          var emptyEl = document.createElement('div');
          emptyEl.className = 'cb-autocomplete-message';
          emptyEl.setAttribute('role', 'status');
          emptyEl.textContent = emptyMessage;
          menu.appendChild(emptyEl);
        } else {
          hide();
          return;
        }
      } else {
        visibleOptions.forEach(function (option) {
          var button = document.createElement('button');
          button.type = 'button';
          button.className = 'cb-autocomplete-option';
          button.setAttribute('role', 'option');
          button.setAttribute('aria-selected', 'false');

          var label = document.createElement('span');
          label.className = 'cb-autocomplete-label';
          label.textContent = option.label;
          button.appendChild(label);

          if (option.detail) {
            var detail = document.createElement('span');
            detail.className = 'cb-autocomplete-detail';
            detail.textContent = option.detail;
            button.appendChild(detail);
          }

          button.addEventListener('click', function () {
            input.value = option.value;
            hide();
            input.focus();
            hide();
            onSelect(option);
          });
          menu.appendChild(button);
        });
      }

      menu.hidden = false;
      input.setAttribute('aria-expanded', 'true');
    }

    input.setAttribute('role', 'combobox');
    input.setAttribute('aria-autocomplete', 'list');
    input.setAttribute('aria-haspopup', 'listbox');
    input.setAttribute('aria-controls', menu.id);
    input.setAttribute('aria-expanded', 'false');
    menu.setAttribute('role', 'listbox');

    input.addEventListener('focus', function () {
      showAll = !!showAllOnFocus;
      render();
    });
    input.addEventListener('input', function () {
      showAll = false;
      render();
    });
    input.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        hide();
      } else if (event.key === 'ArrowDown' && !menu.hidden) {
        var firstOption = menu.querySelector('.cb-autocomplete-option');
        if (firstOption) {
          event.preventDefault();
          firstOption.focus();
        }
      }
    });
    menu.addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        hide();
        input.focus();
        return;
      }
      if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;

      var buttons = Array.from(menu.querySelectorAll('.cb-autocomplete-option'));
      var currentIndex = buttons.indexOf(document.activeElement);
      var nextIndex = event.key === 'ArrowDown'
        ? Math.min(currentIndex + 1, buttons.length - 1)
        : Math.max(currentIndex - 1, 0);
      if (buttons[nextIndex]) {
        event.preventDefault();
        buttons[nextIndex].focus();
      }
    });
    document.addEventListener('click', function (event) {
      if (!input.contains(event.target) && !menu.contains(event.target)) hide();
    });
    document.addEventListener('focusin', function (event) {
      if (!input.contains(event.target) && !menu.contains(event.target)) hide();
    });

    return {
      setOptions: function (items, shouldFilter) {
        options = (items || []).map(function (item) {
          return {
            value: String(item.value || ''),
            label: String(item.label || item.value || ''),
            detail: String(item.detail || ''),
          };
        });
        filterOptions = shouldFilter !== false;
        message = '';
        if (document.activeElement === input) render();
        else hide();
      },
      showMessage: function (text) {
        options = [];
        message = String(text || '');
        if (document.activeElement === input) render();
        else hide();
      },
      hide: hide,
    };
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

  function injectMotionAssets() {
    if (!document.getElementById('cb-motion-css')) {
      var link = document.createElement('link');
      link.id = 'cb-motion-css';
      link.rel = 'stylesheet';
      link.href = '../shared/motion.css?v=2';
      document.head.appendChild(link);
    }
    if (!document.getElementById('cb-scroll-progress')) {
      var bar = document.createElement('div');
      bar.id = 'cb-scroll-progress';
      document.body.appendChild(bar);
      window.addEventListener('scroll', function () {
        var docH = document.documentElement.scrollHeight - window.innerHeight;
        var pct = docH > 0 ? Math.min(100, (window.scrollY / docH) * 100) : 0;
        bar.style.width = pct.toFixed(1) + '%';
      }, { passive: true });
    }
    if (!document.getElementById('cb-ambient-bg')) {
      var bg = document.createElement('div');
      bg.id = 'cb-ambient-bg';
      bg.innerHTML = '<div class="cb-orb cb-orb-1"></div><div class="cb-orb cb-orb-2"></div>';
      document.body.insertBefore(bg, document.body.firstChild);
    }
    if (!document.getElementById('cb-cuisine-ticker')) {
      var header = document.querySelector('header');
      if (header && header.parentNode) {
        var ticker = document.createElement('div');
        ticker.id = 'cb-cuisine-ticker';
        var items = '<span>🍽️ 12,137+ Zomato Restaurants</span><span>★ 30,670+ Customer Reviews</span><span>• South Indian &amp; Masala Dosa</span><span>• North Indian &amp; Biryani</span><span>• Cafe &amp; Filter Coffee</span><span>• Side-by-Side 4-Dimension Comparison</span><span>• Customer-Reported Drawbacks</span><span>• Most Mentioned Food Leaderboard</span>';
        ticker.innerHTML = '<div class="cb-ticker-track">' + items + items + '</div>';
        header.parentNode.insertBefore(ticker, header.nextSibling);
      }
    }
  }

  function attachCardTilt(el) {
    if (el.dataset.cbTilt) return;
    el.dataset.cbTilt = '1';
    el.addEventListener('mousemove', function (e) {
      var rect = el.getBoundingClientRect();
      var x = (e.clientX - rect.left) / rect.width - 0.5;
      var y = (e.clientY - rect.top) / rect.height - 0.5;
      el.style.transform = 'perspective(700px) rotateX(' + (-y * 4).toFixed(2) + 'deg) rotateY(' + (x * 4).toFixed(2) + 'deg) translateY(-4px)';
    });
    el.addEventListener('mouseleave', function () {
      el.style.transform = '';
    });
  }

  function observeReveals() {
    var targets = document.querySelectorAll('main section, main article');
    if (!('IntersectionObserver' in window)) {
      targets.forEach(function (el) { el.classList.add('cb-visible'); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add('cb-visible');
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.06 });

    function register(el, idx) {
      if (el.dataset.cbObserved) return;
      el.dataset.cbObserved = '1';
      el.classList.add('cb-reveal');
      el.style.animationDelay = Math.min(idx * 45, 270) + 'ms';
      io.observe(el);
      if (el.tagName === 'ARTICLE' || el.matches('a.rounded-lg')) {
        attachCardTilt(el);
      }
    }

    targets.forEach(register);

    var mainEl = document.querySelector('main');
    if (mainEl && 'MutationObserver' in window) {
      var mo = new MutationObserver(function () {
        mainEl.querySelectorAll('article, section').forEach(register);
      });
      mo.observe(mainEl, { childList: true, subtree: true });
    }
  }

  function attachBackButton() {
    if (window.location.pathname.indexOf('HomePage.html') !== -1) return;
    var header = document.querySelector('header');
    if (!header || document.getElementById('cb-back-btn')) return;
    var container = header.querySelector('.mx-auto');
    if (!container) return;

    var btn = document.createElement('button');
    btn.id = 'cb-back-btn';
    btn.type = 'button';
    btn.setAttribute('aria-label', 'Go back to previous page');
    btn.className = 'inline-flex items-center gap-gutter-xs rounded border border-light-outline-variant bg-light-surface-container-lowest px-gutter-sm py-gutter-xs font-label text-label-md text-light-on-surface hover:bg-light-surface-container-low shrink-0';
    btn.innerHTML = '<span class="material-symbols-outlined text-title-md" aria-hidden="true">arrow_back</span><span class="hidden sm:inline">Back</span>';
    btn.addEventListener('click', function () {
      if (window.history.length > 1) {
        window.history.back();
      } else {
        window.location.href = '../home/HomePage.html';
      }
    });
    container.insertBefore(btn, container.firstChild);
  }

  document.addEventListener('DOMContentLoaded', function () {
    injectMotionAssets();
    attachBackButton();
    updateHeaderLocalityUI(getStoredLocality());
    attachMobileNav();
    observeReveals();
  });

  function getFoodImageUrl(foodName) {
    var q = (foodName || '').toLowerCase();
    var map = [
      [['cake', 'pastry', 'cupcake', 'cheesecake', 'tiramisu', 'red velvet'], 'https://images.unsplash.com/photo-1578985545062-69928b1d9587?auto=format&fit=crop&w=240&q=80'],
      [['brownie', 'chocolate', 'lava'], 'https://images.unsplash.com/photo-1606313564200-e75d5e30476c?auto=format&fit=crop&w=240&q=80'],
      [['ice cream', 'gelato', 'sundae', 'kulfi', 'falooda'], 'https://images.unsplash.com/photo-1563805042-7684c019e1cb?auto=format&fit=crop&w=240&q=80'],
      [['waffle', 'pancake', 'crepe'], 'https://images.unsplash.com/photo-1562376552-0d160a2f238d?auto=format&fit=crop&w=240&q=80'],
      [['pizza', 'margherita', 'pepperoni'], 'https://images.unsplash.com/photo-1513104890138-7c749659a591?auto=format&fit=crop&w=240&q=80'],
      [['burger', 'sliders'], 'https://images.unsplash.com/photo-1568901346375-23c9450c58cd?auto=format&fit=crop&w=240&q=80'],
      [['pasta', 'spaghetti', 'alfredo', 'arrabbiata', 'penne', 'lasagna'], 'https://images.unsplash.com/photo-1621996346565-e3dbc646d9a9?auto=format&fit=crop&w=240&q=80'],
      [['biryani', 'pulao', 'fried rice'], 'https://images.unsplash.com/photo-1563379091339-03b21ab4a4f8?auto=format&fit=crop&w=240&q=80'],
      [['dosa', 'idli', 'vada', 'uttapam', 'tiffin'], 'https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=240&q=80'],
      [['noodles', 'chowmein', 'hakka', 'ramen', 'pad thai'], 'https://images.unsplash.com/photo-1585032226651-759b368d7246?auto=format&fit=crop&w=240&q=80'],
      [['momos', 'dumpling', 'dimsum'], 'https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?auto=format&fit=crop&w=240&q=80'],
      [['sandwich', 'sub', 'toast', 'panini'], 'https://images.unsplash.com/photo-1528735602780-2552fd46c7af?auto=format&fit=crop&w=240&q=80'],
      [['fries', 'nachos', 'wings'], 'https://images.unsplash.com/photo-1576107232684-1279f390859f?auto=format&fit=crop&w=240&q=80'],
      [['coffee', 'cappuccino', 'latte', 'espresso', 'mocha'], 'https://images.unsplash.com/photo-1509042239860-f550ce710b93?auto=format&fit=crop&w=240&q=80'],
      [['tea', 'chai', 'matcha'], 'https://images.unsplash.com/photo-1544787219-7f47ccb76574?auto=format&fit=crop&w=240&q=80'],
      [['shake', 'smoothie', 'mojito', 'juice', 'lassi'], 'https://images.unsplash.com/photo-1572490122747-3968b75cc699?auto=format&fit=crop&w=240&q=80'],
      [['chicken', 'tandoori', 'tikka', 'kebab', 'butter chicken', 'curry', 'paneer', 'naan', 'roti', 'paratha', 'thali', 'dal'], 'https://images.unsplash.com/photo-1585937421612-70a008356fbe?auto=format&fit=crop&w=240&q=80'],
      [['salad', 'bowl', 'soup'], 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?auto=format&fit=crop&w=240&q=80'],
    ];
    for (var i = 0; i < map.length; i++) {
      var keys = map[i][0];
      for (var j = 0; j < keys.length; j++) {
        if (q.indexOf(keys[j]) !== -1) return map[i][1];
      }
    }
    return 'https://images.unsplash.com/photo-1504674900247-0877df9cc836?auto=format&fit=crop&w=240&q=80';
  }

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
    createAutocomplete: createAutocomplete,
  };
})(window);
