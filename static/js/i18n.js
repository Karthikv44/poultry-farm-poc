// Internationalisation: English and Tamil
export const LANGS = ["en", "ta"];

export const STRINGS = {
  en: {
    appName: "Flock Check",
    appSub: "Screen your cages for visibly sick birds",
    tabScan: "Check cage",
    tabDash: "Dashboard",
    cagePlaceholder: "Cage number, e.g. A-12",
    takePhoto: "📷 Take photo",
    uploadPhoto: "📁 Upload photo",
    photoHint: "Shoot from the front, slightly above head height, while birds feed.",
    checking: "Checking birds…",
    healthy: "Looks healthy",
    review: "Check this cage",
    urgent: "⚠️ Urgent — call the vet",
    cant_tell: "Retake photo",
    birdsVisible: (n) => `${n} bird${n === 1 ? "" : "s"} visible.`,
    flaggedBird: (i) => `Bird ${i + 1}`,
    wasThisRight: "Was this right?",
    correct: "✓ Yes, correct",
    wrong: "✗ No, wrong",
    saved: "Saved",
    retake: "Retake",
    retry: "Try again",
    photoError: "Could not read photo",
    networkError: "No network — your photo is kept. Tap "Try again" when back online.",
    serverError: "Analysis failed — please try again.",
    dashTitle: "Dashboard",
    totalScans: "Photos checked",
    urgentLabel: "Urgent",
    reviewLabel: "Need checking",
    accuracy: "Marked correct",
    signsTitle: "Signs seen",
    noSigns: "No signs recorded yet.",
    cagesTitle: "Cages needing attention",
    noCages: "No urgent or review scans yet.",
    recentTitle: "Recent checks",
    noRecent: "Check a cage to see it here.",
    exportCsv: "⬇ Download report (CSV)",
    dateFrom: "From",
    dateTo: "To",
    apply: "Apply",
    offlineBanner: "You're offline",
    noCageNumber: "No cage number",
  },
  ta: {
    appName: "Flock Check",
    appSub: "உங்கள் கூண்டுகளை பரிசோதிக்கவும்",
    tabScan: "கூண்டு சரிபார்",
    tabDash: "டாஷ்போர்டு",
    cagePlaceholder: "கூண்டு எண், எ.கா. A-12",
    takePhoto: "📷 புகைப்படம் எடுக்கவும்",
    uploadPhoto: "📁 படம் பதிவேற்றவும்",
    photoHint: "பறவைகள் தீவனம் உண்ணும்போது, முன்பக்கத்திலிருந்து சற்று மேலிருந்து படம் எடுக்கவும்.",
    checking: "பறவைகள் சரிபார்க்கப்படுகின்றன…",
    healthy: "ஆரோக்கியமாக தெரிகிறது",
    review: "இந்த கூண்டை சரிபார்க்கவும்",
    urgent: "⚠️ அவசரம் — கால்நடை மருத்துவரை அழைக்கவும்",
    cant_tell: "மீண்டும் படம் எடுக்கவும்",
    birdsVisible: (n) => `${n} பறவை தெரிகிறது.`,
    flaggedBird: (i) => `பறவை ${i + 1}`,
    wasThisRight: "இது சரியா?",
    correct: "✓ ஆம், சரி",
    wrong: "✗ இல்லை, தவறு",
    saved: "சேமிக்கப்பட்டது",
    retake: "மீண்டும் எடுக்கவும்",
    retry: "மீண்டும் முயலவும்",
    photoError: "படத்தை படிக்க முடியவில்லை",
    networkError: "நெட்வொர்க் இல்லை — உங்கள் படம் வைக்கப்பட்டுள்ளது.",
    serverError: "பகுப்பாய்வு தோல்வியடைந்தது — மீண்டும் முயலவும்.",
    dashTitle: "டாஷ்போர்டு",
    totalScans: "சரிபார்க்கப்பட்ட படங்கள்",
    urgentLabel: "அவசரம்",
    reviewLabel: "சரிபார்க்க வேண்டியவை",
    accuracy: "சரியாக குறிக்கப்பட்டவை",
    signsTitle: "கண்டறியப்பட்ட அறிகுறிகள்",
    noSigns: "இன்னும் அறிகுறிகள் பதிவு இல்லை.",
    cagesTitle: "கவனிக்க வேண்டிய கூண்டுகள்",
    noCages: "அவசர அல்லது சரிபார்ப்பு ஸ்கேன்கள் இல்லை.",
    recentTitle: "சமீபத்திய சரிபார்ப்புகள்",
    noRecent: "கூண்டைச் சரிபார்க்க முதல் பதிவு காணலாம்.",
    exportCsv: "⬇ அறிக்கையைப் பதிவிறக்கவும் (CSV)",
    dateFrom: "தொடக்கம்",
    dateTo: "முடிவு",
    apply: "பயன்படுத்து",
    offlineBanner: "நீங்கள் ஆஃப்லைனில் உள்ளீர்கள்",
    noCageNumber: "கூண்டு எண் இல்லை",
  },
};

let _lang = localStorage.getItem("lang") || "en";

export function getLang() {
  return _lang;
}

export function setLang(lang) {
  if (!LANGS.includes(lang)) return;
  _lang = lang;
  localStorage.setItem("lang", lang);
}

export function t(key, ...args) {
  const val = STRINGS[_lang][key] ?? STRINGS["en"][key] ?? key;
  return typeof val === "function" ? val(...args) : val;
}
