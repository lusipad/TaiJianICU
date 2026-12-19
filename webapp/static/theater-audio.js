(function () {
  class TheaterAudioEngine {
    constructor() {
      this.ctx = null;
      this.masterGain = null;
      this.ambienceNodes = [];
      this.musicTimer = null;
      this.score = new Audio();
      this.score.loop = true;
      this.score.volume = 0.27;
      this.scoreUrl = "";
      this.enabled = false;
      this.preset = "rain_night";
      this.ttsEnabled = false;
    }

    ensureContext() {
      if (!this.ctx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return null;
        this.ctx = new AudioCtx();
        this.masterGain = this.ctx.createGain();
        this.masterGain.gain.value = 0.0001;
        this.masterGain.connect(this.ctx.destination);
      }
      if (this.ctx.state === "suspended") {
        this.ctx.resume().catch(() => {});
      }
      return this.ctx;
    }

    setEnabled(flag, preset) {
      this.enabled = Boolean(flag);
      if (preset) this.preset = preset;
      if (!this.enabled) {
        this.stopAmbience();
        return;
      }
      this.startAmbience(this.preset);
    }

    setPreset(preset, scoreUrl = "") {
      if (!preset || (preset === this.preset && scoreUrl === this.scoreUrl)) return;
      this.preset = preset;
      if (scoreUrl && scoreUrl === this.scoreUrl) return;
      this.scoreUrl = scoreUrl;
      if (this.enabled) {
        this.startAmbience(preset);
      }
    }

    stopAmbience() {
      this.score.pause();
      if (this.musicTimer) {
        window.clearInterval(this.musicTimer);
        this.musicTimer = null;
      }
      if (this.ctx && this.masterGain) {
        try {
          this.masterGain.gain.setTargetAtTime(0.0001, this.ctx.currentTime, 0.25);
        } catch {}
      }
      for (const node of this.ambienceNodes) {
        try {
          if (typeof node.stop === "function") node.stop();
          node.disconnect();
        } catch {}
      }
      this.ambienceNodes = [];
    }

    startAmbience(preset = "rain_night") {
      this.stopAmbience();
      if (!this.enabled || preset === "silent") return;
      if (this.scoreUrl) {
        if (this.score.getAttribute("src") !== this.scoreUrl) this.score.src = this.scoreUrl;
        this.score.play().catch(() => {});
        return;
      }
      const ctx = this.ensureContext();
      if (!ctx || !this.masterGain) return;

      const now = ctx.currentTime;
      this.masterGain.gain.cancelScheduledValues(now);
      this.masterGain.gain.setValueAtTime(0.0001, now);
      this.masterGain.gain.exponentialRampToValueAtTime(0.22, now + 0.9);

      // Filtered noise bed (rain / fog wind / muffled indoor rain)
      const bufferLen = ctx.sampleRate * 3;
      const buffer = ctx.createBuffer(1, bufferLen, ctx.sampleRate);
      const data = buffer.getChannelData(0);
      let b0 = 0, b1 = 0, b2 = 0;
      for (let i = 0; i < bufferLen; i++) {
        const white = Math.random() * 2 - 1;
        b0 = 0.997 * b0 + white * 0.029;
        b1 = 0.985 * b1 + white * 0.032;
        b2 = 0.950 * b2 + white * 0.048;
        data[i] = (b0 + b1 + b2 + white * 0.04) * 0.65;
      }

      const noise = ctx.createBufferSource();
      noise.buffer = buffer;
      noise.loop = true;

      const filter = ctx.createBiquadFilter();
      const noiseGain = ctx.createGain();

      if (preset === "rain_night") {
        filter.type = "bandpass";
        filter.frequency.value = 1150;
        filter.Q.value = 0.55;
        noiseGain.gain.value = 0.42;
      } else if (preset === "teahouse_ember") {
        filter.type = "lowpass";
        filter.frequency.value = 520;
        noiseGain.gain.value = 0.32;
      } else if (preset === "river_fog") {
        filter.type = "bandpass";
        filter.frequency.value = 340;
        filter.Q.value = 1.4;
        noiseGain.gain.value = 0.46;
      } else {
        filter.type = "lowpass";
        filter.frequency.value = 780;
        noiseGain.gain.value = 0.18;
      }

      noise.connect(filter);
      filter.connect(noiseGain);
      noiseGain.connect(this.masterGain);
      noise.start(now);
      this.ambienceNodes.push(noise, filter, noiseGain);

      // Subtle low cinematic drone
      const drone = ctx.createOscillator();
      const droneGain = ctx.createGain();
      const droneFilter = ctx.createBiquadFilter();
      drone.type = "triangle";
      drone.frequency.value = preset === "dawn_tension" ? 146.83 : preset === "river_fog" ? 73.42 : 82.41;
      droneFilter.type = "lowpass";
      droneFilter.frequency.value = 240;
      droneGain.gain.value = 0.11;
      drone.connect(droneFilter);
      droneFilter.connect(droneGain);
      droneGain.connect(this.masterGain);
      drone.start(now);
      this.ambienceNodes.push(drone, droneFilter, droneGain);

      // Periodic sparse Eastern pentatonic guqin-like plucked notes
      const scale =
        preset === "dawn_tension"
          ? [293.66, 329.63, 392.0, 440.0, 587.33] // D major pentatonic
          : [220.0, 261.63, 293.66, 329.63, 392.0]; // A minor pentatonic
      const pluck = () => {
        if (!this.enabled || !this.ctx || !this.masterGain) return;
        const t = this.ctx.currentTime;
        const osc = this.ctx.createOscillator();
        const g = this.ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = scale[Math.floor(Math.random() * scale.length)];
        g.gain.setValueAtTime(0.0001, t);
        g.gain.exponentialRampToValueAtTime(0.09, t + 0.04);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 2.8);
        osc.connect(g);
        g.connect(this.masterGain);
        osc.start(t);
        osc.stop(t + 2.9);
      };
      window.setTimeout(pluck, 1200);
      this.musicTimer = window.setInterval(pluck, preset === "dawn_tension" ? 4800 : 6800);
    }

    playStep() {
      if (!this.enabled) return;
      const ctx = this.ensureContext();
      if (!ctx || !this.masterGain) return;
      const t = ctx.currentTime;
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(340, t);
      osc.frequency.exponentialRampToValueAtTime(160, t + 0.06);
      g.gain.setValueAtTime(0.07, t);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.07);
      osc.connect(g);
      g.connect(this.masterGain);
      osc.start(t);
      osc.stop(t + 0.08);
    }

    playChoiceOpen() {
      if (!this.enabled) return;
      const ctx = this.ensureContext();
      if (!ctx || !this.masterGain) return;
      const t = ctx.currentTime;
      [146.83, 220.0].forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = freq;
        g.gain.setValueAtTime(0.0001, t + idx * 0.06);
        g.gain.exponentialRampToValueAtTime(0.11, t + idx * 0.06 + 0.05);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 1.5);
        osc.connect(g);
        g.connect(this.masterGain);
        osc.start(t + idx * 0.06);
        osc.stop(t + 1.6);
      });
    }

    playClueUnlock() {
      if (!this.enabled) return;
      const ctx = this.ensureContext();
      if (!ctx || !this.masterGain) return;
      const t = ctx.currentTime;
      [587.33, 880.0].forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = freq;
        g.gain.setValueAtTime(0.0001, t + idx * 0.09);
        g.gain.exponentialRampToValueAtTime(0.09, t + idx * 0.09 + 0.03);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 0.9);
        osc.connect(g);
        g.connect(this.masterGain);
        osc.start(t + idx * 0.09);
        osc.stop(t + 0.95);
      });
    }

    playEnding(tier) {
      if (!this.enabled) return;
      const ctx = this.ensureContext();
      if (!ctx || !this.masterGain) return;
      const t = ctx.currentTime;
      const notes =
        tier === "true" || tier === "good"
          ? [293.66, 369.99, 440.0, 587.33]
          : [220.0, 261.63, 311.13];
      notes.forEach((freq, idx) => {
        const osc = ctx.createOscillator();
        const g = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = freq;
        g.gain.setValueAtTime(0.0001, t + idx * 0.14);
        g.gain.exponentialRampToValueAtTime(0.1, t + idx * 0.14 + 0.08);
        g.gain.exponentialRampToValueAtTime(0.0001, t + 3.2);
        osc.connect(g);
        g.connect(this.masterGain);
        osc.start(t + idx * 0.14);
        osc.stop(t + 3.3);
      });
    }

    setTtsEnabled(flag) {
      this.ttsEnabled = Boolean(flag);
      if (!this.ttsEnabled && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    }

    speak(text) {
      if (!this.ttsEnabled || !window.speechSynthesis || !text) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = "zh-CN";
        utter.rate = 0.98;
        utter.pitch = 0.94;
        window.speechSynthesis.speak(utter);
      } catch {}
    }

    stopSpeech() {
      if (window.speechSynthesis) {
        try {
          window.speechSynthesis.cancel();
        } catch {}
      }
    }
  }

  window.theaterAudio = new TheaterAudioEngine();
})();
