import axiosClient from "./axiosClient";

export const getMarketPrices = async ({ district = "", commodity = "", sortBy = "" } = {}) => {
  const params = {};
  if (district && district !== "All") params.district = district;
  if (commodity) params.commodity = commodity;
  if (sortBy) params.sort_by = sortBy;
  const response = await axiosClient.get("/market/", { params });
  return response.data;
};
