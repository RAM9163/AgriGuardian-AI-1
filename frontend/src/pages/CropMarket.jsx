import React, { useEffect, useState } from "react";
import toast from "react-hot-toast";
import { useDistrict } from "../context/DistrictContext";
import { useLanguage } from "../context/LanguageContext";
import { getMarketPrices } from "../api/marketAPI";
import "./CropMarket.css";
import "./AgriguardianPages.css";

function CropMarket() {
  const { districts, selectedDistrict, setSelectedDistrict } = useDistrict();
  const { t } = useLanguage();
  const [scopeAllDistricts, setScopeAllDistricts] = useState(false);
  const [markets, setMarkets] = useState([]);
  const [summary, setSummary] = useState(null);
  const [meta, setMeta] = useState({ data_mode: "", source: "" });
  const [loading, setLoading] = useState(true);
  const [searchInput, setSearchInput] = useState("");
  const [sortBy, setSortBy] = useState("crop");

  const loadPrices = async (districtFilter, commodityFilter = searchInput, sortField = sortBy) => {
    setLoading(true);
    try {
      const data = await getMarketPrices({
        district: districtFilter,
        commodity: commodityFilter.trim(),
        sortBy: sortField,
      });
      setMarkets(data.prices || []);
      setSummary(data.summary || null);
      setMeta({ data_mode: data.data_mode, source: data.source });
    } catch (err) {
      toast.error(err.response?.data?.detail || "Unable to load AP mandi prices");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPrices(scopeAllDistricts ? "" : selectedDistrict, searchInput, sortBy);
  }, [selectedDistrict, scopeAllDistricts, sortBy]);

  const handleSearch = (e) => {
    e.preventDefault();
    loadPrices(scopeAllDistricts ? "" : selectedDistrict, searchInput, sortBy);
  };

  const formatPrice = (price) => {
    if (price == null) return "N/A";
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(price);
  };

  const maxPrice = Math.max(...markets.map((m) => m.price || 0), 0);

  return (
    <div className="market-page">
      <div className="ag-header" style={{ maxWidth: "1200px", margin: "0 auto 1.5rem" }}>
        <div>
          <h1>{t("mkt_title")}</h1>
          <p className="ag-subtitle">{t("mkt_sub")}</p>
        </div>

        <div className="ag-district-bar">
          <span>📍 District:</span>
          <select
            value={scopeAllDistricts ? "ALL" : selectedDistrict}
            onChange={(e) => {
              if (e.target.value === "ALL") {
                setScopeAllDistricts(true);
              } else {
                setScopeAllDistricts(false);
                setSelectedDistrict(e.target.value);
              }
            }}
          >
            <option value="ALL">All Andhra Pradesh Districts</option>
            {districts.map((d) => (
              <option key={d.name} value={d.name}>{d.name}</option>
            ))}
          </select>
        </div>
      </div>

      {summary && (
        <div className="market-summary">
          <div className="summary-card">
            <span className="summary-label">Average Modal Price</span>
            <span className="summary-value">{formatPrice(summary.average_price)}</span>
          </div>
          <div className="summary-card">
            <span className="summary-label">Highest Modal Price</span>
            <span className="summary-value">{formatPrice(summary.highest_price)}</span>
          </div>
          <div className="summary-card">
            <span className="summary-label">APMC Mandis</span>
            <span className="summary-value">{summary.total_mandis ?? 0}</span>
          </div>
          <div className="summary-card">
            <span className="summary-label">Commodities Listed</span>
            <span className="summary-value">{markets.length}</span>
          </div>
        </div>
      )}

      <div className="market-controls">
        <form onSubmit={handleSearch} className="market-search" style={{ flex: 1 }}>
          <input
            type="text"
            placeholder="🔍 Search commodity (e.g., Paddy, Cotton, Groundnut, Tomato)"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
            className="search-input"
          />
          <button type="submit" className="btn btn-primary search-btn">{t("mkt_search")}</button>
          {searchInput && (
            <button
              type="button"
              className="btn btn-outline clear-btn"
              onClick={() => {
                setSearchInput("");
                loadPrices(scopeAllDistricts ? "" : selectedDistrict, "", sortBy);
              }}
            >
              ✕
            </button>
          )}
        </form>

        <div className="market-filters">
          <select value={sortBy} onChange={(e) => setSortBy(e.target.value)} className="filter-select">
            <option value="crop">Sort by Commodity</option>
            <option value="price">Sort by Price (High to Low)</option>
          </select>
          <button
            type="button"
            className="btn btn-outline refresh-btn"
            onClick={() => loadPrices(scopeAllDistricts ? "" : selectedDistrict, searchInput, sortBy)}
          >
            🔄 Refresh
          </button>
        </div>
      </div>

      {markets.length > 0 && (
        <p className="results-count" style={{ fontSize: "0.85rem" }}>
          Showing <strong>{markets.length}</strong> Andhra Pradesh APMC mandi records
        </p>
      )}

      {loading ? (
        <div className="market-loading">
          <div className="spinner"></div>
          <p>Loading Andhra Pradesh APMC mandi prices...</p>
        </div>
      ) : (
        <div className="market-table-container">
          <table className="market-table">
            <thead>
              <tr>
                <th>Commodity</th>
                <th>Variety</th>
                <th>APMC Mandi</th>
                <th>District (AP)</th>
                <th>Arrival Date</th>
                <th>Min – Max (₹/qtl)</th>
                <th>Modal Price (₹/qtl)</th>
                <th>vs GoI MSP</th>
              </tr>
            </thead>
            <tbody>
              {markets.length > 0 ? (
                markets.map((item, idx) => {
                  const isBest = item.price === maxPrice && maxPrice > 0;
                  return (
                    <tr key={`${item.district}-${item.market}-${item.crop}-${idx}`} className={isBest ? "best-price-row" : ""}>
                      <td>
                        <strong>{item.crop}</strong>
                        {isBest && <span className="best-price-badge" title="Highest price">👑</span>}
                      </td>
                      <td>{item.variety || "—"}</td>
                      <td>{item.market}</td>
                      <td>{item.district}</td>
                      <td>{item.arrival_date}</td>
                      <td>{formatPrice(item.min_price)} – {formatPrice(item.max_price)}</td>
                      <td className={`price-column ${isBest ? "best-price" : ""}`}>
                        {formatPrice(item.price)}
                      </td>
                      <td>
                        {item.msp && item.vs_msp_pct != null ? (
                          <span className={`ag-badge ${item.vs_msp_pct >= 0 ? "ag-badge-green" : "ag-badge-amber"}`}>
                            MSP ₹{item.msp} ({item.vs_msp_pct >= 0 ? "+" : ""}{item.vs_msp_pct}%)
                          </span>
                        ) : item.msp ? (
                          <span className="ag-badge ag-badge-green">MSP ₹{item.msp}</span>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  );
                })
              ) : (
                <tr>
                  <td colSpan="8" className="no-data-message">
                    <div className="no-data-content">
                      <p>No APMC mandi records matched your filter in {scopeAllDistricts ? "Andhra Pradesh" : selectedDistrict}.</p>
                      {!scopeAllDistricts && (
                        <button className="btn btn-primary btn-small" onClick={() => setScopeAllDistricts(true)}>
                          View All Andhra Pradesh Districts
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default CropMarket;
