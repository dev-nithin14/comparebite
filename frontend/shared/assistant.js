(function (global) {
  'use strict';

  var conversation = [];
  var root;
  var panel;
  var launcher;
  var messages;
  var input;
  var sendButton;
  var status;
  var isSending = false;

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  function appendMessage(text, kind) {
    var bubble = element('div', 'cb-assistant-message' + (kind ? ' cb-assistant-message--' + kind : ''), text);
    messages.appendChild(bubble);
    messages.scrollTop = messages.scrollHeight;
    return bubble;
  }

  function appendResults(parent, results) {
    (results || []).forEach(function (item) {
      var card = element('div', 'cb-assistant-result-card');
      card.appendChild(element('strong', '', item.name || 'Restaurant'));
      var details = [item.location, item.rate !== null && item.rate !== undefined ? '★ ' + global.CompareBite.formatRating(item.rate) : 'Rating unavailable'];
      if (item.approx_cost_for_two !== null && item.approx_cost_for_two !== undefined) {
        details.push(global.CompareBite.formatCost(item.approx_cost_for_two));
      }
      card.appendChild(element('span', '', details.filter(Boolean).join(' · ')));
      if (item.recommendation_reason) {
        card.appendChild(element('span', '', item.recommendation_reason));
      }
      if (item.data_source === 'OpenStreetMap') {
        card.appendChild(element(
          'span',
          'cb-assistant-source-note',
          'Community-mapped listing only; ratings/reviews are unavailable and current availability is unverified.'
        ));
        if (item.source_url) {
          var sourceLink = element('a', 'cb-assistant-source-link', 'OpenStreetMap record');
          sourceLink.href = item.source_url;
          sourceLink.target = '_blank';
          sourceLink.rel = 'noopener noreferrer';
          card.appendChild(sourceLink);
        }
      }
      parent.appendChild(card);
    });
  }

  function appendSources(parent, data) {
    if (!data.sources_count) return;
    var mode = data.retrieval_mode === 'keyword_fallback'
      ? 'keyword search'
      : data.retrieval_mode === 'semantic'
        ? 'semantic search'
        : data.retrieval_mode || 'dataset retrieval';
    parent.appendChild(element(
      'div',
      'cb-assistant-source-note',
      'Evidence: ' + data.sources_count + ' retrieved review(s), via ' + mode + '. This is a limited sample.'
    ));
    (data.sources || []).slice(0, 3).forEach(function (source) {
      var card = element('div', 'cb-assistant-result-card');
      card.appendChild(element('strong', '', 'Review rating: ' + (source.rating || 'Unrated')));
      card.appendChild(element('span', '', source.text || 'No review text available.'));
      parent.appendChild(card);
    });
  }

  function getActionUrl(action) {
    if (!action || typeof action !== 'object') return null;
    var params = new URLSearchParams();
    var target;

    if (action.type === 'discover' && action.filters && typeof action.filters === 'object') {
      target = '../discover-nearby/DiscoverNearby.html';
      ['location', 'q', 'cuisine', 'food_item', 'dietary_preference', 'meal_type', 'min_rating'].forEach(function (key) {
        var value = action.filters[key];
        if (typeof value === 'string' && value.trim()) params.set(key, value.trim());
      });
      if (action.filters.min_rating !== null && action.filters.min_rating !== undefined
        && Number.isFinite(Number(action.filters.min_rating))) {
        params.set('min_rating', Number(action.filters.min_rating).toFixed(1));
      }
      if (Number.isFinite(Number(action.filters.max_budget)) && action.filters.max_budget !== null) {
        params.set('max_budget', String(action.filters.max_budget));
      }
    } else if (action.type === 'compare' && action.restaurant_a && action.restaurant_b) {
      target = '../compare-restaurants/CompareRestaurants.html';
      if (action.restaurant_a.id) params.set('a', action.restaurant_a.id);
      if (action.restaurant_b.id) params.set('b', action.restaurant_b.id);
    } else {
      return null;
    }

    return target + (params.toString() ? '?' + params.toString() : '');
  }

  function appendAction(parent, action) {
    var url = getActionUrl(action);
    if (!url) return;
    var label = action.type === 'compare' ? 'Open this comparison' : 'Open filtered results';
    var button = element('button', 'cb-assistant-action', label);
    button.type = 'button';
    button.addEventListener('click', function () {
      global.location.href = url;
    });
    parent.appendChild(button);
  }

  function renderResponse(data) {
    if (!data || typeof data.message !== 'string') {
      appendMessage('The assistant returned an unexpected response. Please try again.');
      return;
    }
    var bubble = appendMessage(data.message);
    if (data.kind === 'search' && Array.isArray(data.results)) {
      appendResults(bubble, data.results);
    }
    if (data.kind === 'answer') appendSources(bubble, data);
    appendAction(bubble, data.action);
    messages.scrollTop = messages.scrollHeight;
  }

  async function sendMessage(rawMessage) {
    var message = String(rawMessage || '').trim();
    if (!message || isSending) return;

    isSending = true;
    launcher.disabled = true;
    sendButton.disabled = true;
    input.disabled = true;
    appendMessage(message, 'user');
    conversation.push({ role: 'user', content: message });
    var pending = appendMessage('Checking CompareBite data…', 'status');
    status.textContent = 'Assistant is responding';

    try {
      var data = await global.CompareBite.apiPost('/api/assistant', {
        message: message,
        history: conversation.slice(-6),
      });
      if (!data || typeof data.message !== 'string') {
        throw new Error('The assistant returned an unexpected response.');
      }
      conversation.push({ role: 'assistant', content: data.message });
      pending.remove();
      renderResponse(data);
    } catch (error) {
      pending.remove();
      appendMessage(error && error.message
        ? error.message
        : 'I could not complete that request. Please try again.', 'status');
    } finally {
      isSending = false;
      launcher.disabled = false;
      sendButton.disabled = false;
      input.disabled = false;
      status.textContent = 'Ask about restaurants, reviews, or the app';
      input.focus();
    }
  }

  function openAssistant(prompt) {
    panel.hidden = false;
    launcher.setAttribute('aria-expanded', 'true');
    if (typeof prompt === 'string' && prompt.trim()) input.value = prompt.trim();
    input.focus();
  }

  function mount() {
    if (!document.body || !global.CompareBite || document.getElementById('cb-assistant-root')) return;

    root = element('div');
    root.id = 'cb-assistant-root';
    launcher = element('button', 'cb-assistant-launcher');
    launcher.type = 'button';
    launcher.setAttribute('aria-controls', 'cb-assistant-panel');
    launcher.setAttribute('aria-expanded', 'false');
    launcher.setAttribute('aria-label', 'Open the CompareBite AI restaurant guide');
    var launcherIcon = element('span', 'material-symbols-outlined', 'forum');
    launcherIcon.setAttribute('aria-hidden', 'true');
    launcher.appendChild(launcherIcon);
    launcher.appendChild(element('span', '', 'Ask CompareBite'));

    panel = element('section', 'cb-assistant-panel');
    panel.id = 'cb-assistant-panel';
    panel.setAttribute('role', 'dialog');
    panel.setAttribute('aria-label', 'CompareBite AI restaurant guide');
    panel.hidden = true;

    var header = element('div', 'cb-assistant-header');
    var brand = element('div', 'cb-assistant-brand');
    var brandIcon = element('span', 'cb-assistant-brand-icon');
    var brandSymbol = element('span', 'material-symbols-outlined', 'restaurant');
    brandSymbol.setAttribute('aria-hidden', 'true');
    brandIcon.appendChild(brandSymbol);
    var brandCopy = element('div', 'cb-assistant-brand-copy');
    brandCopy.appendChild(element('strong', '', 'CompareBite Guide'));
    status = element('span', '', 'Ask about restaurants, reviews, or the app');
    brandCopy.appendChild(status);
    brand.appendChild(brandIcon);
    brand.appendChild(brandCopy);

    var closeButton = element('button', 'cb-assistant-close');
    closeButton.type = 'button';
    closeButton.setAttribute('aria-label', 'Close the assistant');
    var closeSymbol = element('span', 'material-symbols-outlined', 'close');
    closeSymbol.setAttribute('aria-hidden', 'true');
    closeButton.appendChild(closeSymbol);
    header.appendChild(brand);
    header.appendChild(closeButton);

    var suggestions = element('div', 'cb-assistant-suggestions');
    [
      'Find cafes in Indiranagar',
      'Best biryani in Koramangala',
      'Compare Mane Thindi and Bengaluru Coffee House',
      'What do reviews say about Toit?',
    ].forEach(function (prompt) {
      var suggestion = element('button', 'cb-assistant-suggestion', prompt);
      suggestion.type = 'button';
      suggestion.setAttribute('data-assistant-prompt', prompt);
      suggestions.appendChild(suggestion);
    });

    messages = element('div', 'cb-assistant-messages');
    messages.setAttribute('role', 'log');
    messages.setAttribute('aria-live', 'polite');
    appendMessage('Hi! I can help search the restaurant dataset, answer questions from retrieved reviews, or prepare a comparison. You will confirm before opening results.');

    var form = element('form', 'cb-assistant-form');
    input = element('textarea', 'cb-assistant-input');
    input.rows = 1;
    input.maxLength = 1000;
    input.placeholder = 'Ask about a dish, place, review, or feature…';
    input.setAttribute('aria-label', 'Message the CompareBite guide');
    sendButton = element('button', 'cb-assistant-send');
    sendButton.type = 'submit';
    sendButton.setAttribute('aria-label', 'Send message');
    var sendIcon = element('span', 'material-symbols-outlined', 'send');
    sendIcon.setAttribute('aria-hidden', 'true');
    sendButton.appendChild(sendIcon);
    form.appendChild(input);
    form.appendChild(sendButton);

    panel.appendChild(header);
    panel.appendChild(suggestions);
    panel.appendChild(messages);
    panel.appendChild(form);
    panel.appendChild(element(
      'div',
      'cb-assistant-footnote',
      'Bengaluru reviews are a limited dataset sample. Mysuru entries are map listings only; availability and distance are not verified.'
    ));
    root.appendChild(panel);
    root.appendChild(launcher);
    document.body.appendChild(root);

    launcher.addEventListener('click', function () {
      panel.hidden = !panel.hidden;
      launcher.setAttribute('aria-expanded', String(!panel.hidden));
      if (!panel.hidden) input.focus();
    });
    document.addEventListener('click', function (event) {
      var target = event.target;
      if (!target || typeof target.closest !== 'function') return;

      var promptButton = target.closest('[data-assistant-prompt]');
      if (promptButton) {
        event.preventDefault();
        openAssistant(promptButton.getAttribute('data-assistant-prompt'));
        return;
      }

      if (target.closest('[data-assistant-open]')) {
        event.preventDefault();
        openAssistant();
      }
    });
    closeButton.addEventListener('click', function () {
      panel.hidden = true;
      launcher.setAttribute('aria-expanded', 'false');
      launcher.focus();
    });
    form.addEventListener('submit', function (event) {
      event.preventDefault();
      var message = input.value;
      input.value = '';
      sendMessage(message);
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && !panel.hidden) {
        panel.hidden = true;
        launcher.setAttribute('aria-expanded', 'false');
        launcher.focus();
      }
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', mount);
  } else {
    mount();
  }
})(window);
