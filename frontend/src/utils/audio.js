// Real-time Browser TTS, Speech-to-Text Dictation, and Notification Chime Utilities

const MALE_VOICE_HINTS = [
  "david",
  "mark",
  "guy",
  "daniel",
  "alex",
  "james",
  "george",
  "ryan",
  "arthur",
  "male",
  "google uk english male",
  "microsoft david",
  "microsoft mark",
];

function pickDefaultMaleVoice(voices) {
  if (!Array.isArray(voices) || voices.length === 0) return null;
  const enVoices = voices.filter((v) => (v.lang || "").toLowerCase().startsWith("en"));
  const pool = enVoices.length > 0 ? enVoices : voices;
  for (const hint of MALE_VOICE_HINTS) {
    const match = pool.find((v) => (v.name || "").toLowerCase().includes(hint));
    if (match) return match;
  }
  return pool[0] || null;
}

export function speakText(text, options = {}) {
  if (!("speechSynthesis" in window) || !text.trim()) {
    options.onEnd?.();
    return;
  }
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = options.rate || 1.0;
  const voices = window.speechSynthesis.getVoices();
  if (options.voiceName) {
    const found = voices.find((v) => v.name === options.voiceName);
    if (found) utterance.voice = found;
  } else {
    const defaultMale = pickDefaultMaleVoice(voices);
    if (defaultMale) {
      utterance.voice = defaultMale;
    } else {
      utterance.pitch = 0.88; // Consistent male-leaning default pitch if OS voices haven't loaded yet
    }
  }
  utterance.onstart = () => options.onStart?.();
  utterance.onend = () => options.onEnd?.();
  utterance.onerror = () => options.onEnd?.();
  window.speechSynthesis.speak(utterance);
}

export function stopSpeaking() {
  if ("speechSynthesis" in window) {
    window.speechSynthesis.cancel();
  }
}

export function playChime() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(660, ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.12);
    gain.gain.setValueAtTime(0.08, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.25);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.25);
  } catch {
    // Ignore audio context autoplay restrictions
  }
}

export function startDictation(lang, onTranscript, onError, onEnd) {
  const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Rec) {
    onError("Voice dictation is not supported in this browser. Try Chrome or Edge.");
    return null;
  }
  const recognition = new Rec();
  recognition.lang = lang || "en-US";
  recognition.interimResults = true;
  recognition.continuous = true;

  recognition.onresult = (event) => {
    let finalChunk = "";
    let interimChunk = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      const res = event.results[i];
      if (res.isFinal) {
        finalChunk += res[0].transcript;
      } else {
        interimChunk += res[0].transcript;
      }
    }
    if (finalChunk) onTranscript(finalChunk, true);
    else if (interimChunk) onTranscript(interimChunk, false);
  };

  recognition.onerror = (e) => {
    onError(`Microphone error: ${e.error}`);
    onEnd();
  };
  recognition.onend = () => onEnd();
  recognition.start();

  return {
    stop: () => {
      try {
        recognition.stop();
      } catch {
        // already stopped
      }
    },
  };
}
