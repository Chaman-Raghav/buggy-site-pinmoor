(function () {
  'use strict';

  const F = window.Pinmoor;
  const { $ } = F;

  F.pages.settings = async function () {
    $('#st-contact').addEventListener('submit', async () => {
      const r = await F.api('/api/settings/contact', { email: $('#st-email').value, phone: $('#st-phone').value });
      F.say($('#st-contact-msg'), r.ok ? 'Contact details saved.' : r.data.error || 'Could not save.', r.ok ? 'success' : 'error');
    });
    $('#st-messages').addEventListener('submit', async () => {
      const r = await F.api('/api/settings/messages', { reminders: $('#st-reminders').checked, news: $('#st-news').checked });
      F.say($('#st-messages-msg'), r.ok ? 'Message choices saved.' : r.data.error || 'Could not save.', r.ok ? 'success' : 'error');
    });
    $('#st-password').addEventListener('submit', async () => {
      const r = await F.api('/api/password', { current: $('#st-current').value, new: $('#st-new').value });
      F.say($('#st-password-msg'), r.ok ? 'Password changed.' : r.data.error || 'Could not change it.', r.ok ? 'success' : 'error');
      if (r.ok) $('#st-password').reset();
    });
    const r = await F.api('/api/settings');
    if (!r.ok) return F.toast(r.data.error || 'Could not load your settings.', 'error');
    $('#st-email').value = r.data.email;
    $('#st-phone').value = r.data.phone;
    $('#st-reminders').checked = r.data.reminders;
    $('#st-news').checked = r.data.news;
  };
})();
