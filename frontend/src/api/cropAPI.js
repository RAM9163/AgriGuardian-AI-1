import axiosClient from "./axiosClient";

export const recommendCrops = async (payload) => {
  const response = await axiosClient.post("/crops/recommend", payload);
  return response.data;
};

export const getCropProduction = async (district, season = null) => {
  const params = { district };
  if (season) params.season = season;
  const response = await axiosClient.get("/crops/production", { params });
  return response.data;
};

export const getCropModelStatus = async () => {
  const response = await axiosClient.get("/crops/model-status");
  return response.data;
};
