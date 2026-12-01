document.querySelectorAll('.exercise-favorite').forEach(button => {
  button.addEventListener('click', async () => {
    button.disabled = true;
    try {
      const saved = button.getAttribute('aria-pressed') === 'true';
      const result = await sendJSON('/exercises/favorites/' + encodeURIComponent(button.dataset.slug), saved ? 'DELETE' : 'PUT', {});
      button.setAttribute('aria-pressed', String(result.saved));
      button.textContent = result.saved ? 'Remove favorite' : 'Save favorite';
      if (!result.saved && new URLSearchParams(location.search).get('saved') === '1') location.reload();
    } catch (error) { alert(error.message); }
    finally { button.disabled = false; }
  });
});
