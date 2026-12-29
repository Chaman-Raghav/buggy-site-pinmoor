(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, esc } = F;

  F.pages.drivers = async function () {
    function draw(list) {
      $('#dr-list').innerHTML = list.map((d) => `<li data-id="${d.id}"><div><strong>${esc(d.name)}</strong>${d.main ? ' <span class="pill">You</span>' : ''}
        <p class="muted small">Age ${d.age} · Licence ${esc(d.licence)}<br>Held since ${F.date(d.since)} · expires ${F.date(d.expires)}</p></div>
        ${d.main ? '' : `<button type="button" class="link" data-remove="${d.id}">Remove</button>`}</li>`).join('');
    }
    $('#dr-list').addEventListener('click', async (e) => {
      const btn = e.target.closest('[data-remove]');
      if (!btn) return;
      btn.disabled = true;
      const r = await F.api(`/api/drivers/${btn.dataset.remove}/remove`, {});
      if (!r.ok) { btn.disabled = false; return F.toast(r.data.error || 'Could not remove the driver.', 'error'); }
      draw(r.data.drivers);
      F.toast('Driver removed.');
    });
    $('#dr-form').addEventListener('submit', async () => {
      const r = await F.api('/api/drivers', {
        name: $('#dr-name').value, born: $('#dr-born').value, licence: $('#dr-licence').value, since: $('#dr-since').value, expires: $('#dr-expires').value,
      });
      if (!r.ok) return F.say($('#dr-msg'), r.data.error || 'Could not add the driver.', 'error');
      draw(r.data.drivers);
      $('#dr-form').reset();
      F.say($('#dr-msg'), `${r.data.drivers[r.data.drivers.length - 1].name} added.`, 'success');
    });
    const r = await F.api('/api/drivers');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your drivers.', 'error');
    draw(r.data.drivers);
  };
})();
