import React, { useContext, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { AuthContext } from "../context/AuthContext";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { useTheme } from "../context/ThemeContext";
import "./Navbar.css";

function Navbar() {
  const { user, logout } = useContext(AuthContext);
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { language, setLanguage, languages, t } = useLanguage();
  const { isDarkMode, toggleTheme } = useTheme();
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate("/");
    setIsMenuOpen(false);
  };

  const navLinks = [
    { path: "/dashboard", label: t("nav_dashboard"), icon: "📊" },
    { path: "/disease-detection", label: t("nav_disease"), icon: "🔬" },
    { path: "/crop-recommendation", label: t("nav_crops"), icon: "🌱" },
    { path: "/soil-analysis", label: t("nav_soil"), icon: "🧪" },
    { path: "/weather", label: t("nav_weather"), icon: "☀️" },
    { path: "/market", label: t("nav_market"), icon: "💰" },
    { path: "/advisor", label: t("nav_advisor"), icon: "🤖" },
  ];

  return (
    <nav className="navbar">
      <div className="nav-container">
        <Link to="/" className="nav-logo" onClick={() => setIsMenuOpen(false)}>
          <span className="logo-icon">🌾</span>
          <span className="logo-text">AgriGuardian AI</span>
        </Link>

        <div className={`nav-links ${isMenuOpen ? "active" : ""}`}>
          {navLinks.map((link) => (
            <NavLink
              key={link.path}
              to={link.path}
              className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}
              onClick={() => setIsMenuOpen(false)}
            >
              <span className="nav-link-icon" aria-hidden="true">{link.icon}</span>
              <span>{link.label}</span>
            </NavLink>
          ))}
        </div>

        <div className="nav-actions">
          {user ? (
            <div className="user-menu">
              <Link
                to="/profile"
                className="user-name"
                title={user.name || "Farmer"}
                onClick={() => setIsMenuOpen(false)}
              >
                <span aria-hidden="true">👤</span>
                <span>{user.name || "Farmer"}</span>
              </Link>
              <button
                onClick={handleLogout}
                className="btn btn-outline btn-small"
                aria-label={t("auth_logout")}
              >
                {t("auth_logout")}
              </button>
            </div>
          ) : (
            <div className="auth-buttons">
              <Link
                to="/register"
                className="btn btn-primary btn-small"
                onClick={() => setIsMenuOpen(false)}
              >
                {t("auth_signup")}
              </Link>
              <Link
                to="/login"
                className="btn btn-outline btn-small"
                onClick={() => setIsMenuOpen(false)}
              >
                {t("auth_login")}
              </Link>
            </div>
          )}

          <div className="ap-district-pill" title="Select Language (English / తెలుగు / हिन्दी)">
            <label htmlFor="global-language-select" className="sr-only">
              Language
            </label>
            <span className="district-pin" aria-hidden="true">🌐</span>
            <select
              id="global-language-select"
              aria-label="Select Language"
              value={language}
              onChange={(e) => setLanguage(e.target.value)}
              className="lang-select-nav"
            >
              {languages.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.nativeLabel}
                </option>
              ))}
            </select>
          </div>

          <div className="ap-district-pill" title="Selected Andhra Pradesh District">
            <label htmlFor="global-ap-district" className="sr-only">
              Andhra Pradesh District
            </label>
            <span className="district-pin" aria-hidden="true">📍</span>
            <select
              id="global-ap-district"
              aria-label="Andhra Pradesh District Selector"
              value={selectedDistrict}
              onChange={(e) => setSelectedDistrict(e.target.value)}
              className="district-select-nav"
            >
              {districts.map((d) => (
                <option key={d.name} value={d.name}>
                  {d.name}
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={toggleTheme}
            className="theme-toggle"
            title={isDarkMode ? "Switch to light mode" : "Switch to dark mode"}
            aria-label="Toggle theme"
          >
            {isDarkMode ? "☀️" : "🌙"}
          </button>

          <button
            className="mobile-menu-btn"
            onClick={() => setIsMenuOpen(!isMenuOpen)}
            aria-label="Toggle menu"
          >
            {isMenuOpen ? "✕" : "☰"}
          </button>
        </div>
      </div>
    </nav>
  );
}

export default Navbar;
