// Mobile menu and search toggles. No dependencies.
(function () {
  function toggle(btn, el, focusSel) {
    if (!btn || !el) return;
    btn.addEventListener('click', function () {
      var open = btn.getAttribute('aria-expanded') !== 'true';
      btn.setAttribute('aria-expanded', String(open));
      if (el.hasAttribute('hidden') || el.dataset.toggle === 'hidden') { el.hidden = !open; el.dataset.toggle = 'hidden'; }
      else { el.classList.toggle('is-open', open); }
      document.body.classList.toggle(el.id + '-open', open);
      if (open && focusSel) { var f = el.querySelector(focusSel); if (f) f.focus(); }
    });
  }
  toggle(document.querySelector('.menu-toggle'), document.getElementById('site-nav'));
  toggle(document.querySelector('.search-toggle'), document.getElementById('site-search'), 'input');
})();
