// Reusable show/hide password control + live strength guide (no libraries).
(function () {
  'use strict';
  const specials = "!@#$%^&*()_+-=[]{};':\",.<>/?\\|`~";

  document.querySelectorAll('[data-password-field]').forEach(function (wrapper) {
    const input = wrapper.querySelector('input[type="password"], input[type="text"]');
    const button = wrapper.querySelector('[data-password-toggle]');
    if (!input || !button) return;

    // Always start hidden, including after a browser restores the form.
    input.type = 'password';
    button.setAttribute('aria-label', 'Show password');
    button.setAttribute('aria-pressed', 'false');
    button.title = 'Show password';
    const eye = button.querySelector('.icon-eye');
    const eyeOff = button.querySelector('.icon-eye-off');
    if (eye) eye.hidden = false;
    if (eyeOff) eyeOff.hidden = true;

    button.addEventListener('click', function () {
      const showing = input.type === 'text';
      input.type = showing ? 'password' : 'text';
      const label = showing ? 'Show password' : 'Hide password';
      button.setAttribute('aria-label', label);
      button.setAttribute('aria-pressed', String(!showing));
      button.title = label;
      if (eye) eye.hidden = !showing;
      if (eyeOff) eyeOff.hidden = showing;
      input.focus();
    });

    const list = wrapper.querySelector('[data-strength-list]');
    if (!list) return;
    const checks = {
      length: function (v) { return v.length >= 8; },
      case: function (v) { return /[A-Z]/.test(v) && /[a-z]/.test(v); },
      digit: function (v) { return /\d/.test(v); },
      special: function (v) { return Array.from(specials).some(function (ch) { return v.indexOf(ch) !== -1; }); },
    };
    function update() {
      const value = input.value || '';
      Object.keys(checks).forEach(function (key) {
        const item = list.querySelector('[data-check="' + key + '"]');
        if (!item) return;
        const met = checks[key](value);
        item.classList.toggle('met', met);
        item.setAttribute('aria-current', met ? 'true' : 'false');
      });
    }
    input.addEventListener('input', update);
    update();
  });
})();
