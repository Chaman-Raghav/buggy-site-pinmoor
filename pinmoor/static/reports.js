(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.reports = async function () {
    let seq = 0;
    async function load() {
      const mine = ++seq;
      const r = await F.api('/api/reports?' + new URLSearchParams({ status: $('#rp-status').value }));
      if (mine !== seq) return;
      if (!r.ok) return F.toast(r.data.error || 'Could not load the reports.', 'error');
      $('#rp-months').innerHTML = r.data.months.map((m) => `<div class="tile"><p class="tile-label">${F.month(m.month)}</p><p class="tile-value">${F.gbp(m.total)}</p><p class="tile-note">${F.plural(m.hires, 'hire')}</p></div>`).join('');
      $('#rp-rows').innerHTML = r.data.rows.map((b) => `<tr><td>${esc(b.ref)}</td><td>${esc(b.customer)}</td><td>${esc(b.car)}</td><td>${esc(b.branch)}</td><td>${F.when(b.start)}</td><td>${F.when(b.end)}</td>
        <td>${F.status(b.status)}</td><td class="num">${F.gbp(b.total)}</td></tr>`).join('') || '<tr><td colspan="8" class="muted">No bookings.</td></tr>';
    }
    $('#rp-status').addEventListener('change', load);
    $('#rp-csv').addEventListener('click', () => { location.href = '/api/reports.csv?' + new URLSearchParams({ status: $('#rp-status').value }); });
    await load();
  };
})();
