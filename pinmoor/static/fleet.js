(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.fleet = async function () {
    let page = 1;
    let pages = 1;
    let seq = 0;
    let timer;

    function draw(d) {
      page = d.page;
      pages = d.pages;
      $('#fl-count').textContent = F.plural(d.count, 'car');
      $('#fl-rows').innerHTML = d.rows.map((c) => `<tr data-id="${c.id}"><td>${esc(c.plate)}</td><td>${esc(c.model)}</td><td>${esc(c.class)}</td><td>${esc(c.branch)}</td>
        <td class="num">${F.num(c.odometer)}</td><td>${F.status(c.status)}</td></tr>`).join('') || '<tr><td colspan="6" class="muted">No cars match.</td></tr>';
      $('#fl-page').textContent = `Page ${page} of ${pages}`;
      $('#fl-prev').disabled = page <= 1;
      $('#fl-next').disabled = page >= pages;
      $('#mb-list').innerHTML = d.blocks.map((x) => `<li data-id="${x.id}"><div><strong>${esc(x.label)}</strong><p class="muted small">${F.day(x.from)} to ${F.day(x.to)} · ${esc(x.reason)}</p></div>
        <button type="button" class="link" data-remove="${x.id}">Remove</button></li>`).join('') || '<li class="muted">Nothing planned.</li>';
    }
    async function load(to) {
      const mine = ++seq;
      const r = await F.api('/api/fleet?' + new URLSearchParams({ q: $('#fl-q').value, status: $('#fl-status').value, page: to }));
      if (mine !== seq) return null;
      if (!r.ok) { F.toast(r.data.error || 'Could not load the fleet.', 'error'); return null; }
      draw(r.data);
      return r.data;
    }
    $('#fl-q').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => load(1), 200); });
    $('#fl-status').addEventListener('change', () => load(1));
    $('#fl-prev').addEventListener('click', () => load(page - 1));
    $('#fl-next').addEventListener('click', () => load(page + 1));
    $('#mb-list').addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-remove]');
      if (!btn) return;
      btn.disabled = true;
      const r = await F.api(`/api/fleet/blocks/${btn.dataset.remove}/remove`, {});
      if (!r.ok) return F.toast(r.data.error || 'Could not remove it.', 'error');
      await load(page);
    });
    $('#mb-form').addEventListener('submit', async () => {
      const r = await F.api('/api/fleet/blocks', { car: $('#mb-car').value, from: $('#mb-from').value, to: $('#mb-to').value, reason: $('#mb-reason').value });
      if (!r.ok) return F.say($('#mb-msg'), r.data.error || 'Could not add the maintenance.', 'error');
      const label = $('#mb-car').selectedOptions[0].textContent;
      await load(page);
      $('#mb-reason').value = '';
      F.say($('#mb-msg'), `${label} is off the road for those days.`, 'success');
    });
    const d = await load(1);
    if (!d) return;
    $('#mb-car').innerHTML = d.cars.map((c) => `<option value="${c.id}">${esc(c.label)}</option>`).join('');
  };
})();
