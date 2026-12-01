// Presentation only. Authorization and validation remain on the server.
document.querySelectorAll('form').forEach(form => {
  form.addEventListener('submit', () => {
    const button = form.querySelector('button');
    if (button) { button.disabled = true; button.textContent = 'Đang xử lý...'; }
  });
});
