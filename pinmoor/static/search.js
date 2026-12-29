(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, $$, esc } = F;

  const BRANCHES = ['Pinmoor Central', 'Pinmoor Airport', 'Harrow Quay', 'Eastfell'];

  F.pages.search = async function () {
    let last = null;
    let page = 1;
    let seq = 0;

    function card(c) {
      const q = new URLSearchParams({ car: c.id, from: last.from, to: last.to, return: last.return });
      return `<article class="card car" data-car="${c.id}"><p class="eyebrow">${esc(c.class)}</p><h3>${esc(c.model)}</h3>
        <p class="muted small">${c.seats} seats · <span data-gearbox>${esc(c.gearbox)}</span> · £${c.rate} a day</p>
        <p class="car-price">${F.gbp(c.price)}</p><p class="muted small">Hire charge for ${F.plural(c.days, 'day')}, before extras and fees</p>
        <a class="btn" href="/book?${esc(q)}">Choose</a></article>`;
    }
    const query = () => ({
      branch: $('#se-branch').value, return: $('#se-return').value,
      from: `${$('#se-from').value}T${$('#se-from-time').value}`, to: `${$('#se-to').value}T${$('#se-to-time').value}`,
      class: $('#se-class').value, seats: $('#se-seats').value, gearbox: $('#se-gearbox').value,
    });
    async function search() {
      if (!$('#se-from').value || !$('#se-to').value) return F.say($('#se-msg'), 'Choose the pick-up and return dates.', 'error');
      const asked = query();
      const mine = ++seq;
      const r = await F.api('/api/search?' + new URLSearchParams(asked));
      if (mine !== seq) return;
      if (!r.ok) {
        $('#se-count').textContent = 'No results';
        $('#se-cars').innerHTML = '';
        $('#se-more').hidden = true;
        return F.say($('#se-msg'), r.data.error || 'Could not search.', 'error');
      }
      last = asked;
      page = 1;
      F.say($('#se-msg'), '');
      $('#se-count').textContent = r.data.count ? `${F.plural(r.data.count, 'car')} available` : 'No cars available for those dates';
      $('#se-cars').innerHTML = r.data.cars.map(card).join('');
      $('#se-more').hidden = !r.data.more;
    }
    $('#se-form').addEventListener('submit', search);
    $('#se-more').addEventListener('click', async () => {
      $('#se-more').disabled = true;
      const mine = seq;
      page += 1;
      const { branch, from, to, seats } = last;
      const r = await F.api('/api/search?' + new URLSearchParams({ branch, return: last.return, from, to, seats, class: last.class, page }));
      $('#se-more').disabled = false;
      if (mine !== seq) return;
      if (!r.ok) return F.toast(r.data.error || 'Could not load more cars.', 'error');
      $('#se-cars').insertAdjacentHTML('beforeend', r.data.cars.map(card).join(''));
      $('#se-more').hidden = $$('#se-cars .car').length >= parseInt($('#se-count').textContent, 10);
    });

    const options = BRANCHES.map((b, i) => `<option value="${i + 1}">${b}</option>`).join('');
    $('#se-branch').innerHTML = options;
    $('#se-return').innerHTML = options;
    $('#se-branch').addEventListener('change', () => { $('#se-return').value = $('#se-branch').value; });
    F.times('#se-from-time', '10:00');
    F.times('#se-to-time', '10:00');
    const me = await F.api('/api/me');
    if (!me.ok) return F.toast('Could not load the page.', 'error');
    const today = me.data.today;
    $('#se-from').min = F.addDays(today, 1);
    $('#se-to').min = F.addDays(today, 1);
    $('#se-from').value = F.addDays(today, 2);
    $('#se-to').value = F.addDays(today, 5);
    await search();
  };
})();
