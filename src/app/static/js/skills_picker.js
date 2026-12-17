// Checkbox chips + custom-skill entry for the opportunity editor (no libraries).
(function () {
  'use strict';
  const allowed = /^[A-Za-z0-9\u00C0-\u024F\u0600-\u06FF\s+#./-]+$/;
  const hasLetter = /[A-Za-z\u00C0-\u024F\u0600-\u06FF]/;

  document.querySelectorAll('[data-skills-picker]').forEach(function (picker) {
    const hidden = picker.parentElement.querySelector('input[name="required_skills"]');
    const search = picker.querySelector('.skill-search');
    const checkboxes = Array.from(picker.querySelectorAll('[data-skill-checkbox]'));
    const chipArea = picker.querySelector('[data-selected-skills]');
    const count = picker.parentElement.querySelector('[data-skills-count]');
    const customInput = picker.querySelector('#custom_skill');
    const addButton = picker.querySelector('[data-add-skill]');
    if (!hidden || !chipArea || !count) return;
    const max = Number(picker.getAttribute('data-max-skills')) || 15;
    let selected = hidden.value.split(',').map(function (s) { return s.trim(); }).filter(Boolean);

    function titleCase(value) {
      return value.toLowerCase() === value || value.toUpperCase() === value
        ? value.replace(/\b\w/g, function (ch) { return ch.toUpperCase(); })
        : value;
    }
    function find(value) {
      return selected.findIndex(function (s) { return s.toLowerCase() === value.toLowerCase(); });
    }
    function sync() {
      hidden.value = selected.join(', ');
      chipArea.textContent = '';
      selected.forEach(function (skill) {
        const chip = document.createElement('span');
        chip.className = 'skill-chip';
        chip.setAttribute('data-skill', skill);
        chip.appendChild(document.createTextNode(skill));
        const remove = document.createElement('button');
        remove.type = 'button';
        remove.className = 'skill-chip-remove';
        remove.setAttribute('aria-label', 'Remove ' + skill);
        remove.textContent = '\u00d7';
        remove.addEventListener('click', function () {
          selected = selected.filter(function (s) { return s !== skill; });
          sync();
        });
        chip.appendChild(remove);
        chipArea.appendChild(chip);
      });
      checkboxes.forEach(function (box) {
        box.checked = find(box.value) !== -1;
      });
      count.textContent = selected.length + ' of ' + max + ' selected';
      count.classList.toggle('at-limit', selected.length >= max);
    }
    function add(value) {
      const clean = value.trim().replace(/\s+/g, ' ');
      if (!clean || clean.length < 2 || clean.length > 40 || !allowed.test(clean) || !hasLetter.test(clean)) return false;
      if (find(clean) !== -1 || selected.length >= max) return false;
      const known = checkboxes.find(function (box) { return box.value.toLowerCase() === clean.toLowerCase(); });
      selected.push(known ? known.value : titleCase(clean));
      sync();
      return true;
    }

    checkboxes.forEach(function (box) {
      box.addEventListener('change', function () {
        if (box.checked) {
          add(box.value);
          if (find(box.value) === -1) box.checked = false;
        } else {
          const index = find(box.value);
          if (index !== -1) {
            selected.splice(index, 1);
            sync();
          }
        }
      });
    });
    if (search) {
      search.addEventListener('input', function () {
        const term = search.value.trim().toLowerCase();
        picker.querySelectorAll('.skill-option').forEach(function (label) {
          label.hidden = term !== '' && label.textContent.toLowerCase().indexOf(term) === -1;
        });
      });
    }
    if (addButton && customInput) {
      addButton.addEventListener('click', function () {
        if (add(customInput.value)) customInput.value = '';
      });
      customInput.addEventListener('keydown', function (event) {
        if (event.key === 'Enter') {
          event.preventDefault();
          if (add(customInput.value)) customInput.value = '';
        }
      });
    }
    sync();
  });
})();
