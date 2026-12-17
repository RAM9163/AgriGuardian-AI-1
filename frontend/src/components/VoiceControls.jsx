import React, { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { useLanguage } from "../context/LanguageContext";
import "./VoiceControls.css";

export function SpeakButton({ text, compact = false, className = "" }) {
  const { t, speakText, stopSpeaking, isSpeaking } = useLanguage();
  const [activeHere, setActiveHere] = useState(false);

  useEffect(() => {
    if (!isSpeaking) setActiveHere(false);
  }, [isSpeaking]);

  const handleClick = () => {
    if (activeHere && isSpeaking) {
      stopSpeaking();
      setActiveHere(false);
      return;
    }
    const ok = speakText(text);
    if (!ok) {
      toast.error("Voice playback is not supported in this browser.");
      return;
    }
    setActiveHere(true);
  };

  return (
    <button
      type="button"
      onClick={handleClick}
      className={`voice-btn ${activeHere && isSpeaking ? "speaking" : ""} ${compact ? "compact" : ""} ${className}`}
      title={activeHere && isSpeaking ? t("voice_stop") : t("voice_listen")}
      aria-label={activeHere && isSpeaking ? t("voice_stop") : t("voice_listen")}
    >
      {activeHere && isSpeaking ? t("voice_stop") : t("voice_listen")}
    </button>
  );
}

export function MicButton({ onTranscript, disabled = false, className = "" }) {
  const { speechLocale, t } = useLanguage();
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef(null);

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  const handleToggleMic = () => {
    const SpeechRecognition =
      typeof window !== "undefined" &&
      (window.SpeechRecognition || window.webkitSpeechRecognition);

    if (!SpeechRecognition) {
      toast.error("Voice input requires Chrome or Edge browser.");
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = speechLocale;
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => setListening(true);
    recognition.onend = () => setListening(false);
    recognition.onerror = (event) => {
      setListening(false);
      if (event.error !== "aborted") {
        toast.error(`Voice input error: ${event.error}`);
      }
    };
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript?.trim();
      if (transcript && onTranscript) {
        onTranscript(transcript);
      }
    };

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setListening(false);
    }
  };

  return (
    <button
      type="button"
      onClick={handleToggleMic}
      disabled={disabled}
      className={`mic-btn ${listening ? "listening" : ""} ${className}`}
      title={listening ? t("voice_listening") : `${t("voice_speak_hint")} (${speechLocale})`}
      aria-label={listening ? t("voice_listening") : t("voice_speak_hint")}
    >
      {listening ? "⏹" : "🎙️"}
    </button>
  );
}
