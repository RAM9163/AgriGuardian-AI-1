import React, { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getChatInfo, sendChatMessage } from "../api/chatAPI";
import { MicButton, SpeakButton } from "./VoiceControls";
import "./ChatWidget.css";

function ChatWidget() {
  const { selectedDistrict } = useDistrict();
  const { language, languageName, setLanguage, languages, t } = useLanguage();
  const [messages, setMessages] = useState([
    {
      text: t("chat_welcome"),
      sender: "bot",
      timestamp: new Date().toLocaleTimeString(),
    },
  ]);

  const [input, setInput] = useState("");
  const [isOpen, setIsOpen] = useState(false);
  const [isTyping, setIsTyping] = useState(false);
  const [llmStatus, setLlmStatus] = useState(null);
  const [sessionId] = useState(() => `widget_${Math.random().toString(36).substring(2, 10)}`);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (isOpen) {
      inputRef.current?.focus();
      getChatInfo().then(setLlmStatus).catch(() => {});
    }
  }, [isOpen]);

  const sendMessage = async (overrideText = null) => {
    const textToSend = (overrideText !== null ? overrideText : input).trim();
    if (!textToSend || isTyping) return;

    const userMessage = {
      text: textToSend,
      sender: "user",
      timestamp: new Date().toLocaleTimeString(),
    };
    setMessages((prev) => [...prev, userMessage]);
    if (overrideText === null) setInput("");
    setIsTyping(true);

    try {
      const data = await sendChatMessage({
        message: textToSend,
        district: selectedDistrict,
        sessionId,
        language: languageName,
      });

      setMessages((prev) => [
        ...prev,
        {
          text: data.response || "I am here to assist with Andhra Pradesh farming queries.",
          sender: "bot",
          timestamp: new Date().toLocaleTimeString(),
        },
      ]);
    } catch (error) {
      console.error("Chat error:", error);
      const detail = error.response?.data?.detail;
      setMessages((prev) => [
        ...prev,
        {
          text: detail
            ? `Backend error: ${detail}`
            : "Unable to connect to AgriGuardian backend right now. Please verify the API server is running.",
          sender: "bot",
          timestamp: new Date().toLocaleTimeString(),
          isError: true,
        },
      ]);
      toast.error(detail || "Failed to get response from AI Assistant");
    } finally {
      setIsTyping(false);
    }
  };

  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const renderMessage = (text) => {
    const parts = String(text).split(/(\*\*.*?\*\*)/g);
    return parts.map((part, idx) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={idx}>{part.slice(2, -2)}</strong>
      ) : (
        part
      )
    );
  };

  const clearChat = () => {
    setMessages([
      {
        text: t("chat_welcome"),
        sender: "bot",
        timestamp: new Date().toLocaleTimeString(),
      },
    ]);
  };

  const suggestions = [
    `Best crops for ${selectedDistrict}?`,
    "Blackgram Yellow Mosaic control",
    `Soil profile of ${selectedDistrict}`,
    `Mandi prices in ${selectedDistrict}`,
  ];

  return (
    <div className="chat-widget-container">
      <button
        className={`chat-toggle-btn ${isOpen ? "open" : ""}`}
        onClick={() => setIsOpen(!isOpen)}
        aria-label="Toggle AI Farming Assistant"
      >
        {isOpen ? "✕" : "💬"}
        {!isOpen && <span className="notification-dot"></span>}
      </button>

      {isOpen && (
        <div className="chat-window">
          <div className="chat-header">
            <div className="chat-header-info">
              <h3>🤖 AgriGuardian AI</h3>
              <span className="chat-status">
                {selectedDistrict}, AP{llmStatus && !llmStatus.llm_configured ? " • Setup Needed" : ""}
              </span>
            </div>
            <div className="chat-header-actions" style={{ alignItems: "center" }}>
              <select
                aria-label="Chat Language"
                value={language}
                onChange={(e) => setLanguage(e.target.value)}
                style={{
                  background: "rgba(255,255,255,0.18)",
                  color: "#fff",
                  border: "1px solid rgba(255,255,255,0.35)",
                  borderRadius: "8px",
                  padding: "2px 6px",
                  fontSize: "0.72rem",
                  width: "auto",
                }}
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code} style={{ color: "#111" }}>
                    {l.nativeLabel}
                  </option>
                ))}
              </select>
              <button onClick={clearChat} className="clear-btn" title={t("adv_clear")}>🗑️</button>
              <button onClick={() => setIsOpen(false)} className="close-btn">✕</button>
            </div>
          </div>

          <div className="chat-messages">
            {messages.map((msg, index) => (
              <div
                key={index}
                className={`message ${msg.sender === "user" ? "user-message" : "bot-message"} ${msg.isError ? "error-message" : ""}`}
              >
                <div className="message-avatar">{msg.sender === "user" ? "👤" : "🤖"}</div>
                <div className="message-content">
                  <div className="message-text" style={{ whiteSpace: "pre-line" }}>{renderMessage(msg.text)}</div>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginTop: "0.35rem" }}>
                    {msg.sender === "bot" && !msg.isError && <SpeakButton text={msg.text} compact />}
                    <div className="message-time" style={{ marginTop: 0, marginLeft: "auto" }}>{msg.timestamp}</div>
                  </div>
                </div>
              </div>
            ))}

            {isTyping && (
              <div className="message bot-message">
                <div className="message-avatar">🤖</div>
                <div className="message-content">
                  <div className="typing-indicator"><span></span><span></span><span></span></div>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {messages.length < 3 && (
            <div className="suggestions">
              <p className="suggestions-title">💬 Try asking:</p>
              <div className="suggestion-chips">
                {suggestions.map((s, i) => (
                  <button key={i} className="suggestion-chip" onClick={() => sendMessage(s)}>
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="chat-input-area">
            <MicButton
              disabled={isTyping}
              onTranscript={(spoken) => {
                setInput(spoken);
                sendMessage(spoken);
              }}
            />
            <input
              ref={inputRef}
              type="text"
              placeholder={t("adv_placeholder", { district: selectedDistrict })}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              className="chat-input"
              disabled={isTyping}
            />
            <button
              onClick={() => sendMessage()}
              className="send-btn"
              disabled={!input.trim() || isTyping}
            >
              {isTyping ? "..." : "📤"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export default ChatWidget;
