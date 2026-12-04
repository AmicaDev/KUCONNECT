// Web Speech API client for voice input (SpeechRecognition) and read-aloud (SpeechSynthesis).

export function isSpeechRecognitionSupported() {
  return typeof window !== "undefined" && ("SpeechRecognition" in window || "webkitSpeechRecognition" in window);
}

export function isSpeechSynthesisSupported() {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

let activeRecognition = null;
let isListening = false;

export function startListening({ onResult, onError, onEnd, lang = "en-UG" } = {}) {
  if (!isSpeechRecognitionSupported()) {
    onError && onError(new Error("Voice speech recognition is not supported in this browser."));
    return null;
  }

  stopListening();

  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const recognition = new SpeechRec();
  recognition.lang = lang;
  recognition.interimResults = true;
  recognition.continuous = false;
  recognition.maxAlternatives = 1;

  recognition.onstart = () => {
    isListening = true;
  };

  recognition.onresult = (event) => {
    let transcript = "";
    for (let i = event.resultIndex; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript;
    }
    const isFinal = event.results[event.results.length - 1].isFinal;
    onResult && onResult(transcript, isFinal);
  };

  recognition.onerror = (event) => {
    isListening = false;
    onError && onError(event.error);
  };

  recognition.onend = () => {
    isListening = false;
    onEnd && onEnd();
  };

  activeRecognition = recognition;
  try {
    recognition.start();
  } catch (err) {
    isListening = false;
    onError && onError(err);
  }
  return recognition;
}

export function stopListening() {
  if (activeRecognition) {
    try {
      activeRecognition.stop();
    } catch (e) {}
    activeRecognition = null;
  }
  isListening = false;
}

export function getIsListening() {
  return isListening;
}

// ------------------------------------------------------------------ Speech Synthesis (Read-Aloud)

let currentUtterance = null;

export function speak(text, { lang = "en-GB", rate = 1.0, pitch = 1.0, onStart, onEnd, onError } = {}) {
  if (!isSpeechSynthesisSupported()) {
    onError && onError(new Error("Speech synthesis is not supported in this browser."));
    return;
  }

  stopSpeaking();

  // Strip Markdown characters and URLs for natural speech
  const clean = text
    .replace(/\*\*(.*?)\*\*/g, "$1")
    .replace(/[-*•]\s+/g, "")
    .replace(/https?:\/\/\S+/g, "")
    .trim();

  if (!clean) return;

  const utterance = new SpeechSynthesisUtterance(clean);
  utterance.lang = lang;
  utterance.rate = rate;
  utterance.pitch = pitch;

  // Attempt to select an English or Swahili voice if available
  const voices = window.speechSynthesis.getVoices();
  const matchedVoice = voices.find((v) => v.lang.startsWith(lang.slice(0, 2)));
  if (matchedVoice) utterance.voice = matchedVoice;

  utterance.onstart = () => {
    currentUtterance = utterance;
    onStart && onStart();
  };

  utterance.onend = () => {
    currentUtterance = null;
    onEnd && onEnd();
  };

  utterance.onerror = (err) => {
    currentUtterance = null;
    onError && onError(err);
  };

  window.speechSynthesis.speak(utterance);
}

export function stopSpeaking() {
  if (isSpeechSynthesisSupported() && window.speechSynthesis.speaking) {
    window.speechSynthesis.cancel();
  }
  currentUtterance = null;
}
