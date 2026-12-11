if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/studio-worker.js").catch(() => {});
}
