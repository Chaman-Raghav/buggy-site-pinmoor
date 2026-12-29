(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, $$, esc } = F;

  const EMPTY = { booked: 'No upcoming bookings.', out: 'No cars on hire.', completed: 'No past hires.', cancelled: 'No cancelled bookings.' };

  F.pages.bookings = async function () {
    const r = await F.api('/api/bookings');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your bookings.', 'error');
    const all = r.data.bookings;
    const counts = {
      booked: all.filter((b) => b.status !== 'completed' && b.status !== 'out').length,
      out: all.filter((b) => b.status === 'out').length,
      completed: all.filter((b) => b.status === 'completed').length,
      cancelled: all.filter((b) => b.status === 'cancelled').length,
    };
    function show(tab) {
      $$('[data-tab]').forEach((t) => t.setAttribute('aria-selected', String(t.dataset.tab === tab)));
      $('#bo-list').innerHTML = all.filter((b) => b.status === tab).map((b) => `<li data-id="${b.id}"><div><strong><a href="/booking?id=${b.id}">${esc(b.ref)}</a></strong> · ${esc(b.car.model)}
        <p class="muted small">${F.when(b.start)} to ${F.when(b.end)}<br>${esc(b.from_name)}</p></div>
        <div>${F.status(b.status)} <strong>${F.gbp(b.final)}</strong></div></li>`).join('') || `<li class="muted">${EMPTY[tab]}</li>`;
    }
    $$('[data-tab]').forEach((t) => {
      t.textContent += ` (${counts[t.dataset.tab]})`;
      t.addEventListener('click', () => show(t.dataset.tab));
    });
    show('booked');
  };
})();
