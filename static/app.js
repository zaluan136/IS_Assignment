// Presentation only. Authorization and validation remain on the server.
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', () => {
    const button = form.querySelector('button[type=submit], button:not([type])');
    if (button) { button.disabled = true; button.textContent = 'Đang xử lý...'; }
  });
});
document.querySelectorAll('[data-attendance-all]').forEach(button => {
  button.addEventListener('click', () => {
    const form = button.closest('form');
    form.querySelectorAll('input[type="radio"][value="present"]').forEach(input => { input.checked = true; });
  });
});
