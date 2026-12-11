"use strict";

window.manuscriptTransfer = (() => {
  const lifetime = 10 * 60 * 1000;

  function transaction(operation) {
    return new Promise((resolve, reject) => {
      const opening = indexedDB.open("taijianicu-transfers", 1);
      opening.onupgradeneeded = () => {
        opening.result.createObjectStore("pending").createIndex("expires", "expires");
      };
      opening.onerror = () => reject(opening.error);
      opening.onsuccess = () => {
        const db = opening.result;
        const tx = db.transaction("pending", "readwrite");
        const store = tx.objectStore("pending");
        const expired = store.index("expires").openKeyCursor(IDBKeyRange.upperBound(Date.now()));
        expired.onsuccess = () => {
          const cursor = expired.result;
          if (!cursor) return;
          store.delete(cursor.primaryKey);
          cursor.continue();
        };
        let result = null;
        operation(store, (value) => { result = value; });
        tx.oncomplete = () => { db.close(); resolve(result); };
        tx.onabort = () => { db.close(); reject(tx.error); };
      };
    });
  }

  function write(target, book) {
    const token = Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) => n.toString(16).padStart(2, "0")).join("");
    return transaction((store, setResult) => {
      store.add({ book, target, expires: Date.now() + lifetime }, token);
      setResult(token);
    });
  }

  function take(target, token) {
    return transaction((store, setResult) => {
      const request = store.get(token);
      request.onsuccess = () => {
        const entry = request.result;
        if (entry?.target === target && entry.expires > Date.now()) {
          store.delete(token);
          setResult(entry.book);
        }
      };
    });
  }
  return { write, take };
})();
