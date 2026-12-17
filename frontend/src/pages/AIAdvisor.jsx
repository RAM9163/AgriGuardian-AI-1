import React, { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getChatInfo, sendChatMessage } from "../api/chatAPI";
import { MicButton, SpeakButton } from "../components/VoiceControls";
import "./AIAdvisor.css";

function AIAdvisor() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { language, setLanguage, languages, languageName, t } = useLanguage();
  const messagesEndRef = useRef(null);

  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: t("chat_welcome"),
      timestamp: new Date().toISOString(),
    },
  ]);
  const [inputMessage, setInputMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId, setSessionId] = useState("");
  const [suggestions, setSuggestions] = useState([
    `Best crops for ${selectedDistrict} in Kharif?`,
    `Soil profile of ${selectedDistrict}`,
    "How to treat Blackgram Yellow Mosaic?",
    `Historical rainfall in ${selectedDistrict}`,
    `Mandi prices in ${selectedDistrict}`,
  ]);
  const [chatInfo, setChatInfo] = useState(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    setSuggestions([
      `Best crops for ${selectedDistrict} in Kharif?`,
      `Soil profile of ${selectedDistrict}`,
      "How to treat Blackgram Yellow Mosaic?",
      `Historical rainfall in ${selectedDistrict}`,
      `Mandi prices in ${selectedDistrict}`,
    ]);
  }, [selectedDistrict]);

  useEffect(() => {
    getChatInfo().then(setChatInfo).catch(() => {});
    const existing = localStorage.getItem("agriguardian_chat_session");
    if (existing) {
      setSessionId(existing);
    } else {
      const fresh = `ap_${Math.random().toString(36).substring(2, 10)}`;
      localStorage.setItem("agriguardian_chat_session", fresh);
      setSessionId(fresh);
    }
  }, []);

  const sendMessage = async (textToSend = inputMessage) => {
    if (loading || !textToSend.trim()) return;

    const userMsg = {
      role: "user",
      content: textToSend.trim(),
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInputMessage("");
    setLoading(true);

    try {
      const historyPayload = messages.slice(-6).map((m) => ({
        role: m.role,
        content: m.content,
        timestamp: m.timestamp,
      }));
      const data = await sendChatMessage({
        message: textToSend.trim(),
        district: selectedDistrict,
        sessionId,
        history: historyPayload,
        language: languageName,
      });

      const assistantMsg = {
        role: "assistant",
        content: data.response,
        timestamp: data.timestamp || new Date().toISOString(),
        follow_up: data.follow_up_questions,
        action_items: data.action_items,
      };
      setMessages((prev) => [...prev, assistantMsg]);

      if (data.suggestions?.length > 0) {
        setSuggestions(data.suggestions);
      }
    } catch (error) {
      toast.error(error.response?.data?.detail || "Failed to reach AI Farming Assistant");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    sendMessage();
  };

  const handleClearChat = () => {
    setMessages([
      {
        role: "assistant",
        content: t("chat_welcome"),
        timestamp: new Date().toISOString(),
      },
    ]);
    toast.success("Chat cleared");
  };

  const renderMessage = (content) => {
    const parts = String(content).split(/(\*\*.*?\*\*)/g);
    return parts.map((part, idx) =>
      part.startsWith("**") && part.endsWith("**") ? (
        <strong key={idx}>{part.slice(2, -2)}</strong>
      ) : (
        part
      )
    );
  };

  return (
    <div className="advisor-page">
      <div className="advisor-header">
        <div className="advisor-title">
          <h1>{t("adv_title")}</h1>
          <p>{t("adv_sub")}</p>
        </div>
        <div className="advisor-actions">
          <select
            aria-label="Advisor Language"
            value={language}
            onChange={(e) => setLanguage(e.target.value)}
            className="advisor-select"
          >
            {languages.map((l) => (
              <option key={l.code} value={l.code}>🌐 {l.nativeLabel}</option>
            ))}
          </select>
          <select
            aria-label="AI Assistant District"
            value={selectedDistrict}
            onChange={(e) => setSelectedDistrict(e.target.value)}
            className="advisor-select"
          >
            {districts.map((d) => (
              <option key={d.name} value={d.name}>{d.name}</option>
            ))}
          </select>
          <button onClick={handleClearChat} className="btn btn-outline advisor-clear-btn" title={t("adv_clear")}>
            {t("adv_clear")}
          </button>
        </div>
      </div>

      {chatInfo && (
        <div className="chat-info-banner">
          <span>📍 {selectedDistrict}</span>
          <span>
            🤖 {chatInfo.llm_configured ? "AI Assistant Ready" : "Assistant Setup Required"}
          </span>
          <span className="disclaimer">
            {chatInfo.llm_configured
              ? "Voice input (🎙️) and read-aloud (🔊) enabled in English, తెలుగు, and हिन्दी."
              : "AI service is currently unavailable. Please configure your API key."}
          </span>
        </div>
      )}

      <div className="chat-container">
        <div className="messages-area">
          {messages.map((msg, index) => (
            <div
              key={index}
              className={`message ${msg.role === "user" ? "user-message" : "assistant-message"}`}
            >
              <div className="message-avatar">{msg.role === "user" ? "👤" : "🤖"}</div>
              <div className="message-content">
                <div className="message-header">
                  <span className="message-sender">
                    {msg.role === "user" ? "You" : "AgriGuardian AI"}
                  </span>
                  <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                    {msg.role === "assistant" && <SpeakButton text={msg.content} compact />}
                    <span className="message-time">
                      {new Date(msg.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                    </span>
                  </div>
                </div>
                <div className="message-text" style={{ whiteSpace: "pre-line" }}>
                  {renderMessage(msg.content)}
                </div>

                {msg.role === "assistant" && msg.action_items?.length > 0 && (
                  <div className="action-items">
                    <strong>📋 Action Items:</strong>
                    <ul>
                      {msg.action_items.map((item, i) => <li key={i}>{item}</li>)}
                    </ul>
                  </div>
                )}

                {msg.role === "assistant" && msg.follow_up?.length > 0 && (
                  <div className="follow-up">
                    <strong>💡 Suggested follow-ups:</strong>
                    <div className="follow-up-buttons">
                      {msg.follow_up.map((q, i) => (
                        <button key={i} className="follow-up-btn" onClick={() => sendMessage(q)}>
                          {q}
                        </button>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="message assistant-message">
              <div className="message-avatar">🤖</div>
              <div className="message-content">
                <div className="typing-indicator"><span></span><span></span><span></span></div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {suggestions.length > 0 && !loading && (
          <div className="suggestions-area">
            <p className="suggestions-title">💬 Ask about {selectedDistrict}:</p>
            <div className="suggestions-list">
              {suggestions.map((s, i) => (
                <button key={i} className="suggestion-chip" onClick={() => sendMessage(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit} className="chat-input-form">
          <MicButton
            disabled={loading}
            onTranscript={(spoken) => {
              setInputMessage(spoken);
              sendMessage(spoken);
            }}
          />
          <input
            type="text"
            value={inputMessage}
            onChange={(e) => setInputMessage(e.target.value)}
            placeholder={t("adv_placeholder", { district: selectedDistrict })}
            className="chat-input"
            disabled={loading}
          />
          <button type="submit" className="send-button" disabled={loading || !inputMessage.trim()}>
            {loading ? "..." : t("adv_send")}
          </button>
        </form>
      </div>
    </div>
  );
}

export default AIAdvisor;
