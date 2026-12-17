import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { translateTexts } from "../api/chatAPI";

export const LANGUAGES = [
  { code: "en", label: "English", nativeLabel: "English", apiName: "english", speechLocale: "en-IN" },
  { code: "te", label: "Telugu", nativeLabel: "తెలుగు", apiName: "telugu", speechLocale: "te-IN" },
  { code: "hi", label: "Hindi", nativeLabel: "हिन्दी", apiName: "hindi", speechLocale: "hi-IN" },
];

const TRANSLATIONS = {
  en: {
    nav_dashboard: "Dashboard",
    nav_disease: "Disease",
    nav_crops: "Crops",
    nav_soil: "Soil",
    nav_weather: "Weather",
    nav_market: "Market",
    nav_advisor: "Advisor",
    auth_signup: "Sign Up",
    auth_login: "Login",
    auth_logout: "Logout",

    hero_badge: "🌾 Precision Agriculture • Andhra Pradesh",
    hero_sub: "Smart & Precision Agriculture Decision Support System",
    hero_desc:
      "Built exclusively for the 26 districts of Andhra Pradesh, bringing together AI plant disease diagnosis, smart crop recommendations, Soil Health Card analysis, 7-day weather forecasts, APMC mandi prices, and an AI farming assistant.",
    hero_signup: "✨ Sign Up Free",
    hero_dashboard: "📊 Open {district} Dashboard",
    hero_scan: "🔬 Scan Leaf Disease",
    stat_districts: "AP Districts Covered",
    stat_weather: "Climate & Rainfall Trends",
    stat_crops: "AP Seasonal Advisories",
    home_modules_title: "Integrated Precision Agriculture Modules",
    home_modules_sub: "Currently viewing context for",
    home_cta_title: "Ready to explore {district}'s agricultural intelligence?",
    home_cta_sub: "Get district-specific crop, soil, weather, disease, and mandi insights in one place.",
    home_cta_account: "Create Farmer Account",
    home_cta_explore: "Explore Farmer Dashboard",

    mod_dashboard_title: "Farmer Dashboard",
    mod_dashboard_desc: "Unified overview for {district}: soil profile, top district crops, and seasonal weather insights.",
    mod_dashboard_stat: "All 26 AP Districts",
    mod_disease_title: "Plant Disease Detection",
    mod_disease_desc: "Upload a clear leaf photo for instant AI disease identification and actionable treatment guidance.",
    mod_disease_stat: "Instant Leaf Scan",
    mod_crop_title: "Crop Recommendation",
    mod_crop_desc: "Smart crop suggestions tailored to your district climate, season, and Soil Health Card readings.",
    mod_crop_stat: "Smart Crop Match",
    mod_soil_title: "Soil Analysis",
    mod_soil_desc: "Evaluate pH, N, P, K, and Organic Carbon against Soil Health Card standards with fertilizer advice.",
    mod_soil_stat: "SHC Nutrient Check",
    mod_weather_title: "Weather & Historical Climate",
    mod_weather_desc: "Live 7-day forecast and multi-year seasonal rainfall & temperature trends for {district}.",
    mod_weather_stat: "7-Day + Seasonal",
    mod_market_title: "AP Mandi Prices",
    mod_market_desc: "Check Andhra Pradesh APMC mandi commodity rates with GoI MSP comparisons across districts.",
    mod_market_stat: "APMC + MSP Rates",
    mod_advisor_title: "AI Farming Assistant",
    mod_advisor_desc: "Ask questions about AP crops, irrigation, soil fertility, diseases, and market rates anytime.",
    mod_advisor_stat: "24/7 Farm Advisor",

    dash_title: "🌾 Farmer Decision Dashboard",
    dash_sub: "Precision Agriculture Overview — {district}, Andhra Pradesh",
    dash_quick_tools: "🧭 Quick Farming Tools for {district}",

    dis_title: "🌿 Plant Leaf Disease Detection",
    dis_sub: "Upload a clear photo of a plant leaf for instant AI disease identification and treatment recommendations",
    dis_upload: "📸 Upload Leaf Image",
    dis_drop: "Click to upload or drag & drop",
    dis_detect: "🔍 Detect Disease",
    dis_detecting: "Analyzing leaf image...",
    dis_reset: "🔄 Reset",

    crop_title: "🌾 District-Wise Crop Recommendation",
    crop_sub: "Smart crop suggestions tailored to your Andhra Pradesh district, season, climate, and Soil Health Card",
    crop_btn: "🌱 Get Recommended Crops",
    crop_loading: "Finding Best Crops...",
    crop_results: "🎯 Top Recommended Crops",

    soil_title: "🧪 Soil Analysis & Soil Health Card",
    soil_sub: "Andhra Pradesh district soil profiles & Soil Health Card nutrient analyzer",
    soil_btn: "🔍 Evaluate Soil Health",
    soil_loading: "Analyzing...",

    wx_title: "🌤️ Weather Forecast & Historical Analysis",
    wx_sub: "7-Day Weather Forecast & Multi-Year Climate Analysis — {district}, Andhra Pradesh",

    mkt_title: "💰 Andhra Pradesh Mandi Market Prices",
    mkt_sub: "Andhra Pradesh APMC mandi commodity prices and GoI MSP benchmarks",
    mkt_search: "Search",

    adv_title: "🤖 AI Farming Assistant",
    adv_sub: "Personalized guidance for crops, soil health, weather, leaf diseases, and mandi prices",
    adv_clear: "🗑️ Clear",
    adv_send: "📤 Send",
    adv_placeholder: "Ask or speak about {district} crops, soil, irrigation, diseases, or prices...",
    chat_welcome: "Hello! I am AgriGuardian AI 🌱. Ask or speak in your language about Andhra Pradesh crops, soil, weather, diseases, or mandi prices.",

    voice_listen: "🔊 Listen",
    voice_stop: "⏹ Stop",
    voice_speak_hint: "Speak your question",
    voice_listening: "Listening...",
    translate_btn: "🌐 Translate Results",
    translating: "Translating...",
  },
  te: {
    nav_dashboard: "డ్యాష్‌బోర్డ్",
    nav_disease: "తెగుళ్లు",
    nav_crops: "పంటలు",
    nav_soil: "నేల",
    nav_weather: "వాతావరణం",
    nav_market: "మార్కెట్",
    nav_advisor: "సలహాదారు",
    auth_signup: "నమోదు",
    auth_login: "లాగిన్",
    auth_logout: "లాగ్అవుట్",

    hero_badge: "🌾 ఆధునిక వ్యవసాయ సహాయకుడు • ఆంధ్రప్రదేశ్",
    hero_sub: "స్మార్ట్ మరియు ప్రిసిషన్ వ్యవసాయ నిర్ణయ సహాయక వ్యవస్థ",
    hero_desc:
      "ఆంధ్రప్రదేశ్‌లోని 26 జిల్లాల రైతుల కోసం ప్రత్యేకంగా రూపొందించబడింది — ఆకు తెగుళ్ల గుర్తింపు, పంటల సిఫార్సు, నేల ఆరోగ్య కార్డు విశ్లేషణ, 7 రోజుల వాతావరణం, మార్కెట్ ధరలు మరియు AI వ్యవసాయ సలహాదారు.",
    hero_signup: "✨ ఉచితంగా నమోదు చేసుకోండి",
    hero_dashboard: "📊 {district} డ్యాష్‌బోర్డ్ తెరవండి",
    hero_scan: "🔬 ఆకు తెగులు పరీక్ష",
    stat_districts: "ఆంధ్రప్రదేశ్ జిల్లాలు",
    stat_weather: "వాతావరణ & వర్షపాత వివరాలు",
    stat_crops: "పంటల సలహాలు",
    home_modules_title: "వ్యవసాయ సేవా విభాగాలు",
    home_modules_sub: "ప్రస్తుతం ఎంచుకున్న జిల్లా:",
    home_cta_title: "{district} జిల్లా వ్యవసాయ సమాచారాన్ని తెలుసుకోవడానికి సిద్ధమా?",
    home_cta_sub: "పంటలు, నేల, వాతావరణం, తెగుళ్లు మరియు మండి ధరలు ఒకే చోట పొందండి.",
    home_cta_account: "రైతు ఖాతా సృష్టించండి",
    home_cta_explore: "డ్యాష్‌బోర్డ్ చూడండి",

    mod_dashboard_title: "రైతు డ్యాష్‌బోర్డ్",
    mod_dashboard_desc: "{district} జిల్లా నేల స్వభావం, ప్రధాన పంటలు మరియు సీజనల్ వాతావరణ వివరాలు.",
    mod_dashboard_stat: "అన్ని 26 AP జిల్లాలు",
    mod_disease_title: "ఆకు తెగుళ్ల గుర్తింపు",
    mod_disease_desc: "ఆకు ఫోటోను అప్‌లోడ్ చేసి తెగులు గుర్తింపు మరియు నివారణ చర్యలు తెలుసుకోండి.",
    mod_disease_stat: "తక్షణ ఆకు స్కాన్",
    mod_crop_title: "పంటల సిఫార్సు",
    mod_crop_desc: "మీ జిల్లా వాతావరణం, సీజన్ మరియు నేల ఆరోగ్య కార్డు ఆధారంగా ఉత్తమ పంటల సూచనలు.",
    mod_crop_stat: "ఉత్తమ పంట ఎంపిక",
    mod_soil_title: "నేల పరీక్ష విశ్లేషణ",
    mod_soil_desc: "pH, N, P, K మరియు సేంద్రీయ కర్బన విలువలను పరిశీలించి ఎరువుల సలహాలు పొందండి.",
    mod_soil_stat: "నేల పోషకాల తనిఖీ",
    mod_weather_title: "వాతావరణ సూచన",
    mod_weather_desc: "{district} జిల్లాకు 7 రోజుల వాతావరణం మరియు గత సంవత్సరాల వర్షపాత వివరాలు.",
    mod_weather_stat: "7 రోజులు + సీజనల్",
    mod_market_title: "మండి మార్కెట్ ధరలు",
    mod_market_desc: "ఆంధ్రప్రదేశ్ APMC మండి ధరలు మరియు కనీస మద్దతు ధర (MSP) పోలిక.",
    mod_market_stat: "APMC + MSP ధరలు",
    mod_advisor_title: "AI వ్యవసాయ సలహాదారు",
    mod_advisor_desc: "పంటలు, నీటిపారుదల, నేల, తెగుళ్లు మరియు మార్కెట్ ధరలపై ప్రశ్నలు అడగండి.",
    mod_advisor_stat: "24/7 వ్యవసాయ సహాయం",

    dash_title: "🌾 రైతు నిర్ణయ డ్యాష్‌బోర్డ్",
    dash_sub: "వ్యవసాయ సమగ్ర సమాచారం — {district}, ఆంధ్రప్రదేశ్",
    dash_quick_tools: "🧭 {district} కోసం తక్షణ వ్యవసాయ సాధనాలు",

    dis_title: "🌿 ఆకు తెగుళ్ల గుర్తింపు",
    dis_sub: "ఆకు ఫోటోను అప్‌లోడ్ చేసి తక్షణ రోగ నిర్ధారణ మరియు చికిత్స సలహా పొందండి",
    dis_upload: "📸 ఆకు ఫోటో అప్‌లోడ్ చేయండి",
    dis_drop: "ఫోటో ఎంచుకోండి లేదా ఇక్కడ వేయండి",
    dis_detect: "🔍 తెగులు గుర్తించండి",
    dis_detecting: "ఆకు ఫోటో పరిశీలిస్తోంది...",
    dis_reset: "🔄 మళ్ళీ ప్రయత్నించండి",

    crop_title: "🌾 జిల్లాల వారీగా పంటల సిఫార్సు",
    crop_sub: "మీ ఆంధ్రప్రదేశ్ జిల్లా, సీజన్, వాతావరణం మరియు నేల ఆరోగ్య కార్డు ఆధారంగా పంట సూచనలు",
    crop_btn: "🌱 ఉత్తమ పంటలు చూపించు",
    crop_loading: "పంటలను వెతుకుతోంది...",
    crop_results: "🎯 సిఫార్సు చేసిన పంటలు",

    soil_title: "🧪 నేల విశ్లేషణ & సాయిల్ హెల్త్ కార్డ్",
    soil_sub: "ఆంధ్రప్రదేశ్ జిల్లా నేల వివరాలు మరియు పోషకాల విశ్లేషణ",
    soil_btn: "🔍 నేల ఆరోగ్యాన్ని పరిశీలించండి",
    soil_loading: "పరిశీలిస్తోంది...",

    wx_title: "🌤️ వాతావరణ సూచన & విశ్లేషణ",
    wx_sub: "7 రోజుల వాతావరణ సూచన & సీజనల్ వివరాలు — {district}, ఆంధ్రప్రదేశ్",

    mkt_title: "💰 ఆంధ్రప్రదేశ్ మండి మార్కెట్ ధరలు",
    mkt_sub: "APMC మండి ధరలు మరియు కనీస మద్దతు ధర (MSP) వివరాలు",
    mkt_search: "వెతకండి",

    adv_title: "🤖 AI వ్యవసాయ సలహాదారు",
    adv_sub: "పంటలు, నేల, వాతావరణం, తెగుళ్లు మరియు మండి ధరలపై వ్యక్తిగత సలహాలు",
    adv_clear: "🗑️ క్లియర్",
    adv_send: "📤 పంపండి",
    adv_placeholder: "{district} పంటలు, నేల, వర్షం, తెగుళ్లు లేదా ధరల గురించి అడగండి లేదా మాట్లాడండి...",
    chat_welcome: "నమస్తే! నేను AgriGuardian AI 🌱. ఆంధ్రప్రదేశ్ పంటలు, నేల, వాతావరణం, తెగుళ్లు లేదా మండి ధరల గురించి తెలుగులో అడగండి లేదా మాట్లాడండి.",

    voice_listen: "🔊 వినండి",
    voice_stop: "⏹ ఆపండి",
    voice_speak_hint: "మైక్ నొక్కి మాట్లాడండి",
    voice_listening: "వింటోంది...",
    translate_btn: "🌐 తెలుగులోకి అనువదించు",
    translating: "అనువదిస్తోంది...",
  },
  hi: {
    nav_dashboard: "डैशबोर्ड",
    nav_disease: "रोग पहचान",
    nav_crops: "फसलें",
    nav_soil: "मिट्टी",
    nav_weather: "मौसम",
    nav_market: "मंडी भाव",
    nav_advisor: "सलाहकार",
    auth_signup: "साइन अप",
    auth_login: "लॉगिन",
    auth_logout: "लॉगआउट",

    hero_badge: "🌾 स्मार्ट कृषि सहायक • आंध्र प्रदेश",
    hero_sub: "स्मार्ट और सटीक कृषि निर्णय सहायता प्रणाली",
    hero_desc:
      "आंध्र प्रदेश के सभी 26 जिलों के किसानों के लिए — पत्ती रोग पहचान, स्मार्ट फसल सुझाव, मृदा स्वास्थ्य कार्ड विश्लेषण, 7-दिन का मौसम, APMC मंडी भाव और AI कृषि सलाहकार।",
    hero_signup: "✨ मुफ्त साइन अप करें",
    hero_dashboard: "📊 {district} डैशबोर्ड खोलें",
    hero_scan: "🔬 पत्ती रोग जांचें",
    stat_districts: "AP जिले शामिल",
    stat_weather: "मौसम और वर्षा रुझान",
    stat_crops: "फसल सलाह",
    home_modules_title: "एकीकृत कृषि मॉड्यूल",
    home_modules_sub: "वर्तमान चयनित जिला:",
    home_cta_title: "{district} जिले की कृषि जानकारी देखने के लिए तैयार हैं?",
    home_cta_sub: "फसल, मिट्टी, मौसम, रोग और मंडी भाव की जानकारी एक ही जगह पाएं।",
    home_cta_account: "किसान खाता बनाएं",
    home_cta_explore: "डैशबोर्ड देखें",

    mod_dashboard_title: "किसान डैशबोर्ड",
    mod_dashboard_desc: "{district} के लिए मिट्टी, प्रमुख फसलें और मौसमी जानकारी एक साथ।",
    mod_dashboard_stat: "सभी 26 AP जिले",
    mod_disease_title: "पत्ती रोग पहचान",
    mod_disease_desc: "तुरंत रोग पहचान और उपचार सलाह के लिए पत्ती की साफ फोटो अपलोड करें।",
    mod_disease_stat: "तुरंत पत्ती स्कैन",
    mod_crop_title: "फसल अनुशंसा",
    mod_crop_desc: "जिले के मौसम, सीजन और मृदा स्वास्थ्य कार्ड के अनुसार स्मार्ट फसल सुझाव।",
    mod_crop_stat: "स्मार्ट फसल मिलान",
    mod_soil_title: "मिट्टी विश्लेषण",
    mod_soil_desc: "pH, N, P, K और जैविक कार्बन की जांच करें और खाद की सही सलाह पाएं।",
    mod_soil_stat: "पोषक तत्व जांच",
    mod_weather_title: "मौसम और जलवायु",
    mod_weather_desc: "{district} के लिए 7-दिन का मौसम पूर्वानुमान और वर्षा विश्लेषण।",
    mod_weather_stat: "7-दिन + मौसमी",
    mod_market_title: "AP मंडी भाव",
    mod_market_desc: "आंध्र प्रदेश APMC मंडी भाव और MSP तुलना देखें।",
    mod_market_stat: "APMC + MSP भाव",
    mod_advisor_title: "AI कृषि सलाहकार",
    mod_advisor_desc: "फसल, सिंचाई, मिट्टी, रोग और मंडी भाव के बारे में कभी भी पूछें।",
    mod_advisor_stat: "24/7 कृषि मदद",

    dash_title: "🌾 किसान निर्णय डैशबोर्ड",
    dash_sub: "सटीक कृषि अवलोकन — {district}, आंध्र प्रदेश",
    dash_quick_tools: "🧭 {district} के लिए त्वरित कृषि उपकरण",

    dis_title: "🌿 पौधों की पत्ती रोग पहचान",
    dis_sub: "तुरंत रोग पहचान और उपचार के लिए पत्ती की साफ फोटो अपलोड करें",
    dis_upload: "📸 पत्ती की फोटो अपलोड करें",
    dis_drop: "फोटो चुनें या यहां छोड़ें",
    dis_detect: "🔍 रोग पहचानें",
    dis_detecting: "फोटो की जांच हो रही है...",
    dis_reset: "🔄 रीसेट",

    crop_title: "🌾 जिला-वार फसल अनुशंसा",
    crop_sub: "आपके जिले, सीजन, मौसम और मृदा स्वास्थ्य कार्ड के अनुसार स्मार्ट फसल सुझाव",
    crop_btn: "🌱 अनुशंसित फसलें पाएं",
    crop_loading: "सर्वोत्तम फसलें खोज रहे हैं...",
    crop_results: "🎯 शीर्ष अनुशंसित फसलें",

    soil_title: "🧪 मिट्टी विश्लेषण और मृदा स्वास्थ्य कार्ड",
    soil_sub: "आंध्र प्रदेश जिला मिट्टी प्रोफाइल और पोषक तत्व विश्लेषक",
    soil_btn: "🔍 मिट्टी की जांच करें",
    soil_loading: "जांच हो रही है...",

    wx_title: "🌤️ मौसम पूर्वानुमान और विश्लेषण",
    wx_sub: "7-दिन का मौसम पूर्वानुमान और मौसमी विश्लेषण — {district}, आंध्र प्रदेश",

    mkt_title: "💰 आंध्र प्रदेश मंडी बाजार भाव",
    mkt_sub: "APMC मंडी वस्तु भाव और भारत सरकार MSP तुलना",
    mkt_search: "खोजें",

    adv_title: "🤖 AI कृषि सलाहकार",
    adv_sub: "फसलों, मिट्टी, मौसम, रोगों और मंडी भाव के लिए व्यक्तिगत मार्गदर्शन",
    adv_clear: "🗑️ साफ़ करें",
    adv_send: "📤 भेजें",
    adv_placeholder: "{district} की फसलों, मिट्टी, सिंचाई या भाव के बारे में पूछें या बोलें...",
    chat_welcome: "नमस्ते! मैं AgriGuardian AI 🌱 हूं। आंध्र प्रदेश की फसलों, मिट्टी, मौसम, रोगों या मंडी भाव के बारे में हिंदी में पूछें या बोलें।",

    voice_listen: "🔊 सुनें",
    voice_stop: "⏹ रोकें",
    voice_speak_hint: "बोलकर पूछें",
    voice_listening: "सुन रहा है...",
    translate_btn: "🌐 हिंदी में अनुवाद करें",
    translating: "अनुवाद हो रहा है...",
  },
};

