(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.offers = async function () {
    const r = await F.api('/api/offers');
    if (!r.ok) return F.toast(r.data.error || 'Could not load the offers.', 'error');
    $('#of-rows').innerHTML = r.data.offers.map((o) => `<tr><td><span class="code">${esc(o.code)}</span></td><td>${esc(o.about)}</td>
      <td>${F.plural(o.min_days, 'day')}</td><td>${F.date(o.ends)}${o.ended ? ' <span class="pill pill-cancelled">Ended</span>' : ''}</td></tr>`).join('');
  };
})();
