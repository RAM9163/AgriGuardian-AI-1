import React, { useEffect, useState } from "react";
import toast from "react-hot-toast";
import WeatherCard from "../components/WeatherCard";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getDailyAdvisory, getHistoricalWeather, getWeatherForecast } from "../api/weatherAPI";
import { SpeakButton } from "../components/VoiceControls";
import "./WeatherForecast.css";
import "./AgriguardianPages.css";

const MONTH_NAMES = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function WeatherForecast() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { t } = useLanguage();
  const [weatherData, setWeatherData] = useState(null);
  const [historical, setHistorical] = useState(null);
  const [advisory, setAdvisory] = useState(null);
  const [forecastDays, setForecastDays] = useState(7);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadWeather = async (dist = selectedDistrict, days = forecastDays) => {
    setLoading(true);
    setError(null);
    try {
      const [liveRes, histRes, advRes] = await Promise.allSettled([
        getWeatherForecast(dist, days),
        getHistoricalWeather(dist),
        getDailyAdvisory(dist),
      ]);
      if (liveRes.status === "fulfilled") setWeatherData(liveRes.value);
      if (histRes.status === "fulfilled") setHistorical(histRes.value);
      if (advRes.status === "fulfilled") setAdvisory(advRes.value);
      if (liveRes.status === "rejected" && histRes.status === "rejected") {
        const msg = liveRes.reason?.response?.data?.detail || liveRes.reason?.message || "Unable to load weather data";
        setError(msg);
        toast.error(msg);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWeather(selectedDistrict, forecastDays);
  }, [selectedDistrict, forecastDays]);

  const maxMonthlyRain = Math.max(
    ...(historical?.monthly_climatology?.map((m) => m.est_monthly_rainfall_mm || 0) || [100]),
    1
  );

  return (
    <div className="weather-page">
      <div className="ag-header" style={{ maxWidth: "1200px", margin: "0 auto 1.5rem" }}>
        <div>
          <h1>{t("wx_title")}</h1>
          <p className="ag-subtitle">{t("wx_sub", { district: selectedDistrict })}</p>
        </div>

        <div className="ag-district-bar">
          <span>📍 AP District:</span>
          <select
            aria-label="Weather District Selector"
            value={selectedDistrict}
            onChange={(e) => setSelectedDistrict(e.target.value)}
          >
            {districts.map((d) => (
              <option key={d.name} value={d.name}>{d.name}</option>
            ))}
          </select>
          <button type="button" className="btn btn-outline btn-small" onClick={() => loadWeather()}>
            🔄 Refresh
          </button>
        </div>
      </div>

      {error && <div className="error-message"><p>❌ {error}</p></div>}

      {loading && !weatherData ? (
        <div className="weather-loading">
          <div className="spinner"></div>
          <p>Loading weather &amp; seasonal climate for {selectedDistrict}...</p>
        </div>
      ) : (
        <>
          {weatherData && !weatherData.live_weather_available && (
            <div className="ag-alert ag-alert-warn" style={{ maxWidth: "1200px", margin: "0 auto 1.25rem" }}>
              <strong>Live Forecast Unavailable:</strong> {weatherData.error} Showing verified 2019–2025 historical climate records for {selectedDistrict} below (no synthetic weather generated).
            </div>
          )}

          {weatherData?.live_weather_available && (
            <div className="current-weather-card">
              <div className="weather-location">
                <h2>
                  {weatherData.district}, Andhra Pradesh ({weatherData.agro_climatic_zone} Zone)
                </h2>
                <span className="weather-timestamp">
                  District Headquarters: {weatherData.headquarters || weatherData.district}
                </span>
              </div>

              <div className="weather-main">
                <div className="weather-icon-large">{weatherData.icon}</div>
                <div className="weather-temp-large">{weatherData.temperature}°C</div>
                <div className="weather-condition">{weatherData.condition}</div>
              </div>

              <div className="weather-details-grid">
                <div className="weather-detail-item">
                  <span className="detail-label">💧 Humidity</span>
                  <span className="detail-value">{weatherData.humidity}%</span>
                </div>
                <div className="weather-detail-item">
                  <span className="detail-label">🌧️ Rain Chance</span>
                  <span className="detail-value">{weatherData.rain_chance}%</span>
                </div>
                <div className="weather-detail-item">
                  <span className="detail-label">💨 Wind Speed</span>
                  <span className="detail-value">{weatherData.wind_speed} km/h</span>
                </div>
                <div className="weather-detail-item">
                  <span className="detail-label">🌧️ Current Rain</span>
                  <span className="detail-value">{weatherData.rainfall} mm</span>
                </div>
              </div>

              {weatherData.advice && (
                <div className="weather-advice">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem" }}>
                    <strong>🌱 Farming Advice:</strong>
                    <SpeakButton text={weatherData.advice} compact />
                  </div>
                  <p>{weatherData.advice}</p>
                </div>
              )}
            </div>
          )}

          {advisory && (
            <div className="advisory-card">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem" }}>
                <h3 style={{ marginBottom: 0 }}>📋 Daily Farming Advisory — {advisory.district}</h3>
                <SpeakButton
                  compact
                  text={`${advisory.weather_summary || ""}. ${(advisory.farming_tasks || []).join(". ")}. ${(advisory.cautions || []).join(". ")}`}
                />
              </div>
              <p className="advisory-date">{advisory.weather_summary}</p>
              <div className="advisory-content">
                <div className="advisory-section">
                  <h4>✅ Recommended Tasks</h4>
                  <ul>
                    {advisory.farming_tasks?.map((t, i) => <li key={i}>{t}</li>)}
                  </ul>
                </div>
                <div className="advisory-section">
                  <h4>⚠️ Cautions</h4>
                  <ul>
                    {advisory.cautions?.map((c, i) => <li key={i}>{c}</li>)}
                  </ul>
                </div>
              </div>
            </div>
          )}

          {weatherData?.forecast?.length > 0 && (
            <div className="forecast-section">
              <div className="forecast-header">
                <h3>📅 {forecastDays}-Day Forecast ({selectedDistrict})</h3>
                <div className="forecast-days-selector">
                  {[3, 5, 7].map((d) => (
                    <button
                      key={d}
                      className={`days-btn ${forecastDays === d ? "active" : ""}`}
                      onClick={() => setForecastDays(d)}
                    >
                      {d} Days
                    </button>
                  ))}
                </div>
              </div>

              <div className="forecast-grid">
                {weatherData.forecast.map((day) => (
                  <WeatherCard key={day.date} day={day} icon={day.icon || "🌤️"} />
                ))}
              </div>
            </div>
          )}

          {historical && (
            <div style={{ maxWidth: "1200px", margin: "2rem auto 0" }}>
              <div className="ag-grid-2">
                <div className="ag-card">
                  <h2>📊 Historical Seasonal Summary (2019–2025)</h2>
                  <div className="ag-table-wrap">
                    <table className="ag-table">
                      <thead>
                        <tr>
                          <th>Season</th>
                          <th>Mean Temp</th>
                          <th>Peak / Min</th>
                          <th>Avg Rainfall</th>
                          <th>Humidity</th>
                        </tr>
                      </thead>
                      <tbody>
                        {historical.seasonal_averages?.map((s) => (
                          <tr key={s.season}>
                            <td><strong>{s.season}</strong></td>
                            <td>{s.avg_temp_c} °C</td>
                            <td>{s.peak_max_temp_c} / {s.lowest_min_temp_c} °C</td>
                            <td>{s.avg_seasonal_rainfall_mm} mm</td>
                            <td>{s.avg_humidity_pct}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="ag-card">
                  <h2>🌧️ Monthly Rainfall Climatology ({selectedDistrict})</h2>
                  <p className="ag-stat-meta">2019–2025 average monthly rainfall (mm)</p>
                  {historical.monthly_climatology?.map((m) => {
                    const pct = Math.min(100, Math.round(((m.est_monthly_rainfall_mm || 0) / maxMonthlyRain) * 100));
                    return (
                      <div key={m.month} className="ag-bar-row">
                        <span style={{ width: "36px", fontWeight: 600 }}>{MONTH_NAMES[m.month - 1] || m.month}</span>
                        <div className="ag-bar-track">
                          <div className="ag-bar-fill" style={{ width: `${pct}%` }}></div>
                        </div>
                        <span style={{ width: "75px", textAlign: "right" }}>
                          {m.est_monthly_rainfall_mm} mm
                        </span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="ag-card">
                <h2>📈 Yearly Climate Trends (2019–2025) — {selectedDistrict}</h2>
                <div className="ag-table-wrap">
                  <table className="ag-table">
                    <thead>
                      <tr>
                        <th>Year</th>
                        <th>Avg Temp (°C)</th>
                        <th>Max / Min (°C)</th>
                        <th>Total Rainfall (mm)</th>
                        <th>Avg Humidity (%)</th>
                        <th>Heavy Rain Days (≥20mm)</th>
                        <th>Heatwave Days (≥40°C)</th>
                      </tr>
                    </thead>
                    <tbody>
                      {historical.yearly_trends?.map((y) => (
                        <tr key={y.year}>
                          <td><strong>{y.year}</strong></td>
                          <td>{y.avg_temp_c}</td>
                          <td>{y.max_temp_c} / {y.min_temp_c}</td>
                          <td>{y.total_rainfall_mm}</td>
                          <td>{y.avg_humidity_pct}</td>
                          <td>{y.heavy_rain_days}</td>
                          <td>{y.heatwave_days}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

export default WeatherForecast;
