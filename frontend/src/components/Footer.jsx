import React from "react";
import { Link } from "react-router-dom";
import "./Footer.css";

function Footer() {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="footer">
      <div className="footer-container">
        <div className="footer-section">
          <h3>🌾 AgriGuardian AI</h3>
          <p>
            An Integrated AI-Based Decision Support System for Smart and Precision Agriculture
            designed for farmers across all 26 districts of Andhra Pradesh.
          </p>
        </div>

        <div className="footer-section">
          <h4>Modules</h4>
          <ul>
            <li><Link to="/dashboard">Farmer Dashboard</Link></li>
            <li><Link to="/disease-detection">Plant Disease Detection</Link></li>
            <li><Link to="/crop-recommendation">Crop Recommendation</Link></li>
            <li><Link to="/soil-analysis">Soil Analysis</Link></li>
            <li><Link to="/weather">Weather &amp; Climate</Link></li>
            <li><Link to="/market">AP Mandi Prices</Link></li>
            <li><Link to="/advisor">AI Farming Assistant</Link></li>
          </ul>
        </div>

        <div className="footer-section">
          <h4>Agricultural Coverage</h4>
          <ul>
            <li>Plant Leaf Health &amp; Remedies</li>
            <li>Seasonal Crop Suitability</li>
            <li>Soil Health Card (SHC) Standards</li>
            <li>APMC Mandi &amp; GoI MSP Rates</li>
            <li>7-Day Forecast &amp; Rainfall Trends</li>
          </ul>
        </div>

        <div className="footer-section">
          <h4>Region Scope</h4>
          <ul>
            <li>State: Andhra Pradesh, India</li>
            <li>Coverage: All 26 Districts</li>
            <li>Guidance: ANGRAU &amp; ICAR Practices</li>
          </ul>
        </div>
      </div>

      <div className="footer-bottom">
        <p>&copy; {currentYear} AgriGuardian AI — Smart Agriculture Decision Support System (Andhra Pradesh).</p>
      </div>
    </footer>
  );
}

export default Footer;
