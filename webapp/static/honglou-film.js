// The reader owns story state. Each cut here is keyed to the manuscript's projected artwork.
window.honglouFilm = (() => {
  "use strict";
  const parts = ["opening", "start", "end", "altered", "garden", "winding", "late", "echoes", "origins", "codas"];
  const vow = "hl_flag_mushi_vow";
  const kept = "hl_flag_kept_handkerchief";
  const hearth = "hl_flag_return_hearth";
  const pivots = [84, 89, 102, 105];
  const stem = url => (url || "").split("/").pop().split(".")[0];
  const isMain = node => node.node_id === "root" || node.node_id.startsWith("node_hl_ch");
  const movie = name => "/static/theater/hl-film-" + name + ".webm";
  const voice = key => "/static/theater/hl-voice-" + key.replace("@", "-") + ".ogg";
  const clock = ms => Math.floor(ms / 60000) + ":" + String(Math.floor(ms / 1000) % 60).padStart(2, "0");
  const clamp = (n, max) => Math.min(max, Math.max(0, n));
  const get = (key, fallback = {}) => {
    try { return JSON.parse(localStorage.getItem(key)) || fallback; } catch { return fallback; }
  };
  const put = (key, value) => {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch {}
  };

  let loading;
  async function load() {
    const file = async name => {
      const res = await fetch("/static/honglou-" + name + ".json");
      if (!res.ok) throw new Error(name);
      return res.json();
    };
    const [decisions, clips, audio, ...scripts] = await Promise.all(
      ["decisions", "clips", "film-audio", ...parts.map(p => "film-" + p)].map(file)
    );
    return { decisions, clips, audio, lines: Object.assign({}, ...scripts) };
  }

  function decision(node, flags, decisions) {
    const version = flags.has(vow) || flags.has(kept) ? "@south" : flags.has(hearth) ? "@hearth" : "";
    return decisions[node.node_id + version] || decisions[node.node_id];
  }

  function scenes(source, node, flags, ending, data) {
    let elapsed = 0;
    const reel = [];
    function add(key, beat, label = beat.label, detail = "") {
      const rows = data.lines[key];
      if (!rows) return;
      const times = data.audio[key] || [0];
      if (times.length === 1) {
        for (const row of rows) times.push(times.at(-1) + Math.max(2400, row.split("|")[1].length * 230));
      }
      const duration = times.at(-1);
      const cuts = (data.clips[key] || []).map(([name, cue, length, focus]) => {
        const start = cue < 0 ? Math.max(0, duration + cue) : cue;
        const end = data.focus && !start ? duration : Math.min(start + length, duration);
        return { name, start, end, focus };
      });
      reel.push({
        key, label, detail, media: beat.media, paragraph: beat.start_paragraph,
        rows, times, duration, cuts, start: elapsed,
      });
      elapsed += duration;
    }

    const origin = flags.has(vow) ? (flags.has(kept) ? "both" : "vow") : "kept";
    const beats = node.beats || [];
    const keys = beats.map(b => stem(b.media.image_url));
    // A prose insertion can split a beat. Keep the closing shot last, and play its dialogue only once.
    const used = new Set();
    for (const [i, beat] of beats.entries()) {
      const key = keys[i];
      if (used.has(key) || (key === keys.at(-1) && i !== beats.length - 1)) continue;
      used.add(key);
      if (key.startsWith("hl-south-")) add(key + "@" + origin, beat);
      add(key, beat);
      if (i === 0) {
        for (const e of source.nodes[node.node_id].butterfly_echoes || []) {
          if (!e.passage || !flags.has(e.flag_id)) continue;
          const chapter = e.flag_id.split("_").pop();
          const earlier = source.nodes["node_hl_interlude_" + chapter];
          add(e.flag_id, { media: earlier.media, start_paragraph: 1 }, e.title, "前缘 · 第" + chapter + "回");
        }
      }
    }
    if (ending) {
      const code = ending.ending_code;
      const alternate = data.lines[code + "@alt"];
      const key = alternate?.map(t => t.split("|")[1]).join("") === ending.epilogue ? code + "@alt" : code;
      add(key, { media: ending, start_paragraph: beats.at(-1)?.start_paragraph || 0 }, ending.title, "尾声");
    }
    return reel;
  }

  const icons = {
    start: "M6 4.5 19 12 6 19.5Z",
    pause: "M8 5v14m8-14v14",
    back: "m14 5-7 7 7 7",
    prev: "M5 5v14m14-14L8 12l11 7Z",
    next: "M19 5v14M5 5l11 7-11 7Z",
    skip: "m4 6 6 6-6 6m9-12 6 6-6 6",
    exit: "m6 6 12 12m0-12L6 18",
    map: "M5 4h4v4H5zM15 16h4v4h-4zM5 16h4v4H5zM7 8v8m0-5h7q3 0 3 3v2",
    book: "M3 5q5-2 9 1 4-3 9-1v14q-5-2-9 1-4-3-9-1ZM12 6v14",
    full: "M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5",
    sound: "M3 9h4l5-4v14l-5-4H3ZM16 9q3 3 0 6m3-9q5 6 0 12",
    mute: "M3 9h4l5-4v14l-5-4H3Zm13 0 6 6m0-6-6 6",
    replay: "M4 4v6h6M4 10a8.5 8.5 0 1 1 .5 5.5",
  };
  const icon = name => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[name]}"/></svg>`;
  const button = (cmd, label, glyph = cmd, show = false) =>
    `<button type="button" data-do="${cmd}" aria-label="${label}" title="${label}">${icon(glyph)}${show ? "<span>" + label + "</span>" : ""}</button>`;

  function stage() {
    const panel = document.createElement("dialog");
    panel.className = "hl-film";
    panel.setAttribute("aria-label", "红楼梦互动电影");
    panel.innerHTML = `
      <div class="hf-screen" aria-hidden="true">
        <img alt=""><img alt=""><canvas></canvas><video playsinline muted preload="auto"></video>
      </div>
      <div class="hf-wash"></div>
      <div class="hf-intro">
        <div class="hf-kicker">后四十回</div>
        <h1>红楼梦<small>续</small></h1>
        <div class="hf-start">
          <button data-do="begin">${icon("start")}<span>入梦</span></button>
          <button data-do="map">${icon("map")}章回与命运</button>
          <button data-do="read">${icon("book")}阅读全本</button>
        </div>
        <div class="hf-resume"></div>
      </div>
      <header class="hf-top">
        <div class="hf-now">${button("back", "回到片头")}<div><b></b><span></span></div></div>
        <nav>
          ${button("map", "命运图", "map", true)}${button("read", "原文", "book", true)}
          ${button("sound", "静音")}${button("full", "全屏")}
        </nav>
      </header>
      <div class="hf-slate"><span></span><strong></strong></div>
      <div class="hf-feedback" role="status"></div>
      <div class="hf-dialogue" aria-live="polite" aria-atomic="true"><span></span><p></p></div>
      <footer class="hf-bar">
        <div class="hf-seek"><div></div><input type="range" min="0" step="100" value="0" aria-label="本幕进度"><output hidden></output></div>
        <div class="hf-transport">
          ${button("prev", "上一句")}${button("play", "暂停", "pause")}${button("next", "下一句")}
          <time></time>
          <button data-do="speed" title="切换播放速度">1×</button>
          <button data-do="dub" aria-pressed="true">配音</button>
          <button data-do="skip"><span>抉择</span>${icon("skip")}</button>
        </div>
      </footer>
      <section class="hf-pick">
        <div class="hf-kind"></div><h2></h2>
        <div class="hf-actions"></div>
        <div class="hf-pick-tools">
          ${button("review", "回看", "replay", true)}
          <button data-do="timer"></button>
        </div>
      </section>
      <section class="hf-atlas" hidden>
        <header><h2>章回与命运</h2><span></span>${button("close-map", "返回", "exit")}</header>
        <nav></nav>
        <div class="hf-index">
          <div class="hf-chapters" aria-label="章回目录"></div>
          <div class="hf-path">
            <div class="hf-landmark"><span></span><h3></h3></div>
            <div class="hf-tree"></div>
          </div>
        </div>
        <p>回到旧章，会撤回从该回起的选择。已收集的结局保留。</p>
      </section>`;
    document.body.append(panel);
    panel.showModal();
    return panel;
  }

  function play(host, data) {
    const panel = stage();
    const one = selector => panel.querySelector(selector);
    const all = selector => panel.querySelectorAll(selector);
    const ctrl = name => one('[data-do="' + name + '"]');
    const movieEl = one("video"), stills = all("img"), canvas = one("canvas");
    if (data.focus) {
      one(".hf-kicker").textContent = "五折连映";
      one(".hf-start [data-do=read]").lastChild.textContent = "阅读选章";
    }
    if (!host.data || location.pathname === "/play/honglou_dream") {
      const link = document.createElement("a");
      const studio = location.pathname.startsWith("/studio") || new URLSearchParams(location.search).get("from") === "studio";
      const full = studio ? "/studio/theater" : "/play/honglou_dream";
      link.href = data.focus ? full : "/play/honglou_dream?focus=1" + (studio ? "&from=studio" : "");
      link.className = "hf-edition";
      link.textContent = data.focus ? (studio ? "返回工作台" : "后四十回全本") : "五折连映";
      one(".hf-top").prepend(link);
    }
    const caption = one(".hf-dialogue"), bar = one(".hf-seek input"), atlas = one(".hf-atlas");
    const speech = new Audio(), music = new Audio(), signal = new Audio();
    music.loop = true;
    movieEl.volume = .38;
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    const portrait = matchMedia("(max-aspect-ratio: 4/5)");
    const bookmark = host.key + ".film";
    const prefs = get(bookmark);
    const events = new AbortController();
    const rates = [1, 1.25, 1.5, 2, .85];
    let rate = rates.includes(prefs.rate) ? prefs.rate : 1;
    let muted = Boolean(prefs.muted), dub = prefs.dub !== false;
    let view, node, ending, reel, total, shot, index, at, row;
    let page, running = false, pending = false, virtual, lastTick, raf, idle, feedback, countdown;
    let layer = 0, clip, currentSrc, travel, lastLabel, introPosition, restorePlay;
    speech.onerror = () => { virtual = true; };
    const route = () => [...view.flags].sort().join(",");
    const go = (cmd, text, box, target) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = text;
      btn.dataset.do = cmd;
      if (target != null) btn.dataset.target = target;
      box.append(btn);
      return btn;
    };
    function mode(name) {
      page = panel.dataset.page = name;
      panel.classList.remove("hf-idle");
      one(".hf-slate").classList.remove("visible");
      clearInterval(countdown);
    }
    function wake() {
      panel.classList.remove("hf-idle");
      clearTimeout(idle);
      if (running) idle = setTimeout(() => panel.classList.add("hf-idle"), 2800);
    }
    function notice(text) {
      const el = one(".hf-feedback");
      el.textContent = text;
      clearTimeout(feedback);
      feedback = setTimeout(() => { el.textContent = ""; }, 3600);
    }
    function save() {
      if (page !== "intro") {
        Object.assign(prefs, {
          id: node.node_id, flags: route(), key: shot.key, row: Math.max(0, row), page,
          paragraph: host.read().paragraph,
        });
      }
      Object.assign(prefs, { muted, dub, rate });
      put(bookmark, prefs);
    }
    function updateSound() {
      music.muted = muted;
      signal.muted = muted;
      speech.muted = muted || !dub;
      movieEl.muted = muted || page === "intro";
      const btn = ctrl("sound");
      btn.innerHTML = icon(muted ? "mute" : "sound");
      btn.title = muted ? "开启声音" : "静音";
      btn.setAttribute("aria-label", btn.title);
      ctrl("dub").setAttribute("aria-pressed", String(dub));
      ctrl("speed").textContent = rate + "×";
      speech.playbackRate = rate;
    }
    let musicFade;
    function fadeMusic(target) {
      clearInterval(musicFade);
      const start = music.volume;
      if (Math.abs(start - target) < 0.01) { music.volume = target; return; }
      const steps = 10;
      let step = 0;
      musicFade = setInterval(() => {
        step += 1;
        music.volume = clamp(start + (target - start) * (step / steps), 1);
        if (step >= steps) clearInterval(musicFade);
      }, 45);
    }
    function score() {
      const targetVol = page === "pick" ? .15 : .24;
      const url = node.media.music_url;
      if (music.dataset.url !== url) {
        music.dataset.url = url;
        const track = host.asset(url);
        if (track) {
          music.src = track;
          music.volume = 0;
        } else music.removeAttribute("src");
      }
      if (music.src && !document.hidden) {
        music.play().then(() => fadeMusic(targetVol)).catch(() => {});
      }
    }
    function cue(name) {
      const src = host.asset("/static/theater/hl-signal-" + name + ".mp3");
      if (src && !muted && !document.hidden) {
        signal.src = src;
        signal.volume = name === "turn" ? .22 : .34;
        signal.play().catch(() => {});
      }
    }
    function slate(top, title) {
      const el = one(".hf-slate");
      el.firstElementChild.textContent = top;
      el.lastElementChild.textContent = title;
      el.classList.remove("visible");
      void el.offsetWidth;
      el.classList.add("visible");
    }
    function art(media, force = false) {
      const url = (portrait.matches && media.vertical_image_url) || media.image_url;
      if (!force && url === currentSrc) return;
      currentSrc = url;
      travel?.cancel();
      const old = stills[layer];
      const img = stills[layer = 1 - layer];
      img.src = host.asset(url);
      img.classList.add("active");
      old.classList.remove("active");
      if (shot && page !== "intro" && !reduced.matches) {
        img.style.transformOrigin = index % 2 ? "42% 35%" : "59% 44%";
        travel = img.animate([{ transform: "scale(1)" }, { transform: "scale(1.075)" }], {
          duration: shot.duration, direction: index % 2 ? "reverse" : "normal", fill: "both",
        });
        travel.pause();
      }
      window.honglouAtmosphere?.(canvas, node, !reduced.matches && page !== "intro", media);
    }
    function clearClip() {
      clip = null;
      movieEl.pause();
      movieEl.classList.remove("active");
      movieEl.onloadedmetadata = movieEl.onloadeddata = movieEl.ontimeupdate = null;
      movieEl.onseeked = movieEl.onplaying = null;
    }
    // Follow the filmed subject across a portrait crop, including a moving camera.
    function frame(focus, progress) {
      if (!portrait.matches) {
        movieEl.style.objectPosition = "50% center";
        return;
      }
      if (Array.isArray(focus)) {
        const p = clamp(progress, 1) * (focus.length - 1);
        const i = Math.min(Math.floor(p), focus.length - 2);
        focus = focus[i] + (focus[i + 1] - focus[i]) * (p - i);
      }
      const visible = panel.clientWidth / panel.clientHeight * 9 / 16;
      movieEl.style.objectPosition = clamp((focus - visible / 2) / (1 - visible), 1) * 100 + "% center";
    }
    function footage() {
      const cut = shot.cuts.find(c => at >= c.start && at < c.end);
      if (!cut) {
        if (clip) clearClip();
        return;
      }
      if (cut !== clip) {
        clearClip();
        clip = cut;
        const url = host.asset(movie(cut.name));
        if (!url) return;
        movieEl.onloadedmetadata = footage;
        movieEl.onloadeddata = footage;
        movieEl.onplaying = movieEl.onseeked = () => movieEl.classList.add("active");
        movieEl.onerror = () => movieEl.classList.remove("active");
        movieEl.src = url;
        return;
      }
      if (!movieEl.duration || movieEl.error) return;
      const scale = movieEl.duration / (cut.end - cut.start);
      const target = Math.min(movieEl.duration - .075, (at - cut.start) * scale);
      frame(cut.focus, target / movieEl.duration);
      if (!movieEl.seeking && Math.abs(movieEl.currentTime - target) > .15) movieEl.currentTime = target;
      const speed = rate * scale * 1000;
      if (movieEl.playbackRate !== speed) movieEl.playbackRate = speed;
      if (running && movieEl.paused && !movieEl.ended) movieEl.play().catch(() => {});
      if (!running && !movieEl.seeking && movieEl.readyState >= 2) movieEl.classList.add("active");
    }

    function subtitle(value) {
      const el = caption.lastElementChild;
      el.textContent = value;
      if (!portrait.matches) return;
      const capacity = Math.floor(el.clientWidth / (parseFloat(getComputedStyle(el).fontSize) * 1.025));
      if (value.length <= capacity) return;
      const cuts = [...value.matchAll(/[，。！？、]/g)].map(m => m.index + 1)
        .filter(i => Math.max(i, value.length - i) <= capacity && Math.min(i, value.length - i) >= 5);
      const balance = i => Math.abs(i * 2 - value.length);
      const i = cuts.sort((a, b) => balance(a) - balance(b))[0];
      if (i) el.replaceChildren(value.slice(0, i), document.createElement("br"), value.slice(i));
    }
    function draw() {
      const n = clamp(shot.times.findLastIndex(t => t <= at), shot.rows.length - 1);
      if (n !== row) {
        row = n;
        const [speaker, line] = shot.rows[n].split("|");
        caption.firstElementChild.textContent = speaker === "旁白" ? "" : speaker;
        subtitle(line);
        save();
      }
      if (travel) travel.currentTime = at;
      const t = shot.start + at;
      bar.value = t;
      const label = clock(t) + " / " + clock(total);
      if (label !== lastLabel) {
        lastLabel = label;
        one("time").textContent = label;
        bar.setAttribute("aria-valuetext", label);
      }
      bar.parentNode.style.setProperty("--elapsed", (t * 100 / total) + "%");
      footage();
    }
    function tick(now) {
      if (!running) return;
      if (virtual) at += (now - lastTick) * rate;
      else if (speech.ended) at = shot.duration;
      else if (speech.readyState >= 2 && !speech.seeking) at = speech.currentTime * 1000;
      lastTick = now;
      if (at >= shot.duration) {
        if (index < reel.length - 1) jump(index + 1, 0, true);
        else conclude();
        return;
      }
      draw();
      raf = requestAnimationFrame(tick);
    }
    function pause(cut = false) {
      running = false;
      cancelAnimationFrame(raf);
      speech.pause();
      movieEl.pause();
      if (!cut) music.pause();
      signal.pause();
      const btn = ctrl("play");
      btn.innerHTML = icon("start");
      btn.setAttribute("aria-label", btn.title = "继续播放");
      panel.classList.add("hf-paused");
      wake();
    }
    function resume() {
      if (running || page !== "play" || !atlas.hidden || document.hidden) return;
      running = true;
      panel.classList.remove("hf-paused");
      const btn = ctrl("play");
      btn.innerHTML = icon("pause");
      btn.setAttribute("aria-label", btn.title = "暂停");
      lastTick = performance.now();
      if (!virtual) speech.play().catch(err => {
        if (err.name === "AbortError" || !running) return;
        if (err.name === "NotAllowedError") {
          pause();
          notice("点播放继续");
        } else virtual = true;
      });
      score();
      footage();
      raf = requestAnimationFrame(tick);
      wake();
    }
    function jump(i, ms, playNow) {
      const rolling = running && panel.classList.contains("hf-idle");
      pause(running && playNow);
      mode("play");
      if (index !== i || !shot) {
        clearClip();
        shot = reel[index = i];
        art(shot.media);
        one(".hf-now span").textContent = shot.label;
        host.seek(shot.paragraph);
        const src = data.audio[shot.key] && host.asset(voice((data.focus ? "spot-" : "") + shot.key));
        virtual = !src;
        if (src) speech.src = src;
        if (shot.detail) slate(shot.detail, shot.label);
      }
      row = -1;
      at = clamp(ms, shot.duration - 1);
      if (!virtual) speech.currentTime = at / 1000;
      updateSound();
      draw();
      if (playNow) resume();
      if (rolling && running) panel.classList.add("hf-idle");
    }
    function step(delta) {
      if (page !== "play") return;
      const n = row + delta;
      if (n < 0) jump(Math.max(0, index - 1), index ? reel[index - 1].times.at(-2) : 0, running);
      else if (n < shot.rows.length) jump(index, shot.times[n], running);
      else if (index < reel.length - 1) jump(index + 1, 0, running);
      else conclude();
    }

    function prepare() {
      view = host.read();
      node = view.node;
      ending = host.ending(node);
      reel = scenes(host.source(), node, view.flags, ending, data);
      if (!reel.length) return false;
      total = reel.at(-1).start + reel.at(-1).duration;
      bar.max = total;
      const track = one(".hf-seek div");
      track.replaceChildren();
      for (const scene of reel.slice(1)) {
        const marker = document.createElement("i");
        marker.style.left = scene.start * 100 / total + "%";
        track.append(marker);
      }
      one(".hf-now b").textContent = isMain(node) ? node.title.split(" · ")[0] : "第" + node.chapter_number + "回 · 外篇";
      ctrl("skip").firstElementChild.textContent = ending ? "结局" : isBridge() ? "下一幕" : "抉择";
      shot = index = null;
      return true;
    }
    function intro() {
      pause();
      mode("intro");
      clearClip();
      const scene = host.source().nodes.root.beats[1];
      art(scene.media, true);
      movieEl.muted = true;
      const follow = () => frame(data.clips["hl-scene-81"][0][3], movieEl.currentTime / (movieEl.duration || 10));
      movieEl.ontimeupdate = follow;
      follow();
      const url = host.asset(movie("garden"));
      if (url && !reduced.matches) {
        movieEl.src = url;
        movieEl.playbackRate = .86;
        movieEl.onplaying = () => movieEl.classList.add("active");
        movieEl.play().catch(() => {});
      }
      const same = !host.fresh && prefs.id === node.node_id && prefs.flags === route() && prefs.paragraph === host.read().paragraph;
      const saved = same ? reel.findIndex(s => s.key === prefs.key) : -1;
      const initial = Math.max(0, reel.findLastIndex(s => !s.detail && s.paragraph <= host.read().paragraph));
      const i = saved >= 0 ? saved : initial;
      const rowIndex = saved >= 0 ? clamp(prefs.row || 0, reel[i].rows.length - 1) : 0;
      introPosition = { i, ms: reel[i].times[rowIndex], pick: saved >= 0 && prefs.page === "pick" };
      const progress = i || rowIndex || node.node_id !== "root" || introPosition.pick;
      one(".hf-start span").textContent = progress ? "继续入梦" : "入梦";
      one(".hf-resume").textContent = progress ? one(".hf-now b").textContent + " · " +
        (introPosition.pick ? (ending ? "终局" : "抉择") : reel[i].label) : "";
      updateSound();
      ctrl("begin").focus({ preventScroll: true });
    }
    function begin() {
      host.fresh = false;
      clearClip();
      const { i, ms, pick } = introPosition;
      index = null;
      currentSrc = "";
      if (pick) conclude();
      else {
        jump(i, ms, true);
        if (!i && !ms) announce();
      }
    }
    function announce() {
      const title = node.title.split(" · ")[1];
      const text = title || node.title;
      slate(isMain(node) ? "" : node.branch_label.split(" · ")[0], portrait.matches ? text.replace(/\s+/, "\n") : text);
    }

    function options() {
      return node.choices.filter(c => c.child_node_ids.some(id => view.nodes[id]));
    }
    function isBridge() {
      return data.focus && options().length === 1;
    }
    function showTimer(start) {
      clearInterval(countdown);
      const timer = ctrl("timer");
      timer.textContent = "开启限时抉择";
      if (!start) return;
      const end = performance.now() + 15000;
      const update = () => {
        if (document.hidden || !atlas.hidden) return showTimer(false);
        const left = Math.ceil((end - performance.now()) / 1000);
        timer.textContent = left + " 秒后选择第一项 · 取消";
        if (left <= 0) {
          clearInterval(countdown);
          choose(0);
        }
      };
      update();
      countdown = setInterval(update, 200);
    }
    function conclude() {
      if (isBridge()) {
        const next = options()[0];
        visit(next.child_node_ids[0], next);
        return;
      }
      const i = reel.length - 1;
      jump(i, reel[i].duration - 60, false);
      mode("pick");
      score();
      cue(ending ? "end" : "fork");
      const kind = one(".hf-kind"), buttons = one(".hf-actions");
      buttons.replaceChildren();
      const pivot = isMain(node) && pivots.includes(node.chapter_number);
      ctrl("timer").hidden = !pivot;
      if (ending) {
        kind.textContent = "终局 · " + (isMain(node) ? "卷终" : node.branch_label.split(" · ")[0]);
        one(".hf-pick h2").textContent = ending.title;
        go("rewind", "重选上一次抉择", buttons);
        const rejoin = view.nodes["node_hl_interlude_" + node.chapter_number]?.converges_to_node_id;
        if (rejoin) go("jump", "带着选择续看第" + (node.chapter_number + 1) + "回", buttons, rejoin);
        go("map", "查看命运图", buttons);
        ctrl("review").querySelector("span").textContent = "重听尾声";
      } else {
        const [question, ...labels] = decision(node, view.flags, data.decisions);
        kind.textContent = pivot ? "命运转折" : isMain(node) ? "本回抉择" : node.branch_label.split(" · ")[0];
        one(".hf-pick h2").textContent = question;
        options().forEach((choice, n) => {
          const btn = go("choose", labels[n] || choice.title, buttons, n);
          const no = document.createElement("b");
          no.textContent = String(n + 1).padStart(2, "0");
          btn.prepend(no);
          if (choice.child_node_ids.some(id => view.seen?.has(id))) btn.title = "已走过";
        });
        ctrl("review").querySelector("span").textContent = "回看";
        if (pivot) showTimer(false);
      }
      buttons.firstElementChild?.focus({ preventScroll: true });
      save();
    }
    function choose(n) {
      const choice = options()[n];
      if (!choice || page !== "pick" || ending) return;
      const id = choice.child_node_ids.find(id => view.nodes[id]);
      const tag = host.source().fate_flags.find(f => choice.grants_flags.includes(f.flag_id));
      visit(id, choice, false, tag);
    }
    async function visit(id, choice, pick, result) {
      if (pending || !view.nodes[id]) return;
      pending = true;
      clearInterval(countdown);
      pause();
      panel.setAttribute("aria-busy", "true");
      try {
        const before = node.node_id;
        await host.move(id, choice);
        if (host.read().node.node_id !== id) throw new Error("无法切换本幕");
        if (!choice || !isBridge()) prefs.previous = choice ? before : "";
        setMap(false);
        if (!prepare()) return leave();
        if (pick) conclude();
        else {
          jump(0, 0, true);
          if (choice) cue("turn");
          if (result) slate(pivots.includes(result.source_chapter) ? "命运已改" : "前缘已记", result.label.split(" · ")[0]);
          else announce();
        }
      } catch {
        notice("切换失败，请再试一次");
      } finally {
        panel.removeAttribute("aria-busy");
        pending = false;
      }
    }
    function pickChapter(ch) {
      const nodeList = Object.values(view.nodes).filter(n => n.chapter_number === ch);
      const main = nodeList.find(isMain);
      const mark = one(".hf-landmark"), tree = one(".hf-tree");
      for (const btn of all("[data-do=chapter]")) btn.setAttribute("aria-pressed", String(+btn.dataset.target === ch));
      mark.firstElementChild.textContent = main.title.split(" · ")[0] + (main.required_flags?.length ? " · " + main.branch_label : "");
      mark.lastElementChild.textContent = main.chapter_subtitle.replace(" · ", "　");
      const pic = host.asset(main.media.image_url);
      mark.style.backgroundImage = pic ? 'url("' + pic + '")' : "";
      tree.replaceChildren();
      const actions = document.createElement("div");
      actions.className = "hf-map-play";
      tree.append(actions);
      go("jump", "从本回播放", actions, main.node_id);
      if (!main.ending && main.choices.length > 1) go("jump-pick", "直达抉择", actions, main.node_id);
      const trail = (n, parent) => {
        if (data.focus && n.choices.length === 1) return;
        const prompts = decision(n, view.flags, data.decisions);
        if (!prompts) return;
        const list = document.createElement("div");
        list.className = "hf-limb";
        parent.append(list);
        n.choices.filter(c => c.child_node_ids.length).forEach((c, i) => {
          const next = view.nodes[c.child_node_ids[0]];
          if (!next) return;
          const branch = document.createElement("div");
          const btn = go("jump", prompts[i + 1] || c.title, branch, next.node_id);
          const played = view.seen?.has(next.node_id);
          btn.classList.toggle("seen", Boolean(played));
          btn.setAttribute("aria-current", String(next.node_id === node.node_id));
          const flag = document.createElement("span");
          flag.textContent = next.node_id === node.node_id ? "当前" : next.chapter_number !== ch ? "下一回" :
            next.ending ? (played ? next.ending.title : "结局") : next.converges_to_node_id ? "岔路" : "外篇";
          btn.append(flag);
          list.append(branch);
          if (next.chapter_number === ch) trail(next, branch);
        });
      };
      trail(main, tree);
      if (main.ending) {
        const last = host.ending(main);
        const title = document.createElement("p");
        title.textContent = view.endings?.has(last.ending_code) ? "已收录 · " + last.title : "终卷将依照此前的选择收束。";
        tree.append(title);
      }
      tree.parentElement.scrollTop = 0;
    }
    function setMap(open) {
      atlas.hidden = !open;
      for (const el of panel.children) el.inert = open && el !== atlas;
    }
    function openMap() {
      restorePlay = running;
      pause();
      showTimer(false);
      setMap(true);
      const selected = node.chapter_number;
      const shortcuts = one(".hf-atlas nav"), chapters = one(".hf-chapters");
      chapters.replaceChildren();
      shortcuts.replaceChildren();
      const count = view.endings?.size;
      const available = view.nodes.node_hl_ch120.ending_variants.length +
        Object.values(view.nodes).filter(n => n.ending).length;
      one(".hf-atlas header span").textContent = count == null ? "四十回" : "已收录 " + count + " / " + available + " 个结局";
      const defs = host.source().fate_flags;
      for (const ch of pivots) {
        const f = defs.find(d => d.source_chapter === ch);
        const btn = go("chapter", ch + "　" + f.label.split(" · ")[0], shortcuts, ch);
        if (view.flags.has(f.flag_id)) btn.classList.add("taken");
      }
      const main = Object.values(view.nodes).filter(isMain).sort((a, b) => a.chapter_number - b.chapter_number);
      for (const n of main) {
        const label = n.chapter_subtitle.split(/\s+/)[0];
        const btn = go("chapter", label, chapters, n.chapter_number);
        const num = document.createElement("b");
        num.textContent = n.chapter_number;
        btn.prepend(num);
        if (view.seen?.has(n.node_id)) btn.classList.add("seen");
      }
      pickChapter(selected);
      const current = one(".hf-chapters [aria-pressed=true]");
      current.scrollIntoView({ block: "center", inline: "center" });
      current.focus({ preventScroll: true });
    }
    function closeMap() {
      setMap(false);
      if (restorePlay) resume();
      else if (page === "intro") movieEl.play().catch(() => {});
      else if (page === "pick") score();
    }
    function leave() {
      pause();
      save();
      put(host.key + ".mode", "read");
      clearInterval(countdown);
      clearInterval(musicFade);
      clearTimeout(feedback);
      window.honglouAtmosphere?.(canvas, null, false);
      clearClip();
      events.abort();
      panel.close();
      panel.remove();
      host.leave();
    }
    function act(cmd, target) {
      if (pending) return;
      switch (cmd) {
        case "begin": begin(); break;
        case "back": save(); intro(); break;
        case "read": leave(); break;
        case "play": running ? pause() : resume(); break;
        case "prev": step(-1); break;
        case "next": step(1); break;
        case "skip": conclude(); break;
        case "choose": choose(+target); break;
        case "timer": showTimer(!ctrl("timer").textContent.includes("取消")); break;
        case "review": jump(index, ending ? 0 : shot.times[Math.max(0, shot.rows.length - 2)], true); break;
        case "rewind": visit(prefs.previous || node.parent_id || "root", null, true); break;
        case "map": openMap(); break;
        case "chapter": pickChapter(+target); break;
        case "jump": visit(target, null, false); break;
        case "jump-pick": visit(target, null, true); break;
        case "close-map": closeMap(); break;
        case "sound": muted = !muted; updateSound(); save(); break;
        case "dub": dub = !dub; updateSound(); save(); notice(dub ? "人物配音已开启" : "人物配音已关闭"); break;
        case "speed":
          rate = rates[(rates.indexOf(rate) + 1) % rates.length];
          updateSound();
          save();
          break;
        case "full":
          if (document.fullscreenElement) document.exitFullscreen();
          else document.documentElement.requestFullscreen().catch(() => notice("当前窗口不支持全屏"));
          break;
      }
    }
    panel.addEventListener("click", e => {
      const btn = e.target.closest("button");
      if (btn) act(btn.dataset.do, btn.dataset.target);
      else if (page === "play" && atlas.hidden && !e.target.closest("header,footer")) {
        if (panel.classList.contains("hf-idle") && e.pointerType === "touch") wake();
        else act("play");
      }
    });
    panel.addEventListener("pointermove", wake);
    panel.addEventListener("focusin", wake);
    panel.addEventListener("cancel", e => {
      e.preventDefault();
      if (!atlas.hidden) act("close-map");
      else act(page === "intro" ? "read" : "back");
    });
    // Hiding a focused button can move focus to the document for a frame.
    window.addEventListener("keydown", e => {
      e.stopPropagation();
      if (e.ctrlKey || e.altKey || e.metaKey || !atlas.hidden || e.repeat) return;
      if (e.key === "Escape" || e.target === bar && e.key.startsWith("Arrow")) return;
      if (e.key === "Enter" && e.target.closest("button")) return;
      if (page === "pick" && /^[123]$/.test(e.key)) {
        e.preventDefault();
        act("choose", e.key - 1);
      } else if (page === "intro" && ["Enter", " "].includes(e.key)) {
        e.preventDefault();
        act("begin");
      } else if (page === "play") {
        const cmd = { " ": "play", Enter: "next", ArrowRight: "next", ArrowLeft: "prev", m: "sound", f: "full" }[e.key];
        if (cmd) {
          e.preventDefault();
          act(cmd);
        }
      }
    }, { capture: true, signal: events.signal });
    const preview = one(".hf-seek output");
    let scrubbing = false;
    bar.addEventListener("pointermove", event => {
      const rect = bar.getBoundingClientRect();
      const ratio = clamp((event.clientX - rect.left) / rect.width, 1);
      const target = ratio * total;
      const scene = reel.findLast(s => s.start <= target);
      preview.textContent = clock(target) + "　" + scene.label;
      preview.hidden = false;
      const half = preview.offsetWidth / 2;
      preview.style.left = Math.max(half, Math.min(rect.width - half, ratio * rect.width)) + "px";
    });
    bar.addEventListener("pointerleave", () => { preview.hidden = true; });
    bar.addEventListener("pointerdown", e => {
      bar.setPointerCapture(e.pointerId);
      scrubbing = running;
      pause();
    });
    const release = () => {
      if (scrubbing) resume();
      scrubbing = false;
      preview.hidden = true;
    };
    bar.addEventListener("pointerup", release);
    bar.addEventListener("pointercancel", release);
    bar.addEventListener("input", () => {
      const target = +bar.value;
      const i = reel.findLastIndex(s => s.start <= target);
      jump(i, target - reel[i].start, running);
    });
    let start;
    panel.addEventListener("touchstart", e => {
      start = e.touches.length === 1 && !e.target.closest("button,footer,.hf-atlas") ? e.touches[0] : null;
    }, { passive: true });
    panel.addEventListener("touchend", e => {
      if (!start || page !== "play") return;
      const dx = e.changedTouches[0].clientX - start.clientX;
      const dy = e.changedTouches[0].clientY - start.clientY;
      start = null;
      if (Math.abs(dx) > Math.max(46, Math.abs(dy) * 1.6)) {
        e.preventDefault();
        step(dx > 0 ? -1 : 1);
      }
    }, { passive: false });
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) {
        pause();
        showTimer(false);
        save();
      } else if (atlas.hidden && page === "pick") score();
    }, { signal: events.signal });
    portrait.addEventListener("change", () => {
      if (page === "intro") movieEl.ontimeupdate?.();
      else {
        art(shot.media);
        row = -1;
        draw();
      }
    }, { signal: events.signal });
    ctrl("full").hidden = !document.fullscreenEnabled;
    if (!prepare()) {
      panel.close();
      panel.remove();
      events.abort();
      host.leave();
      return;
    }
    intro();
  }

  async function open(host, auto = false) {
    if (document.querySelector(".hl-film") || !host.source()?.nodes?.node_hl_interlude_81) return;
    const key = host.key + ".mode";
    const mode = new URLSearchParams(location.search).get("mode") || get(key, "film");
    if (auto && mode === "read" && !host.fresh) return;
    try {
      const data = host.data || await (loading ||= load());
      if (document.querySelector(".hl-film")) return;
      host.enter();
      play(host, data);
      put(key, "film");
    } catch (error) {
      loading = null;
      document.querySelector(".hl-film")?.remove();
      host.leave();
      host.error("影像未能载入，可以先读原文或重新进入。");
      console.error("红楼梦放映", error);
    }
  }
  return { scenes, decision, parts, open };
})();
