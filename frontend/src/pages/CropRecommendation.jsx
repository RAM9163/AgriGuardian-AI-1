import React, { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getCropProduction, recommendCrops } from "../api/cropAPI";
import { getDistrictSummary } from "../api/districtAPI";
import { SpeakButton } from "../components/VoiceControls";
import "./AgriguardianPages.css";

function CropRecommendation() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { language, t, translateDynamic } = useLanguage();
  const [translatedNotes, setTranslatedNotes] = useState({});
  const [season, setSeason] = useState("Kharif");
  const [temperature, setTemperature] = useState("");
  const [humidity, setHumidity] = useState("");
  const [rainfall, setRainfall] = useState("");
  const [ph, setPh] = useState("");
  const [nitrogen, setNitrogen] = useState("");
  const [phosphorus, setPhosphorus] = useState("");
  const [potassium, setPotassium] = useState("");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState(null);
  const [production, setProduction] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    const loadDefaults = async () => {
      try {
        const [sumRes, prodRes] = await Promise.all([
          getDistrictSummary(selectedDistrict),
          getCropProduction(selectedDistrict),
        ]);
        if (!active) return;
        setProduction(prodRes);

        const clim = (sumRes.seasonal_climate_averages || []).find(
          (c) => c.season.toLowerCase() === season.toLowerCase()
        ) || sumRes.seasonal_climate_averages?.[0];

        if (clim) {
          setTemperature(clim.avg_temp_c ?? "");
          setHumidity(clim.avg_humidity_pct ?? "");
          setRainfall(clim.avg_rainfall_mm ?? "");
        }

        const soil = sumRes.soil_profile;
        setPh(soil?.ph != null ? String(soil.ph) : "");
        setNitrogen(soil?.nitrogen_kg_ha != null ? String(soil.nitrogen_kg_ha) : "");
        setPhosphorus(soil?.phosphorus_kg_ha != null ? String(soil.phosphorus_kg_ha) : "");
        setPotassium(soil?.potassium_kg_ha != null ? String(soil.potassium_kg_ha) : "");
      } catch (err) {
        console.warn("Could not load district defaults:", err.message);
      }
    };
    loadDefaults();
    return () => {
      active = false;
    };
  }, [selectedDistrict, season]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      const payload = {
        district: selectedDistrict,
        season,
        temperature: temperature !== "" ? Number(temperature) : null,
        humidity: humidity !== "" ? Number(humidity) : null,
        rainfall: rainfall !== "" ? Number(rainfall) : null,
        ph: ph !== "" ? Number(ph) : null,
        nitrogen: nitrogen !== "" ? Number(nitrogen) : null,
        phosphorus: phosphorus !== "" ? Number(phosphorus) : null,
        potassium: potassium !== "" ? Number(potassium) : null,
        top_k: 5,
      };
      const data = await recommendCrops(payload);
      setResult(data);
      setTranslatedNotes({});
      if (language !== "en" && data?.recommendations?.length) {
        translateNotes(data.recommendations, language);
      }
      toast.success(`Generated crop recommendations for ${selectedDistrict}`);
    } catch (err) {
      const msg = err.response?.data?.detail || err.message || "Failed to generate recommendations";
      setError(msg);
      toast.error(msg);
    } finally {
      setLoading(false);
    }
  };

  const translateNotes = async (recs, targetLang = language) => {
    if (!recs?.length || targetLang === "en") {
      setTranslatedNotes({});
      return;
    }
    try {
      const flat = [];
      const mapping = [];
      recs.forEach((r) => {
        (r.agronomic_notes || []).forEach((n, idx) => {
          flat.push(n);
          mapping.push([r.crop, idx]);
        });
      });
      if (!flat.length) return;
      const out = await translateDynamic(flat, targetLang);
      const next = {};
      mapping.forEach(([crop, idx], i) => {
        if (!next[crop]) next[crop] = [];
        next[crop][idx] = out[i];
      });
      setTranslatedNotes(next);
    } catch {
      // keep English notes
    }
  };

  useEffect(() => {
    if (!result?.recommendations) return;
    if (language === "en") setTranslatedNotes({});
    else translateNotes(result.recommendations, language);
  }, [language]);

  return (
    <div className="ag-page">
      <div className="ag-header">
        <div>
          <h1>{t("crop_title")}</h1>
          <p className="ag-subtitle">{t("crop_sub")}</p>
        </div>

        <div className="ag-district-bar">
          <span>📍 AP District:</span>
          <select
            value={selectedDistrict}
            onChange={(e) => setSelectedDistrict(e.target.value)}
          >
            {districts.map((d) => (
              <option key={d.name} value={d.name}>{d.name}</option>
            ))}
          </select>
        </div>
      </div>

      <div className="ag-grid-2">
        <div className="ag-card">
          <h2>📋 Climate &amp; Soil Health Card Inputs</h2>
          <p className="ag-stat-meta" style={{ marginBottom: "1rem" }}>
            Climate fields auto-fill from seasonal averages for {selectedDistrict}.
            Add your Soil Health Card pH and NPK readings (optional) for soil-adjusted crop ranking.
          </p>

          <form onSubmit={handleSubmit}>
            <div className="ag-form-grid">
              <div className="ag-field">
                <label htmlFor="crop-season">Season</label>
                <select id="crop-season" value={season} onChange={(e) => setSeason(e.target.value)}>
                  <option value="Kharif">Kharif (Jun–Oct)</option>
                  <option value="Rabi">Rabi (Nov–Feb)</option>
                  <option value="Summer">Summer (Mar–May)</option>
                </select>
              </div>
              <div className="ag-field">
                <label htmlFor="crop-temp">Temperature (°C)</label>
                <input id="crop-temp" type="number" step="0.1" min="5" max="50" value={temperature} onChange={(e) => setTemperature(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-hum">Humidity (%)</label>
                <input id="crop-hum" type="number" step="0.1" min="5" max="100" value={humidity} onChange={(e) => setHumidity(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-rain">Seasonal Rainfall (mm)</label>
                <input id="crop-rain" type="number" step="0.1" min="0" max="3500" value={rainfall} onChange={(e) => setRainfall(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-ph">Soil pH (optional)</label>
                <input id="crop-ph" type="number" step="0.1" min="3" max="10.5" placeholder="e.g. 7.2" value={ph} onChange={(e) => setPh(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-n">Nitrogen N kg/ha (optional)</label>
                <input id="crop-n" type="number" step="1" min="0" max="1500" placeholder="e.g. 240" value={nitrogen} onChange={(e) => setNitrogen(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-p">Phosphorus P kg/ha (optional)</label>
                <input id="crop-p" type="number" step="0.5" min="0" max="500" placeholder="e.g. 22" value={phosphorus} onChange={(e) => setPhosphorus(e.target.value)} />
              </div>
              <div className="ag-field">
                <label htmlFor="crop-k">Potassium K kg/ha (optional)</label>
                <input id="crop-k" type="number" step="1" min="0" max="1500" placeholder="e.g. 210" value={potassium} onChange={(e) => setPotassium(e.target.value)} />
              </div>
            </div>

            {error && <div className="ag-alert ag-alert-error">❌ {error}</div>}

            <button type="submit" className="btn btn-primary" disabled={loading}>
              {loading ? t("crop_loading") : t("crop_btn")}
            </button>
          </form>
        </div>

        <div className="ag-card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.75rem" }}>
            <h2 style={{ marginBottom: 0 }}>{t("crop_results")}</h2>
            {result?.recommendations?.length > 0 && (
              <SpeakButton
                compact
                text={result.recommendations
                  .map((r, i) => `${i + 1}. ${r.crop}, match ${Math.round(r.rf_probability * 100)} percent. ${(translatedNotes[r.crop] || r.agronomic_notes || []).join(". ")}`)
                  .join(" ")}
              />
            )}
          </div>
          {!result && !loading && (
            <div className="ag-alert ag-alert-info">
              Select your Andhra Pradesh district and season, optionally add Soil Health Card readings, and click <strong>Get Recommended Crops</strong>.
            </div>
          )}

          {result && (
            <div>
              <p className="ag-stat-meta" style={{ marginBottom: "0.75rem" }}>
                <strong>District:</strong> {result.district} ({result.agro_climatic_zone} Zone) • <strong>Season:</strong> {result.season}
              </p>

              {result.recommendations?.map((rec, idx) => (
                <div
                  key={rec.crop}
                  style={{
                    padding: "0.85rem",
                    borderRadius: "10px",
                    border: idx === 0 ? "2px solid #2e7d32" : "1px solid #e0e0e0",
                    marginBottom: "0.75rem",
                  }}
                >
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                    <strong>#{idx + 1} {rec.crop}</strong>
                    <span className="ag-badge ag-badge-green">
                      Match: {(rec.rf_probability * 100).toFixed(0)}%
                    </span>
                  </div>
                  <div className="ag-stat-meta" style={{ marginTop: "0.3rem" }}>
                    Category: {rec.category}
                    {rec.msp_inr_per_quintal ? ` • MSP: ₹${rec.msp_inr_per_quintal}/qtl` : ""}
                    {rec.optimal_ph_range ? ` • Optimal pH: ${rec.optimal_ph_range}` : ""}
                    {rec.historical_avg_yield_t_ha ? ` • Avg Yield: ${rec.historical_avg_yield_t_ha} t/ha` : ""}
                  </div>
                  {(translatedNotes[rec.crop] || rec.agronomic_notes)?.length > 0 && (
                    <ul className="ag-list">
                      {(translatedNotes[rec.crop] || rec.agronomic_notes).map((n, i) => <li key={i}>{n}</li>)}
                    </ul>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {production?.top_crops_summary?.length > 0 && (
        <div className="ag-card">
          <h2>📊 Regional Crop Performance in {production.district}</h2>
          <div className="ag-table-wrap">
            <table className="ag-table">
              <thead>
                <tr>
                  <th>Crop</th>
                  <th>Season</th>
                  <th>Avg Area (ha)</th>
                  <th>Avg Production (tonnes)</th>
                  <th>Avg Yield (t/ha)</th>
                  <th>Years Recorded</th>
                </tr>
              </thead>
              <tbody>
                {production.top_crops_summary.map((row, idx) => (
                  <tr key={`${row.crop}-${row.season}-${idx}`}>
                    <td><strong>{row.crop}</strong></td>
                    <td>{row.season}</td>
                    <td>{Number(row.avg_area_ha).toLocaleString("en-IN")}</td>
                    <td>{Number(row.avg_production_tonnes).toLocaleString("en-IN")}</td>
                    <td>{row.avg_yield_t_ha}</td>
                    <td>{row.years_reported}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}

export default CropRecommendation;
