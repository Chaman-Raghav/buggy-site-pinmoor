(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.staff = async function () {
    let data;
    let picked = null;

    const row = (b, place, when, action, label) => `<tr data-id="${b.id}"><td>${esc(b.ref)}</td><td>${esc(b.customer)}</td><td>${esc(b.car)}</td><td>${esc(place)}</td><td>${F.when(when)}</td>
      <td><button type="button" class="btn btn-small" data-${action}="${b.id}">${label}</button></td></tr>`;
    function draw() {
      $('#sd-pickups').innerHTML = data.pickups.map((b) => row(b, b.from_name, b.start, 'pickup', 'Hand over')).join('') || '<tr><td colspan="6" class="muted">No more pick-ups today.</td></tr>';
      $('#sd-out').innerHTML = data.out.map((b) => row(b, b.to_name, b.end, 'return', 'Take back')).join('') || '<tr><td colspan="6" class="muted">No cars are out.</td></tr>';
      $('#gc-invoice').innerHTML = data.invoices.map((i) => `<option value="${i.id}">${esc(i.number)} · ${esc(i.customer)} · ${F.gbp(i.total)}</option>`).join('') || '<option value="">No invoices are due</option>';
    }
    const whole = (sel) => { const v = $(sel).value.replace(/,/g, '').trim(); return /^\d+$/.test(v) ? Number(v) : null; };

    $('#sd-pickups').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pickup]');
      if (!btn) return;
      picked = data.pickups.find((b) => String(b.id) === btn.dataset.pickup);
      $('#pu-about').textContent = `${picked.ref} · ${picked.customer} · ${picked.car}`;
      $('#pu-odometer').value = picked.odometer;
      $('#pu-licence').checked = false;
      F.say($('#pu-msg'), '');
      $('#pu-dialog').showModal();
    });
    $('#sd-out').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-return]');
      if (!btn) return;
      picked = data.out.find((b) => String(b.id) === btn.dataset.return);
      $('#rt-about').textContent = `${picked.ref} · ${picked.customer} · ${picked.car}. Due ${F.when(picked.end)}. Out at ${F.num(picked.odometer_out)} miles, ${picked.tank}-litre tank.`;
      $('#rt-date').value = data.today;
      $('#rt-time').value = picked.end.slice(11);
      $('#rt-odometer').value = '';
      $('#rt-fuel').value = '8';
      $('#rt-damage').value = '0';
      $('#rt-note').value = '';
      F.say($('#rt-msg'), '');
      $('#rt-dialog').showModal();
    });
    $('#pu-dialog [data-value="back"]').addEventListener('click', () => $('#pu-dialog').close());
    $('#rt-dialog [data-value="back"]').addEventListener('click', () => $('#rt-dialog').close());
    $('#pu-dialog [data-value="save"]').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      const r = await F.api(`/api/desk/${picked.id}/pickup`, { odometer: whole('#pu-odometer'), licence_checked: $('#pu-licence').checked });
      btn.disabled = false;
      if (!r.ok) return F.say($('#pu-msg'), r.data.error || 'Could not hand over the car.', 'error');
      data = r.data;
      draw();
      $('#pu-dialog').close();
      $('#sd-result').hidden = true;
      F.say($('#sd-msg'), `${picked.ref} is out on hire.`, 'success');
    });
    $('#rt-dialog [data-value="save"]').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      const damage = Number($('#rt-damage').value || 0);
      if (Number.isNaN(damage)) return F.say($('#rt-msg'), 'Enter the damage charge as a number.', 'error');
      btn.disabled = true;
      const r = await F.api(`/api/desk/${picked.id}/return`, {
        returned: `${$('#rt-date').value}T${$('#rt-time').value}`, odometer: whole('#rt-odometer'), fuel: Number($('#rt-fuel').value), damage, note: $('#rt-note').value,
      });
      btn.disabled = false;
      if (!r.ok) return F.say($('#rt-msg'), r.data.error || 'Could not take the car back.', 'error');
      data = r.data;
      draw();
      $('#rt-dialog').close();
      const d = data.result;
      F.say($('#sd-msg'), `${d.ref} is back.`, 'success');
      $('#sd-result').innerHTML = `<h2>${esc(d.ref)}: extra charges</h2><dl class="facts"><div><dt>Miles driven</dt><dd>${F.num(d.miles)}</dd></div>${F.lines(d.charges)}</dl>
        <p class="muted small">${d.charges.length ? 'Added to' : 'Nothing extra to pay on'} invoice ${esc(d.invoice)}.</p>`;
      $('#sd-result').hidden = false;
    });
    $('#gc-form').addEventListener('submit', async () => {
      const amount = Number($('#gc-amount').value);
      if (!(amount > 0)) return F.say($('#gc-msg'), 'Enter an amount.', 'error');
      const r = await F.api('/api/desk/credit', { invoice: $('#gc-invoice').value, amount, reason: $('#gc-reason').value });
      if (!r.ok) return F.say($('#gc-msg'), r.data.error || 'Could not give the credit.', 'error');
      data = r.data;
      draw();
      $('#gc-form').reset();
      F.say($('#gc-msg'), `${F.gbp(amount)} credited. ${data.credited} is now ${F.gbp(data.total)}.`, 'success');
    });

    $('#rt-fuel').innerHTML = [8, 7, 6, 5, 4, 3, 2, 1, 0].map((n) => `<option value="${n}">${n === 8 ? 'Full' : n === 0 ? 'Empty' : `${n}/8`}</option>`).join('');
    const r = await F.api('/api/desk');
    if (!r.ok) return F.toast(r.data.error || 'Could not load the branch desk.', 'error');
    data = r.data;
    draw();
  };
})();
