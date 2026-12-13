window.csrfFetch = (url, options = {}) => {
  const token = document.querySelector('meta[name="csrf-token"]')?.content;
  return fetch(url, {
    ...options,
    headers: {
      ...(options.headers || {}),
      'X-CSRFToken': token
    }
  });
};
