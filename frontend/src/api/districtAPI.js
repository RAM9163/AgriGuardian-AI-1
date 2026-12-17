import axiosClient from "./axiosClient";

export const getDistricts = async () => {
  const response = await axiosClient.get("/districts/");
  return response.data;
};

export const getDistrictSummary = async (districtName) => {
  const response = await axiosClient.get(`/districts/${encodeURIComponent(districtName)}`);
  return response.data;
};

export const getDatasetProvenance = async () => {
  const response = await axiosClient.get("/districts/datasets/provenance");
  return response.data;
};
