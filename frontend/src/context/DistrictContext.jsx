import React, { createContext, useContext, useEffect, useState } from "react";
import { getDistricts } from "../api/districtAPI";

const FALLBACK_AP_DISTRICTS = [
  "Alluri Sitharama Raju", "Anakapalli", "Ananthapuramu", "Annamayya",
  "Bapatla", "Chittoor", "Dr. B.R. Ambedkar Konaseema", "East Godavari",
  "Eluru", "Guntur", "Kakinada", "Krishna", "Kurnool", "Nandyal", "NTR",
  "Palnadu", "Parvathipuram Manyam", "Prakasam",
  "Sri Potti Sriramulu Nellore", "Sri Sathya Sai", "Srikakulam",
  "Tirupati", "Visakhapatnam", "Vizianagaram", "West Godavari", "YSR Kadapa",
];

export const DistrictContext = createContext();

export const useDistrict = () => {
  const ctx = useContext(DistrictContext);
  if (!ctx) {
    throw new Error("useDistrict must be used within DistrictProvider");
  }
  return ctx;
};

export const DistrictProvider = ({ children }) => {
  const [districts, setDistricts] = useState(
    FALLBACK_AP_DISTRICTS.map((name) => ({ name }))
  );
  const [selectedDistrict, setSelectedDistrict] = useState(() => {
    return localStorage.getItem("ap_selected_district") || "Guntur";
  });
  const [districtsLoaded, setDistrictsLoaded] = useState(false);

  useEffect(() => {
    let active = true;
    getDistricts()
      .then((data) => {
        if (active && Array.isArray(data?.districts) && data.districts.length > 0) {
          setDistricts(data.districts);
          setDistrictsLoaded(true);
        }
      })
      .catch((err) => {
        console.warn("Could not load AP districts list from API, using built-in 26 AP districts:", err.message);
      });
    return () => {
      active = false;
    };
  }, []);

  const updateDistrict = (name) => {
    setSelectedDistrict(name);
    localStorage.setItem("ap_selected_district", name);
  };

  const currentDistrictMeta =
    districts.find((d) => d.name === selectedDistrict) || { name: selectedDistrict };

  return (
    <DistrictContext.Provider
      value={{
        districts,
        selectedDistrict,
        setSelectedDistrict: updateDistrict,
        currentDistrictMeta,
        districtsLoaded,
      }}
    >
      {children}
    </DistrictContext.Provider>
  );
};