const LanguageContext = createContext();

export const useLanguage = () => {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    throw new Error("useLanguage must be used within LanguageProvider");
  }
  return ctx;
};

const cleanSpeechText = (raw) =>
  String(raw || "")
    .replace(/\*\*/g, "")
    .replace(/[#*_`~]/g, " ")
    .replace(/[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();

export const LanguageProvider = ({ children }) => {
  const [language, setLanguageState] = useState(() => {
    const saved = localStorage.getItem("ag_language");
    return saved && TRANSLATIONS[saved] ? saved : "en";
  });
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [translationCache] = useState(() => new Map());

  const langMeta = LANGUAGES.find((l) => l.code === language) || LANGUAGES[0];

  const setLanguage = (code) => {
    if (TRANSLATIONS[code]) {
      setLanguageState(code);
      localStorage.setItem("ag_language", code);
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
        setIsSpeaking(false);
      }
    }
  };

  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && window.speechSynthesis) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const t = useCallback(
    (key, vars = {}) => {
      const dict = TRANSLATIONS[language] || TRANSLATIONS.en;
      let str = dict[key] ?? TRANSLATIONS.en[key] ?? key;
      Object.entries(vars).forEach(([k, v]) => {
        str = str.replace(new RegExp(`\\{${k}\\}`, "g"), v ?? "");
      });
      return str;
    },
    [language]
  );

  const stopSpeaking = useCallback(() => {
    if (typeof window !== "undefined" && window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    setIsSpeaking(false);
  }, []);

  const speakText = useCallback(
    (rawText) => {
      if (typeof window === "undefined" || !("speechSynthesis" in window)) {
        return false;
      }
      const text = cleanSpeechText(rawText);
      if (!text) return false;

      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = langMeta.speechLocale;
      utterance.rate = 0.96;

      const voices = window.speechSynthesis.getVoices() || [];
      const exact = voices.find((v) => v.lang.toLowerCase() === langMeta.speechLocale.toLowerCase());
      const prefix = voices.find((v) => v.lang.toLowerCase().startsWith(language));
      const indianFallback = voices.find((v) => v.lang.toLowerCase().includes("in"));
      if (exact || prefix || indianFallback) {
        utterance.voice = exact || prefix || indianFallback;
      }

      utterance.onstart = () => setIsSpeaking(true);
      utterance.onend = () => setIsSpeaking(false);
      utterance.onerror = () => setIsSpeaking(false);
      setIsSpeaking(true);
      window.speechSynthesis.speak(utterance);
      return true;
    },
    [language, langMeta.speechLocale]
  );

  const translateDynamic = useCallback(
    async (texts, targetCode = language) => {
      if (!Array.isArray(texts) || texts.length === 0 || targetCode === "en") {
        return texts;
      }
      const targetMeta = LANGUAGES.find((l) => l.code === targetCode) || langMeta;
      const uncachedIndices = [];
      const uncachedTexts = [];
      const results = [...texts];

      texts.forEach((txt, idx) => {
        const key = `${targetCode}::${txt}`;
        if (!txt || !String(txt).trim()) {
          results[idx] = txt;
        } else if (translationCache.has(key)) {
          results[idx] = translationCache.get(key);
        } else {
          uncachedIndices.push(idx);
          uncachedTexts.push(String(txt));
        }
      });

      if (uncachedTexts.length === 0) return results;

      const resp = await translateTexts({
        texts: uncachedTexts,
        targetLanguage: targetMeta.apiName,
      });
      const translated = resp.translations || uncachedTexts;
      uncachedIndices.forEach((origIdx, i) => {
        const val = translated[i] ?? uncachedTexts[i];
        translationCache.set(`${targetCode}::${uncachedTexts[i]}`, val);
        results[origIdx] = val;
      });
      return results;
    },
    [language, langMeta, translationCache]
  );

  return (
    <LanguageContext.Provider
      value={{
        language,
        setLanguage,
        languageName: langMeta.apiName,
        speechLocale: langMeta.speechLocale,
        languages: LANGUAGES,
        t,
        speakText,
        stopSpeaking,
        isSpeaking,
        translateDynamic,
      }}
    >
      {children}
    </LanguageContext.Provider>
  );
};
