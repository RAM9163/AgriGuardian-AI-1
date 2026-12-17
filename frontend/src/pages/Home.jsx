import React, { useContext } from "react";
import { Link } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import "./Home.css";

function Home() {
  const { user } = useContext(AuthContext);
  const { selectedDistrict } = useDistrict();
  const { t } = useLanguage();

  const features = [
    {
      id: 1,
      title: t("mod_dashboard_title"),
      description: t("mod_dashboard_desc", { district: selectedDistrict }),
      icon: "📊",
      color: "#1b5e20",
      link: "/dashboard",
      stats: t("mod_dashboard_stat"),
    },
    {
      id: 2,
      title: t("mod_disease_title"),
      description: t("mod_disease_desc"),
      icon: "🔬",
      color: "#2e7d32",
      link: "/disease-detection",
      stats: t("mod_disease_stat"),
    },
    {
      id: 3,
      title: t("mod_crop_title"),
      description: t("mod_crop_desc"),
      icon: "🌱",
      color: "#388e3c",
      link: "/crop-recommendation",
      stats: t("mod_crop_stat"),
    },
    {
      id: 4,
      title: t("mod_soil_title"),
      description: t("mod_soil_desc"),
      icon: "🧪",
      color: "#6d4c41",
      link: "/soil-analysis",
      stats: t("mod_soil_stat"),
    },
    {
      id: 5,
      title: t("mod_weather_title"),
      description: t("mod_weather_desc", { district: selectedDistrict }),
      icon: "☀️",
      color: "#1976d2",
      link: "/weather",
      stats: t("mod_weather_stat"),
    },
    {
      id: 6,
      title: t("mod_market_title"),
      description: t("mod_market_desc"),
      icon: "💰",
      color: "#ef6c00",
      link: "/market",
      stats: t("mod_market_stat"),
    },
    {
      id: 7,
      title: t("mod_advisor_title"),
      description: t("mod_advisor_desc"),
      icon: "🤖",
      color: "#7b1fa2",
      link: "/advisor",
      stats: t("mod_advisor_stat"),
    },
  ];

  return (
    <div className="home-page">
      <section className="hero-section">
        <div className="hero-content">
          <div className="hero-badge">{t("hero_badge")}</div>
          <h1 className="hero-title">
            <span className="hero-title-main">AgriGuardian AI</span>
            <span className="hero-title-sub">{t("hero_sub")}</span>
          </h1>

          <p className="hero-description">{t("hero_desc")}</p>

          <div className="hero-buttons">
            {!user && (
              <>
                <Link to="/register" className="btn btn-primary">
                  {t("hero_signup")}
                </Link>
                <Link to="/login" className="btn btn-outline">
                  🔑 {t("auth_login")}
                </Link>
              </>
            )}
            <Link to="/dashboard" className={user ? "btn btn-primary" : "btn btn-secondary"}>
              {t("hero_dashboard", { district: selectedDistrict })}
            </Link>
            {user && (
              <Link to="/disease-detection" className="btn btn-secondary">
                {t("hero_scan")}
              </Link>
            )}
          </div>

          <div className="stats-banner">
            <div className="stat-item">
              <span className="stat-number">26</span>
              <span className="stat-label">{t("stat_districts")}</span>
            </div>
            <div className="stat-item">
              <span className="stat-number">7 Years</span>
              <span className="stat-label">{t("stat_weather")}</span>
            </div>
            <div className="stat-item">
              <span className="stat-number">15+ Crops</span>
              <span className="stat-label">{t("stat_crops")}</span>
            </div>
          </div>
        </div>

        <div className="hero-image">
          <div className="farming-illustration">
            <div className="illustration-ring">
              <div className="illustration-tile"><span>🌾</span><small>Paddy &amp; Millets</small></div>
              <div className="illustration-tile"><span>🔬</span><small>Leaf AI Scan</small></div>
              <div className="illustration-tile"><span>🧪</span><small>Soil Health</small></div>
              <div className="illustration-tile"><span>☀️</span><small>Live Weather</small></div>
            </div>
          </div>
        </div>
      </section>

      <section className="features-section">
        <div className="section-header">
          <h2>{t("home_modules_title")}</h2>
          <p>{t("home_modules_sub")} <strong>{selectedDistrict}, Andhra Pradesh</strong></p>
        </div>

        <div className="features-grid">
          {features.map((feature) => (
            <Link to={feature.link} key={feature.id} className="feature-card-link">
              <article className="feature-card" style={{ borderTop: `4px solid ${feature.color}` }}>
                <div
                  className="feature-icon"
                  style={{ backgroundColor: `${feature.color}18`, color: feature.color }}
                >
                  <span aria-hidden="true">{feature.icon}</span>
                </div>
                <h3>{feature.title}</h3>
                <p>{feature.description}</p>
                <div className="feature-footer">
                  <span className="feature-stats">{feature.stats}</span>
                  <span className="feature-arrow" aria-hidden="true">→</span>
                </div>
              </article>
            </Link>
          ))}
        </div>
      </section>

      <section className="cta-section">
        <div className="cta-content">
          <h2>{t("home_cta_title", { district: selectedDistrict })}</h2>
          <p>{t("home_cta_sub")}</p>
          <div className="cta-actions">
            {!user && (
              <Link to="/register" className="btn btn-secondary btn-large">
                {t("home_cta_account")}
              </Link>
            )}
            <Link to="/dashboard" className="btn btn-primary btn-large">
              {user ? t("hero_dashboard", { district: selectedDistrict }) : t("home_cta_explore")}
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}

export default Home;
