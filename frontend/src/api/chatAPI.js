import axiosClient from "./axiosClient";

export const getChatInfo = async () => {
  const response = await axiosClient.get("/chat/");
  return response.data;
};

export const sendChatMessage = async ({
  message,
  district,
  sessionId,
  history = [],
  language = "english",
}) => {
  const response = await axiosClient.post("/chat/message", {
    message,
    district,
    session_id: sessionId,
    history,
    language,
  });
  return response.data;
};

export const translateTexts = async ({ texts, targetLanguage }) => {
  const response = await axiosClient.post("/chat/translate", {
    texts,
    target_language: targetLanguage,
  });
  return response.data;
};
