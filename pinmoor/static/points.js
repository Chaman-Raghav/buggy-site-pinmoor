(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.points = async function () {
    function draw(d) {
      $('#pt-balance').textContent = F.num(d.balance);
      $('#pt-history').innerHTML = d.history.map((h) => `<li><div>${esc(h.label)}<p class="muted small">${F.date(h.date)}</p></div><strong>${h.points > 0 ? '+' : ''}${F.num(h.points)}</strong></li>`).join('');
      $('#pt-vouchers').innerHTML = d.vouchers.map((v) => `<li><div><span class="code">${esc(v.code)}</span><p class="muted small">${F.date(v.date)}</p></div><strong>£${v.value}</strong></li>`).join('') || '<li class="muted">No vouchers yet.</li>';
    }
    $('#pt-form').addEventListener('submit', async () => {
      const points = Number($('#pt-amount').value.replace(/,/g, ''));
      if (!Number.isInteger(points) || points <= 0) return F.say($('#pt-msg'), 'Enter how many points to use.', 'error');
      const r = await F.api('/api/points', { points });
      if (!r.ok) return F.say($('#pt-msg'), r.data.error || 'Could not use your points.', 'error');
      draw(r.data);
      F.say($('#pt-msg'), `Voucher ${r.data.vouchers[0].code} is ready: £${r.data.vouchers[0].value}.`, 'success');
    });
    const r = await F.api('/api/points');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your points.', 'error');
    draw(r.data);
  };
})();
