(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.book = async function () {
    let promo = '';
    let seq = 0;

    const body = () => ({
      car: F.params.get('car'), from: F.params.get('from'), to: F.params.get('to'), return: F.params.get('return'),
      driver: Number($('#bk-driver').value) || 1, child_seats: Number($('#bk-seats').value), satnav: $('#bk-satnav').checked,
      extra_driver: $('#bk-extra').checked, roof_box: $('#bk-roof').checked, cover: $('input[name="cover"]:checked').value, promo,
    });
    function draw(q) {
      $('#bk-car').textContent = `${q.car.model} (${q.car.class})`;
      $('#bk-about').textContent = `${q.car.seats} seats · ${q.car.gearbox} · ${F.plural(q.days, 'rental day')}`;
      $('#bk-from').textContent = `${F.when(q.start)}, ${q.from_name}`;
      $('#bk-to').textContent = `${F.when(q.end)}, ${q.to_name}`;
      $('#bk-driver').innerHTML = q.drivers.map((d) => `<option value="${d.id}"${d.id === q.driver ? ' selected' : ''}>${esc(d.name)}</option>`).join('');
      $('#bk-lines').innerHTML = F.lines(q.lines);
      $('#bk-total').textContent = F.gbp(q.total);
      $('#bk-deposit').textContent = F.gbp(q.deposit);
    }
    async function price() {
      const mine = ++seq;
      $('#bk-confirm').disabled = true;
      const r = await F.api('/api/quote', body());
      if (mine !== seq) return null;
      $('#bk-confirm').disabled = !r.ok;
      if (r.ok) draw(r.data);
      return r;
    }
    async function update() {
      const r = await price();
      if (r) F.say($('#bk-msg'), r.ok ? '' : r.data.error || 'Could not price this hire.', 'error');
    }
    $('#bk-form').addEventListener('change', update);
    $('#bk-promo-form').addEventListener('submit', async () => {
      const before = promo;
      promo = $('#bk-promo').value.trim();
      const r = await price();
      if (!r) return;
      if (r.ok) return F.say($('#bk-promo-msg'), promo ? `Offer ${promo} added.` : 'No offer added.', 'success');
      F.say($('#bk-promo-msg'), r.data.error || 'Could not add that offer.', 'error');
      promo = before;
      await update();
    });
    $('#bk-confirm').addEventListener('click', async () => {
      $('#bk-confirm').disabled = true;
      const r = await F.api('/api/bookings', body());
      if (r.ok) {
        location.href = `/booking?id=${r.data.id}&new=1`;
        return;
      }
      $('#bk-confirm').disabled = false;
      F.say($('#bk-msg'), r.data.error || 'Could not book this car.', 'error');
    });

    const r = F.params.get('car') ? await price() : { ok: false, data: { error: 'Choose a car and dates first.' } };
    $('#loading').hidden = true;
    if (!r.ok) {
      $('#bk-problem-text').textContent = r.data.error || 'Could not load this car.';
      $('#bk-problem').hidden = false;
      return;
    }
    $('#book').hidden = false;
  };
})();
