(function () {
  "use strict";

  const layers = new WeakMap();
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const tau = Math.PI * 2;
  const wrap = (value) => value - Math.floor(value);

  function season(node) {
    const chapter = node.chapter_number;
    if (node.ending) {
      const code = node.ending.ending_code;
      if (code === "hl_ending_true_120" || node.ending.tier === "bad") return "snow";
      if (/一舟|渡口|泛舟/.test(node.ending.title)) return "lanterns";
      if (/花|春色|海棠|迎亲|同春/.test(node.ending.title)) return "petals";
      return node.ending.tier === "true" ? "fireflies" : "gold";
    }
    if (node.converges_to_node_id) return chapter === 109 ? "rain" : "gold";
    if ([81, 88, 101, 102, 113].includes(chapter)) return "petals";
    if ([85, 90, 107, 114, 117].includes(chapter)) return "fireflies";
    if ([87, 100].includes(chapter)) return "lanterns";
    if ([83, 84, 86, 97, 98, 111, 112].includes(chapter)) return "rain";
    if ([116, 119, 120].includes(chapter)) return "snow";
    return "gold";
  }

  const petal = new Path2D("M0 0 C-10 -6 -10 -18 -4 -16 Q0 -14 3 -18 C10 -18 9 -5 0 0Z");
  const fold = new Path2D("M0 0 Q-4 -8 3 -18 C10 -18 9 -5 0 0Z");

  function draw(ctx, kind, particles, t, w, h) {
    ctx.clearRect(0, 0, w, h);
    const wind = 16 * Math.sin(0.58 * t) + 7 * Math.sin(1.3 * t);
    for (const { x, y, z, phase } of particles) {
      const wave = Math.sin(t * 1.7 + phase);
      ctx.globalAlpha = 0.2 + 0.6 * z;
      if (kind === "petals" || kind === "snow") {
        // Closer flakes traverse the same depth of field faster.
        const px = wrap(x + (t * 25 + wind + 14 * wave) * z / (w + 48)) * (w + 48) - 24;
        const py = wrap(y + (t * 56 + 7 * Math.sin(t * 2 + phase)) * z / (h + 48)) * (h + 48) - 24;
        if (kind === "snow") {
          ctx.fillStyle = "#ecf4ff";
          ctx.beginPath();
          ctx.arc(px, py, 2.6 * z, 0, tau);
          ctx.fill();
        } else {
          ctx.save();
          ctx.translate(px, py);
          ctx.rotate(phase + wave * 1.3 + t * 0.55);
          ctx.scale(z * Math.cos(t * 2.5 + phase), z);
          ctx.fillStyle = "#ef8795";
          ctx.fill(petal);
          ctx.fillStyle = "#ffd7cc";
          ctx.fill(fold);
          ctx.restore();
        }
      } else if (kind === "rain") {
        // A single clock ties each streak to its impact, then its expanding ring.
        const fall = y + t * (0.48 + z * 0.48);
        const u = wrap(fall) / 0.6;
        const px = wrap(x + Math.floor(fall) * 0.618) * w;
        const py = h * (0.53 + z * 0.43);
        ctx.strokeStyle = "#cee5fa";
        ctx.lineWidth = 0.45 + z * 0.7;
        ctx.beginPath();
        if (u < 1) {
          const distance = py * (1 - u) * (1 + 0.17 * u);
          const drift = 0.15 + wind / 400;
          ctx.globalAlpha *= 0.46;
          ctx.moveTo(px + drift * distance, py - distance);
          ctx.lineTo(px + drift * (distance + 32 * z), py - distance - 32 * z);
        } else {
          const radius = (u - 1) * 42 * z;
          ctx.globalAlpha *= 0.65 * (1 - (u - 1) * 1.5);
          ctx.ellipse(px, py, radius, radius * 0.21, 0, 0, tau);
        }
        ctx.stroke();
      } else {
        const river = kind === "lanterns";
        const firefly = kind === "fireflies";
        const position = wrap(x + (river ? t * 13 : t * 6 + 22 * wave) * z / (w + 60));
        const px = river ? w * (0.34 + position * 0.66) : position * (w + 60) - 30;
        const py = river ? h * (0.56 + z * 0.33) + wave * 1.5
          : firefly ? h * (0.48 + (y - 0.5) * 0.45) + 31 * Math.cos(phase + 0.74 * t)
          : wrap(y - t * 19 * z / h) * h;
        const r = (river ? 9 : firefly ? 2.4 : 1.8) * z;
        ctx.globalAlpha *= firefly ? 0.55 + wave * 0.44 : 0.83 + wave * 0.15;
        if (river) ctx.globalAlpha *= Math.min(1, position * 8, (1 - position) * 8);
        if (river || firefly) {
          const size = r * (river ? 3.6 : 7);
          const halo = ctx.createRadialGradient(px, py, 0, px, py, size);
          halo.addColorStop(0, firefly ? "#deff7e" : "#ffac35");
          halo.addColorStop(1, "#ffbf4100");
          ctx.fillStyle = halo;
          ctx.fillRect(px - size, py - size, size * 2, size * 2);
        }
        ctx.fillStyle = "#fff6bd";
        ctx.beginPath();
        ctx.ellipse(px, py, river ? r * 0.28 : r, r, 0, 0, tau);
        ctx.fill();
        if (river) {
          ctx.fillStyle = "#fd9956";
          ctx.beginPath();
          ctx.ellipse(px, py + r * 0.66, r, r * 0.4, 0, 0, tau);
          ctx.fill();
          for (let i = 0; i < 8; i++) {
            ctx.globalAlpha *= 0.88;
            const shift = Math.sin(t * 3.4 + phase + i * 2);
            ctx.fillRect(px + r * (shift * 0.43 - 0.6), py + r * (1.3 + i * 0.45), r * (1.2 + shift), z);
          }
        }
      }
    }
    ctx.globalAlpha = 1;
  }

  window.honglouAtmosphere = function (canvas, node, enabled = true, media) {
    if (!canvas) return;
    const indoors = /hl-opening-(dawn|return|chess|sickbed)\.webp$/.test(media?.image_url || "");
    const kind = enabled && !indoors && node && node.ambience_preset !== "silent" ? season(node) : null;
    const old = layers.get(canvas);
    if (old?.kind === kind) return;
    old?.stop();
    if (!kind) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const count = { petals: 32, rain: 92, snow: 116, gold: 47, fireflies: 28, lanterns: 9 }[kind];
    const particles = Array.from({ length: count }, () => ({
      x: Math.random(), y: Math.random(), z: 0.25 + Math.random() * 0.75, phase: Math.random() * tau,
    })).sort((a, b) => a.z - b.z);
    let frame, last, w, h;
    let time = 0;
    function tick(now) {
      frame = requestAnimationFrame(tick);
      const elapsed = now - last;
      if (elapsed < 32) return;
      last = now;
      time += Math.min(elapsed, 100) / 1000;
      draw(ctx, kind, particles, time, w, h);
    }
    function sync() {
      cancelAnimationFrame(frame);
      w = canvas.clientWidth;
      h = canvas.clientHeight;
      if (!w || !h || document.hidden || motion.matches) {
        ctx.resetTransform();
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        return;
      }
      const scale = Math.min(devicePixelRatio, 1.5, 1600 / w, 1200 / h);
      canvas.width = Math.round(w * scale);
      canvas.height = Math.round(h * scale);
      ctx.setTransform(scale, 0, 0, scale, 0, 0);
      last = performance.now();
      draw(ctx, kind, particles, time, w, h);
      frame = requestAnimationFrame(tick);
    }
    const observer = new ResizeObserver(sync);
    observer.observe(canvas);
    document.addEventListener("visibilitychange", sync);
    motion.addEventListener("change", sync);
    layers.set(canvas, {
      kind,
      stop() {
        observer.disconnect();
        document.removeEventListener("visibilitychange", sync);
        motion.removeEventListener("change", sync);
        cancelAnimationFrame(frame);
        ctx.resetTransform();
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        layers.delete(canvas);
      },
    });
    sync();
  };
})();
