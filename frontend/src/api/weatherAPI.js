import axiosClient from "./axiosClient";

export const getWeatherForecast = async (district, days = 7) => {
  const response = await axiosClient.get("/weather/forecast", {
    params: { district, days },
  });
  return response.data;
};

export const getHistoricalWeather = async (district, season = null) => {
  const params = { district };
  if (season) params.season = season;
  const response = await axiosClient.get("/weather/historical", { params });
  return response.data;
};

export const getDailyAdvisory = async (district) => {
  const response = await axiosClient.get("/weather/advisory/daily", {
    params: { district },
  });
  return response.data;
};
