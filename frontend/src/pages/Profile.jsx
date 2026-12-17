import React, { useContext, useEffect, useState } from "react";
import { AuthContext } from "../context/AuthContext";
import { useDistrict } from "../context/DistrictContext";
import { useTheme } from "../context/ThemeContext";
import { getCurrentProfile } from "../api/authAPI";
import "./Profile.css";

function Profile() {
  const { user, logout } = useContext(AuthContext);
  const { selectedDistrict } = useDistrict();
  const { isDarkMode, toggleTheme } = useTheme();
  const [profile, setProfile] = useState(user);

  useEffect(() => {
    getCurrentProfile()
      .then((data) => setProfile(data))
      .catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="profile-container">
        <div className="profile-card">
          <h2>Please Login</h2>
          <p>You need to be logged in to view your profile.</p>
          <a href="/login" className="btn btn-primary">Go to Login</a>
        </div>
      </div>
    );
  }

  return (
    <div className="profile-container">
      <div className="profile-header">
        <div className="profile-cover"></div>
        <div className="profile-info">
          <div className="profile-avatar">
            {profile?.name ? profile.name[0].toUpperCase() : "👤"}
          </div>
          <div className="profile-details">
            <h1>{profile?.name || user.name}</h1>
            <p className="profile-email">{profile?.email || user.email}</p>
            <p className="profile-member">
              District: {profile?.district_name || user.district || selectedDistrict}, Andhra Pradesh
            </p>
          </div>
          <button onClick={logout} className="btn btn-outline logout-btn">
            Logout
          </button>
        </div>
      </div>

      <div className="profile-content" style={{ padding: "1.5rem" }}>
        <h3>Appearance Settings</h3>
        <div className="setting-item" style={{ marginTop: "0.75rem" }}>
          <span>Theme Mode</span>
          <button onClick={toggleTheme} className="theme-toggle-btn">
            {isDarkMode ? "☀️ Light" : "🌙 Dark"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default Profile;
