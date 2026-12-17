import axiosClient from "./axiosClient";

export const getDistrictSoil = async (district) => {
  const response = await axiosClient.get("/soil/", { params: { district } });
  return response.data;
};

export const analyzeSoil = async (payload) => {
  const response = await axiosClient.post("/soil/analyze", payload);
  return response.data;
};
