import axiosClient from "./axiosClient";

export const loginUser = async (email, password) => {
  const response = await axiosClient.post("/auth/login", { email, password });
  return response.data;
};

export const registerUser = async ({ name, email, password, district_name, phone }) => {
  const response = await axiosClient.post("/auth/register", {
    name,
    email,
    password,
    district_name,
    phone,
  });
  return response.data;
};

export const getCurrentProfile = async () => {
  const response = await axiosClient.get("/auth/me");
  return response.data;
};
