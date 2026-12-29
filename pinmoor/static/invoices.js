(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.invoices = async function () {
    const r = await F.api('/api/invoices');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your invoices.', 'error');
    const list = r.data.invoices;
    $('#in-due').textContent = F.gbp(list.reduce((sum, i) => sum + i.total, 0));
    $('#in-rows').innerHTML = list.map((i) => `<tr><td><a href="/invoice?id=${i.id}">${esc(i.number)}</a></td><td>${esc(i.ref)}</td><td>${F.date(i.issued)}</td>
      <td>${F.status(i.status)}</td><td class="num">${F.gbp(i.total)}</td></tr>`).join('');
  };
})();
