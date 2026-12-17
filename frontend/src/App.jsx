import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import "./App.css";

import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import ChatWidget from "./components/ChatWidget";

import Home from "./pages/Home";
import Dashboard from "./pages/Dashboard";
import DiseaseDetection from "./pages/DiseaseDetection";
import CropRecommendation from "./pages/CropRecommendation";
import SoilAnalysis from "./pages/SoilAnalysis";
import WeatherForecast from "./pages/WeatherForecast";
import CropMarket from "./pages/CropMarket";
import AIAdvisor from "./pages/AIAdvisor";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Profile from "./pages/Profile";

const ProtectedRoute = ({ children }) => {
  const isAuthenticated = localStorage.getItem("token");
  return isAuthenticated ? children : <Navigate to="/login" />;
};

function App() {
  return (
    <div className="app">
      <Navbar />

      <main className="main-content">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/disease-detection" element={<DiseaseDetection />} />
          <Route path="/crop-recommendation" element={<CropRecommendation />} />
          <Route path="/soil-analysis" element={<SoilAnalysis />} />
          <Route path="/weather" element={<WeatherForecast />} />
          <Route path="/market" element={<CropMarket />} />
          <Route path="/advisor" element={<AIAdvisor />} />

          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/signup" element={<Navigate to="/register" replace />} />

          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <Profile />
              </ProtectedRoute>
            }
          />

          <Route
            path="*"
            element={
              <div className="not-found" style={{ padding: "4rem 1.5rem", textAlign: "center" }}>
                <h1>404</h1>
                <h2>Page Not Found</h2>
                <p>The page you are looking for does not exist.</p>
                <a href="/" className="btn btn-primary">Go Home</a>
              </div>
            }
          />
        </Routes>
      </main>

      <ChatWidget />
      <Footer />
    </div>
  );
}

export default App;
