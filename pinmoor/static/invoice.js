(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $ } = F;

  F.pages.invoice = async function () {
    const id = Number(F.params.get('id'));
    function draw(d) {
      const i = d.invoice;
      $('#iv-title').textContent = `Invoice ${i.number}`;
      $('#iv-status').innerHTML = F.status(i.status);
      $('#iv-about').textContent = `${F.date(i.issued)} · ${d.booking.ref} · ${d.booking.car.model}, ${F.day(d.booking.start.slice(0, 10))} to ${F.day(d.booking.end.slice(0, 10))}`;
      $('#iv-lines').innerHTML = F.lines(i.lines);
      $('#iv-total').textContent = F.gbp(i.total);
      $('#iv-vat').textContent = F.gbp(i.total * 0.2);
      $('#iv-pay').hidden = i.status === 'paid';
    }
    $('#iv-pay').addEventListener('click', async () => {
      $('#iv-pay').disabled = true;
      const r = await F.api(`/api/invoices/${id}/pay`, {});
      $('#iv-pay').disabled = false;
      if (!r.ok) return F.say($('#iv-msg'), r.data.error || 'Could not take the payment.', 'error');
      draw(r.data);
      F.say($('#iv-msg'), 'Paid. Thank you.', 'success');
    });
    const r = await F.api(`/api/invoices/${id}`);
    if (!r.ok) { $('#loading').textContent = r.data.error || 'Could not load the invoice.'; return; }
    draw(r.data);
    $('#loading').hidden = true;
    $('#invoice').hidden = false;
  };
})();
