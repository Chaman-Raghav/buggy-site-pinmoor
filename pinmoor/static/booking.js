(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $, $$, esc } = F;

  F.pages.booking = async function () {
    const id = Number(F.params.get('id'));
    let b;

    function draw() {
      $('#bd-title').textContent = `Booking ${b.ref}`;
      $('#bd-status').innerHTML = F.status(b.status);
      $('#bd-car').textContent = `${b.car.model} (${b.car.class})`;
      $('#bd-facts').innerHTML = [
        ['Pick-up', `${F.when(b.start)}<br>${esc(b.from_name)}`], ['Return', `${F.when(b.end)}<br>${esc(b.to_name)}`],
        ['Length', F.plural(b.days, 'day')], ['Plate', esc(b.car.plate)], ['Cover', `${esc(b.cover_name)}<br>${F.gbp(b.excess)} excess`],
        ['Refundable deposit', F.gbp(b.deposit)],
      ].map(([k, v]) => `<div><dt>${k}</dt><dd>${v}</dd></div>`).join('');
      $('#bd-contact').innerHTML = [
        ['Booked by', b.contact.name], ['Phone', b.contact.phone], ['Email', b.contact.email], ['Licence', b.contact.licence], ['Main driver', b.driver],
      ].map(([k, v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('');
      $('#bd-lines').innerHTML = F.lines(b.lines.concat(b.charges));
      $('#bd-total').textContent = F.gbp(b.final);
      $('#bd-actions').hidden = b.status !== 'booked';
      $('#bd-change').hidden = !b.can_change;
      $('#bd-fee').hidden = b.status !== 'cancelled';
      $('#bd-fee').textContent = b.cancel_fee ? `Cancelled. Cancellation fee: ${F.gbp(b.cancel_fee)}.` : 'Cancelled free of charge.';
      $('#bd-invoice').hidden = !b.invoice;
      $('#bd-invoice').innerHTML = b.invoice ? `<a href="/invoice?id=${b.invoice}">See the invoice</a>` : '';
    }

    $('#bd-ics').addEventListener('click', () => {
      const day = (iso) => iso.slice(0, 10).replace(/-/g, '');
      const time = b.start.slice(11).replace(':', '') + '00';
      const text = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//Pinmoor Car Hire//EN', 'BEGIN:VEVENT', `UID:${b.ref}@pinmoor.test`,
        `DTSTAMP:${day(b.start)}T000000Z`, `DTSTART:${day(b.start)}T${time}`, `DTEND:${day(b.end)}T${time}`,
        `SUMMARY:Pinmoor hire ${b.ref}: ${b.car.model}`, `LOCATION:${b.from_name}`, 'END:VEVENT', 'END:VCALENDAR', ''].join('\r\n');
      const a = document.createElement('a');
      a.href = URL.createObjectURL(new Blob([text], { type: 'text/calendar' }));
      a.download = `${b.ref}.ics`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });

    $('#bd-cancel').addEventListener('click', () => {
      $('#bd-cancel-text').textContent = b.cancel_quote
        ? `Cancelling now costs ${F.gbp(b.cancel_quote)} (${b.cancel_share * 100}% of the booking total).`
        : 'Cancelling now is free.';
      $('#bd-cancel-dialog').returnValue = '';
      $('#bd-cancel-dialog').showModal();
    });
    $$('#bd-cancel-dialog button').forEach((x) => x.addEventListener('click', () => $('#bd-cancel-dialog').close(x.dataset.value)));
    $('#bd-cancel-dialog').addEventListener('close', async () => {
      if ($('#bd-cancel-dialog').returnValue !== 'cancel') return;
      const r = await F.api(`/api/bookings/${b.id}/cancel`, {});
      if (!r.ok) return F.say($('#bd-msg'), r.data.error || 'Could not cancel the booking.', 'error');
      b = r.data.booking;
      draw();
      F.say($('#bd-msg'), 'Booking cancelled.', 'success');
    });

    $('#bd-change').addEventListener('click', () => {
      $('#bd-from').value = b.start.slice(0, 10);
      $('#bd-to').value = b.end.slice(0, 10);
      F.times('#bd-from-time', b.start.slice(11));
      F.times('#bd-to-time', b.end.slice(11));
      F.say($('#bd-change-msg'), '');
      $('#bd-change-dialog').showModal();
    });
    $('#bd-change-dialog [data-value="back"]').addEventListener('click', () => $('#bd-change-dialog').close());
    $('#bd-change-dialog [data-value="save"]').addEventListener('click', async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      const r = await F.api(`/api/bookings/${b.id}/dates`, {
        from: `${$('#bd-from').value}T${$('#bd-from-time').value}`, to: `${$('#bd-to').value}T${$('#bd-to-time').value}`,
      });
      btn.disabled = false;
      if (!r.ok) return F.say($('#bd-change-msg'), r.data.error || 'Could not change the dates.', 'error');
      b = r.data.booking;
      draw();
      $('#bd-change-dialog').close();
      F.say($('#bd-msg'), 'Dates changed.', 'success');
    });

    const r = await F.api(`/api/bookings/${id}`);
    b = r.data.booking;
    draw();
    $('#bd-new').hidden = !F.params.get('new') || b.status !== 'booked';
    $('#loading').hidden = true;
    $('#booking').hidden = false;
  };
})();
