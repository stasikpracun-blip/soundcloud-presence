chrome.runtime.onMessage.addListener((msg) => {
  fetch("http://127.0.0.1:47601/", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-SC-Presence": "1" },
    body: JSON.stringify(msg),
  }).catch(() => {}); // server.py не запущений
});
