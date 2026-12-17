import React, { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { analyzeSoil, getDistrictSoil } from "../api/soilAPI";
import { SpeakButton } from "../components/VoiceControls";
import "./AgriguardianPages.css";

function SoilAnalysis() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { language, t, translateDynamic } = useLanguage();
  const [translatedTips, setTranslatedTips] = useState(null);
  const [districtSoil, setDistrictSoil] = useState(null);
  const [ph, setPh] = useState("7.2");
  const [nitrogen, setNitrogen] = useState("");
  const [phosphorus, setPhosphorus] = useState("");
  const [potassium, setPotassium] = useState("");
  const [organicCarbon, setOrganicCarbon] = useState("");
  const [ec, setEc] = useState("");
  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let active = true;
    getDistrictSoil(selectedDistrict)
      .then((data) => {
        if (!active) return;
        setDistrictSoil(data);
        const p = data.primary_profile;
        if (p?.ph != null) setPh(String(p.ph));
        setNitrogen(p?.nitrogen_kg_ha != null ? String(p.nitrogen_kg_ha) : "");
        setPhosphorus(p?.phosphorus_kg_ha != null ? String(p.phosphorus_kg_ha) : "");
        setPotassium(p?.potassium_kg_ha != null ? String(p.potassium_kg_ha) : "");
        setOrganicCarbon(p?.organic_carbon_pct != null ? String(p.organic_carbon_pct) : "");
        setAnalysis(null);
      })
      .catch((err) => console.error("Failed to fetch soil profile:", err));
    return () => {
      active = false;
    };
  }, [selectedDistrict]);

  const handleAnalyze = async (e) => {
    e.preventDefault();
    const phNum = Number(ph);
    if (Number.isNaN(phNum) || phNum < 3.0 || phNum > 10.5) {
      toast.error("Please enter a valid Soil pH between 3.0 and 10.5");
      return;
    }

    setLoading(true);
    try {
      const payload = {
        district: selectedDistrict,
        ph: phNum,
        nitrogen_kg_ha: nitrogen !== "" ? Number(nitrogen) : null,
        phosphorus_kg_ha: phosphorus !== "" ? Number(phosphorus) : null,
        potassium_kg_ha: potassium !== "" ? Number(potassium) : null,
        organic_carbon_pct: organicCarbon !== "" ? Number(organicCarbon) : null,
        ec_ds_m: ec !== "" ? Number(ec) : null,
      };
      const res = await analyzeSoil(payload);
      setAnalysis(res);
      setTranslatedTips(null);
      if (language !== "en" && res?.fertilizer_and_management_advice?.length) {
        translateDynamic(res.fertilizer_and_management_advice, language)
          .then(setTranslatedTips)
          .catch(() => {});
      }
      toast.success("Soil Health Card analysis completed!");
    } catch (err) {
      toast.error(err.response?.data?.detail || "Soil analysis failed");
    } finally {
      setLoading(false);
    }
  };

  const ratingBadge = (rating) => {
    if (rating === "High") return "ag-badge ag-badge-green";
    if (rating === "Medium") return "ag-badge ag-badge-amber";
    return "ag-badge ag-badge-red";
  };

  useEffect(() => {
    if (!analysis?.fertilizer_and_management_advice) return;
    if (language === "en") {
      setTranslatedTips(null);
    } else {
      translateDynamic(analysis.fertilizer_and_management_advice, language)
        .then(setTranslatedTips)
        .catch(() => {});
    }
  }, [language]);

  const primary = districtSoil?.primary_profile;
  const displayTips = translatedTips || analysis?.fertilizer_and_management_advice || [];

  return (
    <div className="ag-page">
      <div className="ag-header">
        <div>
          <h1>{t("soil_title")}</h1>
          <p className="ag-subtitle">{t("soil_sub")}</p>
        </div>

        <div className="ag-district-bar">
          <span>📍 AP District:</span>
          <select value={selectedDistrict} onChange={(e) => setSelectedDistrict(e.target.value)}>
            {districts.map((d) => (
              <option key={d.name} value={d.name}>{d.name}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="ag-card" style={{ marginBottom: "1.5rem" }}>
        <h2>📍 Verified Soil Profile — {selectedDistrict} ({districtSoil?.agro_climatic_zone || "AP"})</h2>
        {primary ? (
          <>
            <p><strong>Dominant Soil Types:</strong> {primary.soil_type || "Not specified"}</p>
            <p className="ag-stat-meta"><strong>Source:</strong> {primary.source_name}</p>
            {districtSoil?.has_verified_numeric_lab_data ? (
              <div className="ag-grid-4" style={{ marginTop: "0.9rem", marginBottom: 0 }}>
                <div className="ag-stat-card">
                  <div className="ag-stat-label">pH</div>
                  <div className="ag-stat-value">{primary.ph ?? "N/A"}</div>
                </div>
                <div className="ag-stat-card">
                  <div className="ag-stat-label">Available Nitrogen (N)</div>
                  <div className="ag-stat-value">{primary.nitrogen_kg_ha != null ? `${primary.nitrogen_kg_ha} kg/ha` : "Not reported"}</div>
                </div>
                <div className="ag-stat-card">
                  <div className="ag-stat-label">Available Phosphorus (P)</div>
                  <div className="ag-stat-value">{primary.phosphorus_kg_ha != null ? `${primary.phosphorus_kg_ha} kg/ha` : "Not reported"}</div>
                </div>
                <div className="ag-stat-card">
                  <div className="ag-stat-label">Available Potassium (K)</div>
                  <div className="ag-stat-value">{primary.potassium_kg_ha != null ? `${primary.potassium_kg_ha} kg/ha` : "Not reported"}</div>
                </div>
              </div>
            ) : (
              <div className="ag-alert ag-alert-warn" style={{ marginTop: "0.75rem", marginBottom: 0 }}>
                <strong>Soil Health Card Input Needed:</strong> Detailed district lab NPK/pH averages are not available for {selectedDistrict}.
                Enter your farm&apos;s Soil Health Card readings below to receive personalized fertilizer and soil amendment advice.
              </div>
            )}
          </>
        ) : (
          <p>Loading district soil profile...</p>
        )}
      </div>

      <div className="ag-grid-2">
        <div className="ag-card">
          <h2>📝 Analyze Your Soil Health Card</h2>
          <form onSubmit={handleAnalyze}>
            <div className="ag-form-grid">
              <div className="ag-field">
                <label htmlFor="soil-ph">Soil pH *</label>
                <input id="soil-ph" type="number" step="0.01" min="3.0" max="10.5" required value={ph} onChange={(e) => setPh(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="soil-n">Nitrogen N (kg/ha)</label>
                <input id="soil-n" type="number" step="0.1" min="0" max="1500" placeholder="Low < 280" value={nitrogen} onChange={(e) => setNitrogen(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="soil-p">Phosphorus P (kg/ha)</label>
                <input id="soil-p" type="number" step="0.1" min="0" max="500" placeholder="Low < 10" value={phosphorus} onChange={(e) => setPhosphorus(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="soil-k">Potassium K (kg/ha)</label>
                <input id="soil-k" type="number" step="0.1" min="0" max="1500" placeholder="Low < 120" value={potassium} onChange={(e) => setPotassium(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="soil-oc">Organic Carbon (%)</label>
                <input id="soil-oc" type="number" step="0.01" min="0" max="5" placeholder="e.g. 0.45" value={organicCarbon} onChange={(e) => setOrganicCarbon(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="soil-ec">EC (dS/m)</label>
                <input id="soil-ec" type="number" step="0.01" min="0" max="20" placeholder="Normal < 1.0" value={ec} onChange={(e) => setEc(e.target.value)} />
              </div>
            </div>

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? t("soil_loading") : t("soil_btn")}
            </button>
          </form>
        </div>

        <div className="ag-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.75rem" }}>
            <h2 style={{ marginBottom: 0 }}>📊 Soil Health Evaluation &amp; Amendments</h2>
            {displayTips.length > 0 && <SpeakButton compact text={displayTips.join(". ")} />}
          </div>
          {!analysis ? (
            <div className="ag-alert ag-alert-info">
              Enter your Soil Health Card pH and nutrient values to receive ICAR/ANGRAU fertility ratings, amendment advice, and compatible AP crops.
            </div>
          ) : (
            <>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem", marginBottom: "0.9rem" }}>
                <span className="ag-badge ag-badge-blue">
                  pH {analysis.evaluation.ph.value}: {analysis.evaluation.ph.status}
                </span>
                {analysis.evaluation.nitrogen && (
                  <span className={ratingBadge(analysis.evaluation.nitrogen.rating)}>
                    N: {analysis.evaluation.nitrogen.value} kg/ha ({analysis.evaluation.nitrogen.rating})
                  </span>
                )}
                {analysis.evaluation.phosphorus && (
                  <span className={ratingBadge(analysis.evaluation.phosphorus.rating)}>
                    P: {analysis.evaluation.phosphorus.value} kg/ha ({analysis.evaluation.phosphorus.rating})
                  </span>
                )}
                {analysis.evaluation.potassium && (
                  <span className={ratingBadge(analysis.evaluation.potassium.rating)}>
                    K: {analysis.evaluation.potassium.value} kg/ha ({analysis.evaluation.potassium.rating})
                  </span>
                )}
                {analysis.evaluation.organic_carbon && (
                  <span className={ratingBadge(analysis.evaluation.organic_carbon.rating)}>
                    OC: {analysis.evaluation.organic_carbon.value}% ({analysis.evaluation.organic_carbon.rating})
                  </span>
                )}
              </div>

              <h3>Recommended Actions</h3>
              <ul className="ag-list">
                {displayTips.map((tip, i) => (
                  <li key={i}>{tip}</li>
                ))}
              </ul>

              {analysis.ph_compatible_ap_crops?.length > 0 && (
                <div style={{ marginTop: "1rem" }}>
                  <h3>pH-Compatible AP Crops</h3>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem" }}>
                    {analysis.ph_compatible_ap_crops.map((c) => (
                      <span key={c.name} className="ag-badge ag-badge-green">
                        {c.name} ({c.ph_min}–{c.ph_max})
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default SoilAnalysis;
