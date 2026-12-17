import axiosClient from "./axiosClient";

export const detectDisease = async (imageFile, cropType = "unknown") => {
  const formData = new FormData();
  formData.append("file", imageFile);
  formData.append("crop_type", cropType || "unknown");

  const response = await axiosClient.post("/disease/detect", formData, {
    headers: { "Content-Type": "multipart/form-data" },
    timeout: 60000,
  });
  return response.data;
};

export const getDiseaseModelStatus = async () => {
  const response = await axiosClient.get("/disease/model-status");
  return response.data;
};

export const getDiseaseClasses = async () => {
  const response = await axiosClient.get("/disease/classes");
  return response.data;
};
