import React, { useEffect, useRef, useState } from "react";
import toast from "react-hot-toast";
import "./DiseaseDetection.css";
import { detectDisease } from "../api/diseaseAPI";
import { useLanguage } from "../context/LanguageContext";
import { SpeakButton } from "../components/VoiceControls";

function DiseaseDetection() {
  const { language, t, translateDynamic } = useLanguage();
  const [image, setImage] = useState(null);
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [translatedResult, setTranslatedResult] = useState(null);
  const [translating, setTranslating] = useState(false);
  const [loading, setLoading] = useState(false);
  const [cropType, setCropType] = useState("");
  const fileInputRef = useRef(null);

  const supportedCrops = ["Blackgram"];

  useEffect(() => {
    return () => {
      if (preview) {
        URL.revokeObjectURL(preview);
      }
    };
  }, [preview]);

  const setSelectedFile = (file) => {
    if (!file) return;
    if (!file.type.startsWith("image/")) {
      toast.error("Please upload a valid image file");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      toast.error("Image size should be less than 5MB");
      return;
    }
    if (preview) {
      URL.revokeObjectURL(preview);
    }
    setImage(file);
    setPreview(URL.createObjectURL(file));
    setResult(null);
    setTranslatedResult(null);
  };

  const handleImageChange = (e) => {
    setSelectedFile(e.target.files[0]);
  };

  const handleDetect = async () => {
    if (!image) {
      toast.error("Please upload a leaf image");
      return;
    }

    setLoading(true);
    setResult(null);
    setTranslatedResult(null);

    try {
      const response = await detectDisease(image, cropType || "unknown");
      if (response.success === false || response.error) {
        throw new Error(response.message || response.error || "Disease detection failed");
      }
      setResult(response);
      if (language !== "en" && response.detection) {
        translateResultView(response, language);
      }
      if (response.is_unknown_or_unsupported) {
        toast("Could not confirm a supported crop leaf. Please upload a clear close-up photo.", { icon: "⚠️" });
      } else {
        toast.success("Leaf disease analysis completed!");
      }
    } catch (error) {
      console.error("Disease detection error:", error);
      const message =
        error.response?.data?.detail ||
        error.response?.data?.message ||
        error.message ||
        "Unable to analyze the image";
      toast.error(message);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = () => {
    if (preview) {
      URL.revokeObjectURL(preview);
    }
    setImage(null);
    setPreview(null);
    setResult(null);
    setTranslatedResult(null);
    setCropType("");
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleDragOver = (e) => e.preventDefault();

  const handleDrop = (e) => {
    e.preventDefault();
    setSelectedFile(e.dataTransfer.files[0]);
  };

  const getConfidenceColor = (pct) => {
    if (pct >= 85) return "#2e7d32";
    if (pct >= 65) return "#ef6c00";
    return "#d32f2f";
  };

  const translateResultView = async (resObj, targetLang = language) => {
    if (!resObj?.detection || targetLang === "en") {
      setTranslatedResult(null);
      return;
    }
    setTranslating(true);
    try {
      const d = resObj.detection;
      const tr = resObj.treatment || {};
      const symptoms = d.symptoms || [];
      const fields = [
        d.disease || "",
        tr.chemical || "",
        tr.organic || "",
        tr.prevention || "",
        resObj.disclaimer || "",
        ...symptoms,
      ];
      const out = await translateDynamic(fields, targetLang);
      setTranslatedResult({
        disease: out[0],
        chemical: out[1],
        organic: out[2],
        prevention: out[3],
        disclaimer: out[4],
        symptoms: out.slice(5),
      });
    } catch {
      // keep English if translation service is unavailable
    } finally {
      setTranslating(false);
    }
  };

  useEffect(() => {
    if (!result) return;
    if (language === "en") {
      setTranslatedResult(null);
    } else {
      translateResultView(result, language);
    }
  }, [language]);

  const detection = result?.detection;
  const treatment = result?.treatment;
  const displayDisease = translatedResult?.disease || detection?.disease;
  const displaySymptoms = translatedResult?.symptoms || detection?.symptoms || [];
  const displayTreatment = treatment
    ? {
        chemical: translatedResult?.chemical || treatment.chemical,
        organic: translatedResult?.organic || treatment.organic,
        prevention: translatedResult?.prevention || treatment.prevention,
      }
    : null;
  const displayDisclaimer = translatedResult?.disclaimer || result?.disclaimer;
  const confidencePct = detection?.confidence_pct ?? Math.round((detection?.confidence || 0) * 100);
  const spokenSummary = detection
    ? `${displayDisease}. ${displaySymptoms.join(". ")}. ${
        displayTreatment
          ? `Chemical: ${displayTreatment.chemical}. Organic: ${displayTreatment.organic}. Prevention: ${displayTreatment.prevention}`
          : ""
      }`
    : "";

  return (
    <div className="disease-page">
      <div className="disease-header">
        <h1>{t("dis_title")}</h1>
        <p>{t("dis_sub")}</p>
      </div>

      <div className="disease-container">
        <div className="upload-card">
          <h2>{t("dis_upload")}</h2>

          <div
            className={`upload-area ${preview ? "has-image" : ""}`}
            onClick={() => fileInputRef.current?.click()}
            onDragOver={handleDragOver}
            onDrop={handleDrop}
          >
            {preview ? (
              <img src={preview} alt="Preview" className="image-preview" />
            ) : (
              <div className="upload-placeholder">
                <span className="upload-icon">📤</span>
                <p>{t("dis_drop")}</p>
                <p className="upload-hint">JPG, PNG, WEBP, BMP up to 5MB</p>
              </div>
            )}
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleImageChange}
              accept="image/*"
              className="file-input"
            />
          </div>

          <div className="crop-selector">
            <label htmlFor="cropType">Select Crop (Optional)</label>
            <select
              id="cropType"
              value={cropType}
              onChange={(e) => setCropType(e.target.value)}
              className="crop-select"
              disabled={loading}
            >
              <option value="">-- Auto-detect Crop --</option>
              {supportedCrops.map((crop) => (
                <option key={crop} value={crop}>{crop}</option>
              ))}
            </select>
          </div>

          <div className="action-buttons">
            <button
              onClick={handleDetect}
              className="btn btn-primary detect-btn"
              disabled={!image || loading}
            >
              {loading ? t("dis_detecting") : t("dis_detect")}
            </button>

            {preview && (
              <button
                onClick={handleReset}
                className="btn btn-outline reset-btn"
                disabled={loading}
              >
                {t("dis_reset")}
              </button>
            )}
          </div>

          <div className="upload-tips">
            <h4>📋 Supported Crops &amp; Photo Tips:</h4>
            <ul>
              <li>Supported Blackgram conditions: Anthracnose, Leaf Crinkle, Powdery Mildew, Yellow Mosaic, and Healthy</li>
              <li>Non-leaf or unclear photos are automatically flagged so you can retake a clearer shot</li>
              <li>Take the photo in bright natural daylight focusing on a single leaf</li>
            </ul>
          </div>
        </div>

        <div className="results-card">
          {loading && (
            <div className="loading-container">
              <div className="spinner"></div>
              <p>Analyzing your leaf image...</p>
            </div>
          )}

          {!loading && !result && (
            <div className="empty-state">
              <div className="empty-icon">🌱</div>
              <h3>No analysis yet</h3>
              <p>Upload a leaf photo on the left to inspect crop health and view remedies</p>
            </div>
          )}

          {!loading && result && detection && (
            <div className="result-card">
              <div className="result-header">
                <h3>
                  {result.is_unknown_or_unsupported
                    ? "⚠️ Unconfirmed / Unsupported Image"
                    : "🔍 Diagnosis Result"}
                </h3>
                <div style={{ display: "flex", gap: "0.45rem", alignItems: "center" }}>
                  {translating && <span style={{ fontSize: "0.8rem", color: "#546e7a" }}>{t("translating")}</span>}
                  <SpeakButton text={spokenSummary} compact />
                </div>
              </div>

              {result.warning && (
                <div
                  style={{
                    background: "#fff8e1",
                    borderLeft: "4px solid #f57c00",
                    padding: "0.75rem",
                    borderRadius: "8px",
                    marginBottom: "1rem",
                    color: "#7c2d12",
                    fontSize: "0.9rem",
                  }}
                >
                  <strong>Notice:</strong>{" "}
                  {result.is_unknown_or_unsupported
                    ? "The uploaded photo could not be confidently matched to a supported crop leaf. Please retake a clear close-up in daylight."
                    : result.warning}
                </div>
              )}

              <div className="disease-name">
                <h2>{displayDisease}</h2>
                {detection.scientific_name && !result.is_unknown_or_unsupported && (
                  <p className="scientific-name">{detection.scientific_name}</p>
                )}
              </div>

              <div className="confidence-meter">
                <div className="confidence-label">
                  <span>Diagnosis Confidence</span>
                  <span style={{ color: getConfidenceColor(confidencePct) }}>
                    {confidencePct}%
                  </span>
                </div>
                <div className="progress-bar">
                  <div
                    className="progress-fill"
                    style={{
                      width: `${confidencePct}%`,
                      backgroundColor: getConfidenceColor(confidencePct),
                    }}
                  ></div>
                </div>
              </div>

              <div className="severity-badge">
                <span className="severity-label">Severity:</span>
                <span className={`severity-value ${(detection.severity || "unknown").toLowerCase()}`}>
                  {detection.severity}
                </span>
              </div>

              {displaySymptoms.length > 0 && (
                <div className="symptoms-section">
                  <h4>⚠️ Key Symptoms</h4>
                  <ul className="symptoms-list">
                    {displaySymptoms.map((symptom, index) => (
                      <li key={index}>{symptom}</li>
                    ))}
                  </ul>
                </div>
              )}

              {displayTreatment && (
                <div className="treatment-section">
                  <h4>💊 Management &amp; Treatment</h4>
                  <div className="treatment-item chemical">
                    <span className="treatment-icon">🧪</span>
                    <div>
                      <strong>Chemical:</strong>
                      <p>{displayTreatment.chemical}</p>
                    </div>
                  </div>
                  <div className="treatment-item organic">
                    <span className="treatment-icon">🌱</span>
                    <div>
                      <strong>Organic / Bio:</strong>
                      <p>{displayTreatment.organic}</p>
                    </div>
                  </div>
                  <div className="treatment-item prevention">
                    <span className="treatment-icon">🛡️</span>
                    <div>
                      <strong>Prevention:</strong>
                      <p>{displayTreatment.prevention}</p>
                    </div>
                  </div>
                </div>
              )}

              {!result.is_unknown_or_unsupported && detection.alternatives?.length > 0 && (
                <div style={{ marginTop: "0.9rem", fontSize: "0.88rem", color: "#546e7a" }}>
                  <strong>Other possibilities:</strong>{" "}
                  {detection.alternatives
                    .map((a) => `${a.disease} (${Math.round(a.confidence * 100)}%)`)
                    .join(" • ")}
                </div>
              )}

              <div className="disclaimer">
                <p>⚠️ {displayDisclaimer}</p>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default DiseaseDetection;
