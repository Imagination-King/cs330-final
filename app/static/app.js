(function () {
  var html = document.documentElement;

  // --- Light / dark toggle -------------------------------------------------------
  var themeButton = document.getElementById('theme-toggle');
  if (themeButton) {
    themeButton.addEventListener('click', function () {
      var current = html.getAttribute('data-theme') ||
        (window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
      var next = current === 'dark' ? 'light' : 'dark';
      html.setAttribute('data-theme', next);
      try { localStorage.setItem('theme', next); } catch (e) {}
    });
  }

  // --- List view: show/hide columns (initial state is set in <head>) --------------
  var columnBoxes = document.querySelectorAll('input[data-col]');
  columnBoxes.forEach(function (box) {
    box.checked = !html.classList.contains('hide-' + box.dataset.col);
    box.addEventListener('change', function () {
      html.classList.toggle('hide-' + box.dataset.col, !box.checked);
      var hidden = [];
      columnBoxes.forEach(function (b) { if (!b.checked) hidden.push(b.dataset.col); });
      try { localStorage.setItem('hiddenCols', JSON.stringify(hidden)); } catch (e) {}
    });
  });

  // --- Filters: apply as soon as a dropdown or checkbox changes -------------------
  var filters = document.getElementById('filters');
  if (filters) {
    filters.querySelectorAll('select, input[type=checkbox]').forEach(function (el) {
      el.addEventListener('change', function () { filters.requestSubmit(); });
    });
  }

  // --- Detail modal -----------------------------------------------------------------
  var dialog = document.getElementById('detail-modal');
  var body = document.getElementById('detail-body');

  function openDetail(url) {
    fetch(url, { headers: { 'X-Modal': '1' } })
      .then(function (res) {
        if (!res.ok) throw new Error('HTTP ' + res.status);
        return res.text();
      })
      .then(function (markup) {
        body.innerHTML = markup;
        body.scrollTop = 0;
        if (!dialog.open) dialog.showModal();
      })
      .catch(function () { window.location.href = url; });  // fall back to the full page
  }

  document.addEventListener('click', function (ev) {
    if (!dialog) return;
    var link = ev.target.closest('a[data-detail]');
    var plain = ev.button === 0 && !ev.metaKey && !ev.ctrlKey && !ev.shiftKey && !ev.altKey;
    if (link && plain) {
      ev.preventDefault();
      openDetail(link.href);
    } else if (ev.target.closest('[data-close]')) {
      dialog.close();
    } else if (ev.target === dialog) {   // click on the dimmed backdrop
      dialog.close();
    }
  });
})();
