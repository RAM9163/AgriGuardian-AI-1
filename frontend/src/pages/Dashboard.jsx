import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getDistrictSummary } from "../api/districtAPI";
import { getWeatherForecast } from "../api/weatherAPI";
import { SpeakButton } from "../components/VoiceControls";
import "./AgriguardianPages.css";

function Dashboard() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { t } = useLanguage();
  const [summary, setSummary] = useState(null);
  const [weather, setWeather] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    const loadDashboard = async () => {
      setLoading(true);
      setError(null);
      try {
        const [sumRes, wxRes] = await Promise.allSettled([
          getDistrictSummary(selectedDistrict),
          getWeatherForecast(selectedDistrict, 3),
        ]);

        if (!active) return;

        if (sumRes.status === "fulfilled") {
          setSummary(sumRes.value);
        } else {
          setError("Could not load district summary from backend API.");
        }

        if (wxRes.status === "fulfilled") {
          setWeather(wxRes.value);
        }
      } catch (err) {
        if (active) {
          setError(err.message || "Failed to load dashboard.");
          toast.error("Unable to connect to AgriGuardian backend.");
        }
      } finally {
        if (active) setLoading(false);
      }
    };
    loadDashboard();
    return () => {
      active = false;
    };
  }, [selectedDistrict]);

  const distMeta = summary?.district;
  const soil = summary?.soil_profile;

  return (
    <div className="ag-page">
      <div className="ag-header">
        <div>
          <h1>{t("dash_title")}</h1>
          <p className="ag-subtitle">
            {t("dash_sub", { district: selectedDistrict })}
          </p>
        </div>

        <div className="ag-district-bar">
          <span>📍 District:</span>
          <select
            aria-label="Dashboard District Selector"
            value={selectedDistrict}
            onChange={(e) => setSelectedDistrict(e.target.value)}
          >
            {districts.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      {error && <div className="ag-alert ag-alert-error">❌ {error}</div>}

      {loading && !summary ? (
        <div className="ag-card">Loading Andhra Pradesh district insights...</div>
      ) : (
        <>
          <div className="ag-grid-4">
            <div className="ag-stat-card">
              <div className="ag-stat-label">Selected District</div>
              <div className="ag-stat-value">{distMeta?.name || selectedDistrict}</div>
              <div className="ag-stat-meta">
                Zone: {distMeta?.agro_climatic_zone || "—"} | HQ: {distMeta?.headquarters || "—"}
              </div>
            </div>

            <div className="ag-stat-card">
              <div className="ag-stat-label">Live Weather</div>
              <div className="ag-stat-value">
                {weather?.live_weather_available
                  ? `${weather.temperature}°C ${weather.icon || ""}`
                  : "Seasonal Baseline"}
              </div>
              <div className="ag-stat-meta">
                {weather?.live_weather_available
                  ? `${weather.condition} • Humidity ${weather.humidity}%`
                  : "Live forecast unavailable; seasonal data active"}
              </div>
            </div>

            <div className="ag-stat-card">
              <div className="ag-stat-label">Dominant Soil Profile</div>
              <div className="ag-stat-value" style={{ fontSize: "1.1rem" }}>
                {soil?.soil_type || "Regional Soil Profile"}
              </div>
              <div className="ag-stat-meta">
                {soil?.ph != null
                  ? `pH: ${soil.ph} | N: ${soil.nitrogen_kg_ha ?? "N/A"} kg/ha`
                  : "Enter your Soil Health Card values in Soil Analysis"}
              </div>
            </div>

            <div className="ag-stat-card">
              <div className="ag-stat-label">APMC Market Coverage</div>
              <div className="ag-stat-value">{summary?.market_records_count ?? 0} listings</div>
              <div className="ag-stat-meta">
                Region: {distMeta?.parent_district || selectedDistrict}
              </div>
            </div>
          </div>

          <div className="ag-grid-2">
            <div className="ag-card">
              <h2>🌱 Top Regional Crops ({distMeta?.parent_district || selectedDistrict})</h2>
              {summary?.top_historical_crops?.length > 0 ? (
                <div className="ag-table-wrap">
                  <table className="ag-table">
                    <thead>
                      <tr>
                        <th>Crop</th>
                        <th>Season</th>
                        <th>Avg Area (ha)</th>
                        <th>Avg Yield (t/ha)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.top_historical_crops.map((c, idx) => (
                        <tr key={`${c.crop}-${c.season}-${idx}`}>
                          <td><strong>{c.crop}</strong></td>
                          <td>{c.season}</td>
                          <td>{Number(c.avg_area_ha).toLocaleString("en-IN")}</td>
                          <td>{c.avg_yield_t_ha}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>No crop records found.</p>
              )}
              <div className="ag-actions-row">
                <Link to="/crop-recommendation" className="btn btn-primary btn-small">
                  🌾 Recommend Crops
                </Link>
                <Link to="/soil-analysis" className="btn btn-outline btn-small">
                  🧪 Analyze Soil Health Card
                </Link>
              </div>
            </div>

            <div className="ag-card">
              <h2>🌦️ Seasonal Climate Normals</h2>
              {summary?.seasonal_climate_averages?.length > 0 ? (
                <div className="ag-table-wrap">
                  <table className="ag-table">
                    <thead>
                      <tr>
                        <th>Season</th>
                        <th>Mean Temp</th>
                        <th>Avg Rainfall</th>
                        <th>Avg Humidity</th>
                      </tr>
                    </thead>
                    <tbody>
                      {summary.seasonal_climate_averages.map((s) => (
                        <tr key={s.season}>
                          <td><strong>{s.season}</strong></td>
                          <td>{s.avg_temp_c} °C</td>
                          <td>{s.avg_rainfall_mm} mm</td>
                          <td>{s.avg_humidity_pct}%</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>No climate records found.</p>
              )}
              {weather?.advice && (
                <div className="ag-alert ag-alert-info" style={{ marginTop: "0.9rem", marginBottom: 0 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.25rem" }}>
                    <strong>Today&apos;s Field Advisory:</strong>
                    <SpeakButton text={weather.advice} compact />
                  </div>
                  {weather.advice}
                </div>
              )}
              <div className="ag-actions-row">
                <Link to="/weather" className="btn btn-primary btn-small">
                  ☀️ Full Forecast &amp; Trends
                </Link>
                <Link to="/disease-detection" className="btn btn-outline btn-small">
                  🔬 Detect Leaf Disease
                </Link>
                <Link to="/market" className="btn btn-outline btn-small">
                  💰 Mandi Prices
                </Link>
              </div>
            </div>
          </div>

          <div className="ag-card">
            <h2>{t("dash_quick_tools", { district: selectedDistrict })}</h2>
            <p className="ag-stat-meta" style={{ marginBottom: "1rem" }}>
              Jump straight to disease diagnosis, soil health evaluation, mandi comparisons, or your AI farming advisor.
            </p>
            <div className="ag-actions-row">
              <Link to="/disease-detection" className="btn btn-primary btn-small">
                🔬 Scan Leaf Disease
              </Link>
              <Link to="/crop-recommendation" className="btn btn-outline btn-small">
                🌱 Find Best Crops
              </Link>
              <Link to="/soil-analysis" className="btn btn-outline btn-small">
                🧪 Check Soil Nutrients
              </Link>
              <Link to="/market" className="btn btn-outline btn-small">
                💰 Compare Mandi Rates
              </Link>
              <Link to="/advisor" className="btn btn-outline btn-small">
                🤖 Ask AI Assistant
              </Link>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

export default Dashboard;
