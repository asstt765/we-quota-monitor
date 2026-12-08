/* ==========================================================================
   WE Monitor v2.0.0 — Bilingual (AR RTL / EN LTR), Dual-Theme, CSRF-Safe UI
   ========================================================================== */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);

  const esc = (s) =>
    String(s ?? "").replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));

  const bdi = (val) => `<bdi dir="ltr">${esc(val)}</bdi>`;

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="we-csrf-token"]');
    return meta ? meta.getAttribute("content") || "" : "";
  }

  async function apiGet(path) {
    const res = await fetch(path, { cache: "no-store" });
    return res.json();
  }

  async function apiPost(path, payload = {}) {
    const res = await fetch(path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-Requested-With": "WEMonitor",
        "X-WE-Token": getCsrfToken(),
      },
      body: JSON.stringify(payload),
    });
    return res.json();
  }

  // ---------------- Bilingual Dictionary ----------------
  const I18N = {
    ar: {
      docTitle: "WE Monitor — متابعة الباقة والسرعة",
      brandTitle: "Monitor — متابعة الباقة والسرعة",
      demoBadge: "✨ وضع المعاينة",
      loadingStatus: "جاري التحميل...",
      langToggleTip: "Switch to English",
      themeToggleTip: "تبديل المظهر الفاتح والداكن",
      themeLight: "فاتح",
      themeDark: "داكن",
      refreshQuota: "تحديث الباقة",
      refreshingQuota: "جاري التحديث...",
      hideTip: "تصغير البرنامج في الخلفية بجانب الساعة",
      hideToTray: "للخلفية",
      tabOverview: "نظرة عامة",
      tabRouter: "الراوتر والأجهزة",
      tabSettings: "الإعدادات والتنبيهات",
      enterCaptchaBtn: "🔐 إدخال رمز التحقق",
      loginTitle: "🔐 تسجيل الدخول بحساب WE",
      loginLead: "اكتب رقم الأرضي وكلمة سر my.te.eg مرة واحدة — يحفظ البرنامج الجلسة مشفّرة محلياً ويجدّد قراءة الباقة تلقائياً.",
      landlineLabel: "👤 رقم التليفون الأرضي (بكود المحافظة)",
      landlinePlaceholder: "مثال: 0223456789 أو 034567890",
      passwordLabel: "🔑 كلمة سر حساب my.te.eg / تطبيق My WE",
      showPasswordTip: "إظهار / إخفاء كلمة السر",
      loginSubmit: "دخول وحفظ الجلسة ✅",
      manualEntryBtn: "✏️ إدخال يدوي",
      dpapiNote: "🛡️ تُحفظ الجلسة محلياً فقط ومشفّرة عبر Windows DPAPI على حساب جهازك.",
      quotaCardTitle: "📦 رصيد الباقة",
      gbRemaining: "جيجا متبقية",
      usedLabel: "المستهلك",
      totalLabel: "الإجمالي",
      usedPctLabel: "نسبة السحب",
      planCardTitle: "📅 تفاصيل الباقة والتجديد",
      subscriberLabel: "👤 اسم المشترك",
      offerLabel: "🏷️ الباقة",
      planSpeedLabel: "🚀 سرعة الباقة",
      renewedLabel: "🔁 تاريخ الاشتراك / التجديد",
      expiresLabel: "🗓️ ميعاد التجديد القادم",
      daysLeftLabel: "⏳ الأيام المتبقية",
      dailyAllowLabel: "🎯 المعدل اليومي المتاح",
      balanceLabel: "💰 الرصيد الحالي",
      renewalCostLabel: "💳 تكلفة التجديد (شامل الضريبة)",
      etaLabel: "⚡ تكفي بالسرعة الحالية",
      speedCardTitle: "⚡ السرعة اللحظية",
      downloadLabel: "📥 التحميل",
      uploadLabel: "📤 الرفع",
      peakLabel: "🏔️ أعلى سرعة",
      legendDown: "تحميل (Download)",
      legendUp: "رفع (Upload)",
      sessionUsageLabel: "استهلاك الجلسة الحالية",
      todayCardTitle: "📆 استهلاك اليوم وآخر 7 أيام",
      exportCsv: "تصدير CSV",
      lineTodayLabel: "🌐 الخط بالكامل",
      afterLoginHint: "تظهر بعد الربط",
      pcTodayLabel: "💻 هذا الجهاز",
      dailyRatioLabel: "🎯 من حصة اليوم",
      calcAfterSync: "تُحسب مع الباقة",
      last7DaysTitle: "🗓️ سجل آخر 7 أيام",
      savedLocallyHint: "محفوظ محلياً",
      routerCardTitle: "📡 راوتر Huawei والأجهزة المتصلة",
      routerSubtitle: "إدارة سرعات الشبكة والأجهزة والحظر المباشر على الراوتر",
      refreshDevices: "تحديث الأجهزة",
      connectRouterBtn: "ربط الراوتر",
      routerSettingsBtn: "إعدادات الراوتر",
      routerChecking: "⏳ جاري التحقق من اتصال الراوتر...",
      routerAutoConnecting: "⏳ جاري الاتصال التلقائي بالراوتر...",
      routerUnconfLead: "اربط راوتر Huawei DN8245V / DG8045 (على 192.168.1.1) لعرض جميع الأجهزة المتصلة، واستهلاك شبكتي 2.4G و 5G، وتحديد السرعة أو حظر أي جهاز مباشرة من الراوتر.",
      connectRouterNow: "🔗 ربط الراوتر الآن",
      devSearchPlaceholder: "🔍 ابحث بالاسم أو IP أو MAC...",
      onlineNowFilter: "المتصل الآن",
      allDevicesFilter: "كل الأجهزة",
      routerHardwareNote: "💡 تُطبّق حدود السرعة (QoS) والحظر مباشرة داخل الراوتر وتستمر 24/7 حتى بعد إغلاق الكمبيوتر.",
      generalSettingsTitle: "⚙️ التشغيل والتحديث التلقائي",
      optAutoRefreshTitle: "تحديث تلقائي لرصيد WE",
      optAutoRefreshDesc: "يبقي الجلسة نشطة ويحدّث الاستهلاك في الخلفية",
      optIntervalTitle: "الفاصل الزمني للتحديث (دقائق)",
      optIntervalDesc: "من 3 إلى 120 دقيقة",
      optAutostartTitle: "تشغيل تلقائي مع ويندوز",
      optAutostartDesc: "يبدأ صامتاً في الخلفية بجانب الساعة عند فتح الجهاز",
      optTrayTitle: "تصغير للخلفية عند إغلاق النافذة (X)",
      optTrayDesc: "يحرّر ذاكرة الواجهة مع استمرار المراقبة في الخلفية",
      alertsSettingsTitle: "🔔 تنبيهات استهلاك الباقة الذكية",
      optAlert80Title: "تنبيه عند استهلاك 80% من الباقة",
      optAlert80Desc: "تحذير مبكر لمتابعة الأيام المتبقية",
      optAlert90Title: "تنبيه عند استهلاك 90% من الباقة",
      optAlert90Desc: "تنبيه مرتفع قبل نفاد الرصيد الأساسي",
      optAlert100Title: "تنبيه عند نفاد الباقة (100%)",
      optAlert100Desc: "تنبيه حرج عند انتهاء الجيجات المتاحة",
      optDailyBudgetTitle: "تنبيه تجاوز المعدل اليومي المسموح",
      optDailyBudgetDesc: "ينبّهك إذا تخطى سحب اليوم الحصة اليومية المتوازنة",
      accountDataTitle: "🗂️ البيانات والحسابات المتصلة",
      manualQuotaBtn: "✏️ إدخال رصيد الباقة يدوياً",
      exportUsageCsvBtn: "📥 تصدير السجل (CSV)",
      exportUsageJsonBtn: "📄 تصدير السجل (JSON)",
      disconnectWeBtn: "🚪 فصل حساب WE",
      disconnectRouterBtn: "📡 فصل الراوتر",
      quitAppBtn: "❌ إغلاق البرنامج نهائياً",
      captchaTitle: "🔐 رمز التحقق من موقع WE",
      captchaDesc: "طلبت بوابة WE التحقق البشري — اكتب الحروف والأرقام الظاهرة في الصورة:",
      captchaPlaceholder: "اكتب الرمز هنا...",
      confirmBtn: "تأكيد ✅",
      reloadCaptchaBtn: "🔄 صورة أخرى",
      cancelBtn: "إلغاء",
      routerModalConnectTitle: "📡 ربط راوتر Huawei",
      routerModalSettingsTitle: "⚙️ إعدادات راوتر Huawei",
      routerSavedNotice: "🔒 كلمة السر محفوظة ومشفّرة (Windows DPAPI) — يتم تجديد الجلسة تلقائياً. اترك الحقل فارغاً للاحتفاظ بها أو اكتب كلمة السر الجديدة.",
      routerUrlLabel: "🌐 عنوان الراوتر",
      routerUserLabel: "👤 اسم المستخدم",
      routerPassLabel: "🔑 كلمة سر الراوتر",
      routerPassPlaceholder: "اكتب كلمة سر الراوتر...",
      routerPassSavedPlaceholder: "•••••••• (محفوظة ومشفّرة)",
      routerPassKeepHint: " — اتركها فارغة للاحتفاظ بالمحفوظة",
      saveAndConnectBtn: "حفظ واتصال ✅",
      reconnectSaveBtn: "إعادة اتصال / حفظ ✅",
      disconnectShortBtn: "فصل",
      manualModalTitle: "✏️ إدخال رصيد الباقة يدوياً",
      manualTotalLabel: "📊 إجمالي الباقة (GB)",
      manualRemainLabel: "✅ المتبقي الآن (GB)",
      manualExpiresLabel: "📅 تاريخ التجديد (اختياري)",
      saveBtn: "حفظ ✅",
      nicknameModalTitle: "✏️ تسمية الجهاز",
      nicknameTargetPrefix: "الجهاز:",
      nicknameInputLabel: "🏷️ الاسم المخصّص (اتركه فارغاً لاستعادة اسم الراوتر)",
      nicknamePlaceholder: "مثال: لابتوب العمل / شاشة الصالة",
      resetNameBtn: "استعادة الأصلي",
      statusNeedLogin: "سجّل دخولك مرة واحدة لربط باقة WE",
      statusDemo: "وضع المعاينة التفاعلي · بيانات تجريبية حية",
      statusConnectedCookies: "متصل بـ WE (الجلسة محفوظة) · يعمل في الخلفية",
      statusConnectedApi: "متصل بـ WE · يعمل في الخلفية",
      statusManual: "رصيد يدوي · يعمل في الخلفية",
      sessionSavedTag: "🍪 جلسة محفوظة",
      sessionDemoTag: "✨ معاينة",
      sessionOfficialTag: "WE الرسمي",
      sessionManualTag: "يدوي",
      captchaNeededMsg: "WE طلبت رمز تحقق لتجديد الجلسة.",
      weConnProblem: "مشكلة في الاتصال بخدمة WE",
      connectingWe: "⏳ جاري الاتصال بخدمة WE...",
      loginFailed: "فشل تسجيل الدخول",
      connErrorPrefix: "تعذّر الاتصال: ",
      verifyingCaptcha: "⏳ جاري التحقق...",
      wrongCaptcha: "رمز التحقق غير صحيح",
      verifyFailed: "فشل التحقق",
      confirmWeLogout: "هل تريد فصل حساب WE وحذف الجلسة المحفوظة؟",
      confirmRouterLogout: "هل تريد فصل الراوتر وحذف بياناته المحفوظة؟",
      confirmQuitApp: "هل تريد إغلاق WE Monitor نهائياً؟",
      lowUsageEta: "استهلاك هادئ حالياً",
      todayLabel: "اليوم",
      sinceMidnight: "من بداية اليوم (12:00 ص)",
      sinceTimePrefix: "من الساعة ",
      defaultAdapter: "الشبكة",
      unlimitedSpeed: "مفتوح",
      networkSpeedOpt: "سرعة الشبكة",
      limitOptPrefix: "حد ",
      noDevicesMatch: "لا توجد أجهزة مطابقة حالياً.",
      blockedBadge: "محظور",
      offlineText: "غير متصل",
      onlineText: "متصل",
      blockBtn: "🚫 حظر",
      unblockBtn: "✅ فك الحظر",
      editNicknameTip: "تسمية الجهاز",
      devSpeedTip: "تحديد سرعة هذا الجهاز",
      settingBandSpeed: "⏳ جاري ضبط سرعة الشبكة...",
      settingDevSpeed: "⏳ جاري تطبيق سرعة الجهاز...",
      applyingBlock: "⏳ جاري تحديث حالة الحظر...",
      savingNickname: "⏳ جاري حفظ اسم الجهاز...",
      enterRouterPassErr: "اكتب كلمة سر الراوتر.",
      connectingRouter: "⏳ جاري الاتصال بالراوتر...",
      actionFailed: "تعذّر تنفيذ العملية",
      settingsSaved: "✓ تم الحفظ",
      confirmBlockDevice: "حظر الجهاز من الواي فاي (2.4G و 5G)؟",
      lastUpdatedPrefix: "آخر تحديث: ",
      syncedFromWePrefix: "آخر تحديث من WE: ",
      syncedManualPrefix: "آخر إدخال يدوي: ",
      deductedPcSuffix: "خصم لحظي للجهاز: ",
    },
    en: {
      docTitle: "WE Monitor — Quota, Speed & Router Control",
      brandTitle: "Monitor — Quota, Speed & Router",
      demoBadge: "✨ Demo Mode",
      loadingStatus: "Loading...",
      langToggleTip: "التبديل إلى العربية",
      themeToggleTip: "Toggle Light / Dark theme",
      themeLight: "Light",
      themeDark: "Dark",
      refreshQuota: "Refresh Quota",
      refreshingQuota: "Refreshing...",
      hideTip: "Minimize window to system tray",
      hideToTray: "To Tray",
      tabOverview: "Overview",
      tabRouter: "Router & Devices",
      tabSettings: "Settings & Alerts",
      enterCaptchaBtn: "🔐 Enter CAPTCHA",
      loginTitle: "🔐 Sign in to My WE",
      loginLead: "Enter your landline number and my.te.eg password once — your session is encrypted locally and refreshed automatically.",
      landlineLabel: "👤 Landline Number (with governorate area code)",
      landlinePlaceholder: "e.g. 0223456789 or 034567890",
      passwordLabel: "🔑 my.te.eg / My WE App Password",
      showPasswordTip: "Show / hide password",
      loginSubmit: "Sign In & Save Session ✅",
      manualEntryBtn: "✏️ Manual Entry",
      dpapiNote: "🛡️ Credentials and cookies stay local only, encrypted with Windows DPAPI.",
      quotaCardTitle: "📦 Quota Balance",
      gbRemaining: "GB Remaining",
      usedLabel: "Used",
      totalLabel: "Total",
      usedPctLabel: "Used %",
      planCardTitle: "📅 Plan & Renewal Details",
      subscriberLabel: "👤 Subscriber",
      offerLabel: "🏷️ Plan",
      planSpeedLabel: "🚀 Plan Speed",
      renewedLabel: "🔁 Last Renewal",
      expiresLabel: "🗓️ Next Renewal Date",
      daysLeftLabel: "⏳ Days Remaining",
      dailyAllowLabel: "🎯 Safe Daily Allowance",
      balanceLabel: "💰 Current Balance",
      renewalCostLabel: "💳 Renewal Cost (incl. VAT)",
      etaLabel: "⚡ Estimated Runway at Current Speed",
      speedCardTitle: "⚡ Real-Time Speed",
      downloadLabel: "📥 Download",
      uploadLabel: "📤 Upload",
      peakLabel: "🏔️ Session Peak",
      legendDown: "Download",
      legendUp: "Upload",
      sessionUsageLabel: "Current Session Traffic",
      todayCardTitle: "📆 Today & Last 7 Days",
      exportCsv: "Export CSV",
      lineTodayLabel: "🌐 Whole Line Today",
      afterLoginHint: "Available after sign-in",
      pcTodayLabel: "💻 This PC Today",
      dailyRatioLabel: "🎯 Daily Budget Used",
      calcAfterSync: "Calculated with quota",
      last7DaysTitle: "🗓️ Last 7 Days History",
      savedLocallyHint: "Stored locally",
      routerCardTitle: "📡 Huawei Router & Connected Devices",
      routerSubtitle: "Manage Wi-Fi band caps, per-device QoS speeds, and MAC blocking directly on router hardware",
      refreshDevices: "Refresh Devices",
      connectRouterBtn: "Connect Router",
      routerSettingsBtn: "Router Settings",
      routerChecking: "⏳ Checking router connection...",
      routerAutoConnecting: "⏳ Connecting to router with saved credentials...",
      routerUnconfLead: "Connect your Huawei DN8245V / DG8045 router (192.168.1.1) to view connected devices, 2.4G vs 5G GB totals, and set hardware speed caps or block devices.",
      connectRouterNow: "🔗 Connect Router Now",
      devSearchPlaceholder: "🔍 Search by nickname, hostname, IP, or MAC...",
      onlineNowFilter: "Online Now",
      allDevicesFilter: "All Devices",
      routerHardwareNote: "💡 QoS speed limits and MAC blocks run 24/7 directly on the router hardware even when this PC is off.",
      generalSettingsTitle: "⚙️ Background & Auto-Refresh",
      optAutoRefreshTitle: "Auto-refresh WE quota",
      optAutoRefreshDesc: "Keeps session alive and syncs usage periodically",
      optIntervalTitle: "Refresh interval (minutes)",
      optIntervalDesc: "Between 3 and 120 minutes",
      optAutostartTitle: "Launch at Windows startup",
      optAutostartDesc: "Starts silently in the system tray when you log in",
      optTrayTitle: "Minimize to system tray on close (X)",
      optTrayDesc: "Frees UI memory while keeping background monitoring active",
      alertsSettingsTitle: "🔔 Smart Quota Threshold Alerts",
      optAlert80Title: "Alert at 80% quota consumed",
      optAlert80Desc: "Early heads-up to pace remaining days",
      optAlert90Title: "Alert at 90% quota consumed",
      optAlert90Desc: "High usage warning before main bundle exhaustion",
      optAlert100Title: "Alert at 100% quota exhausted",
      optAlert100Desc: "Critical notice when bundle data reaches zero",
      optDailyBudgetTitle: "Daily allowance exceeded alert",
      optDailyBudgetDesc: "Warns when today's line usage exceeds your daily budget",
      accountDataTitle: "🗂️ Data Export & Connected Accounts",
      manualQuotaBtn: "✏️ Manual Quota Entry",
      exportUsageCsvBtn: "📥 Export Usage (CSV)",
      exportUsageJsonBtn: "📄 Export Usage (JSON)",
      disconnectWeBtn: "🚪 Disconnect WE Account",
      disconnectRouterBtn: "📡 Disconnect Router",
      quitAppBtn: "❌ Quit Application",
      captchaTitle: "🔐 WE Human Verification",
      captchaDesc: "WE requested human verification — type the characters shown in the image:",
      captchaPlaceholder: "Enter verification code...",
      confirmBtn: "Confirm ✅",
      reloadCaptchaBtn: "🔄 New Image",
      cancelBtn: "Cancel",
      routerModalConnectTitle: "📡 Connect Huawei Router",
      routerModalSettingsTitle: "⚙️ Huawei Router Settings",
      routerSavedNotice: "🔒 Router password is encrypted locally (Windows DPAPI). Leave blank to keep the saved password, or enter a new one.",
      routerUrlLabel: "🌐 Router URL",
      routerUserLabel: "👤 Username",
      routerPassLabel: "🔑 Router Password",
      routerPassPlaceholder: "Enter router password...",
      routerPassSavedPlaceholder: "•••••••• (saved & encrypted)",
      routerPassKeepHint: " — leave blank to keep saved",
      saveAndConnectBtn: "Save & Connect ✅",
      reconnectSaveBtn: "Reconnect / Save ✅",
      disconnectShortBtn: "Disconnect",
      manualModalTitle: "✏️ Manual Quota Entry",
      manualTotalLabel: "📊 Total Quota (GB)",
      manualRemainLabel: "✅ Remaining Now (GB)",
      manualExpiresLabel: "📅 Renewal Date (optional)",
      saveBtn: "Save ✅",
      nicknameModalTitle: "✏️ Device Nickname",
      nicknameTargetPrefix: "Device:",
      nicknameInputLabel: "🏷️ Custom Nickname (leave empty to restore router hostname)",
      nicknamePlaceholder: "e.g. Living Room TV / Work Laptop",
      resetNameBtn: "Restore Default",
      statusNeedLogin: "Sign in once to link your WE quota",
      statusDemo: "Interactive Demo Mode · Live simulated telemetry",
      statusConnectedCookies: "Connected to WE (saved session) · Active in background",
      statusConnectedApi: "Connected to WE · Active in background",
      statusManual: "Manual quota mode · Active in background",
      sessionSavedTag: "🍪 Saved Session",
      sessionDemoTag: "✨ Demo",
      sessionOfficialTag: "Official WE",
      sessionManualTag: "Manual",
      captchaNeededMsg: "WE requested a CAPTCHA to renew your session.",
      weConnProblem: "Connection issue with WE service",
      connectingWe: "⏳ Connecting to WE server...",
      loginFailed: "Sign-in failed",
      connErrorPrefix: "Connection error: ",
      verifyingCaptcha: "⏳ Verifying...",
      wrongCaptcha: "Incorrect verification code",
      verifyFailed: "Verification failed",
      confirmWeLogout: "Disconnect WE account and remove saved session?",
      confirmRouterLogout: "Disconnect router and remove saved credentials?",
      confirmQuitApp: "Quit WE Monitor completely?",
      lowUsageEta: "Low traffic right now",
      todayLabel: "Today",
      sinceMidnight: "Tracked since 00:00",
      sinceTimePrefix: "Since ",
      defaultAdapter: "Network",
      unlimitedSpeed: "Unlimited",
      networkSpeedOpt: "Band Default",
      limitOptPrefix: "Cap ",
      noDevicesMatch: "No matching devices found.",
      blockedBadge: "Blocked",
      offlineText: "Offline",
      onlineText: "Online",
      blockBtn: "🚫 Block",
      unblockBtn: "✅ Unblock",
      editNicknameTip: "Edit device nickname",
      devSpeedTip: "Set device speed limit",
      settingBandSpeed: "⏳ Applying band speed limit...",
      settingDevSpeed: "⏳ Applying device speed limit...",
      applyingBlock: "⏳ Updating Wi-Fi block rule...",
      savingNickname: "⏳ Saving device nickname...",
      enterRouterPassErr: "Please enter the router password.",
      connectingRouter: "⏳ Connecting to router...",
      actionFailed: "Operation failed",
      settingsSaved: "✓ Saved",
      confirmBlockDevice: "Block this device on both 2.4G and 5G Wi-Fi?",
      lastUpdatedPrefix: "Updated: ",
      syncedFromWePrefix: "Synced from WE: ",
      syncedManualPrefix: "Manual entry: ",
      deductedPcSuffix: "Live PC deduction: ",
    },
  };

  // ---------------- Application State ----------------
  const savedLocalLang = safeStorageGet("we_monitor_lang");
  const savedLocalTheme = safeStorageGet("we_monitor_theme");
  let currentLang = savedLocalLang === "en" ? "en" : "ar";
  let currentTheme = savedLocalTheme === "light" ? "light" : "dark";
  let userChangedPrefs = Boolean(savedLocalLang || savedLocalTheme);

  let isDemoMode = false;
  let lastQuotaRes = null;
  let lastQuota = null;
  let lastSpeedRes = null;
  let lastChartHistory = [];
  let sessionPeakDown = 0;
  let latestCaptchaImg = null;

  let lastRouterRes = null;
  let routerData = null;
  let routerConfigured = false;
  let routerUrl = "https://192.168.1.1";
  let routerUser = "admin";
  let showOfflineDevs = false;
  let deviceSearchQuery = "";
  let activeNicknameMac = "";

  let lastSettings = {
    auto_refresh_enabled: true,
    auto_refresh_minutes: 8,
    autostart: false,
    minimize_to_tray: true,
    alert_thresholds: [80, 90, 100],
    daily_budget_alert: true,
    lang: "ar",
    theme: "dark",
  };

  function safeStorageGet(key) {
    try {
      return window.localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  function safeStorageSet(key, val) {
    try {
      window.localStorage.setItem(key, val);
    } catch {
      /* ignore private mode storage restrictions */
    }
  }

  const t = (key) => (I18N[currentLang] && I18N[currentLang][key]) || I18N.ar[key] || key;

  // ---------------- Theme & Language Application ----------------
  function applyLangAndTheme() {
    const html = document.documentElement;
    html.lang = currentLang;
    html.dir = currentLang === "ar" ? "rtl" : "ltr";
    html.dataset.theme = currentTheme;
    document.title = t("docTitle");

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(key);
    });
    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key) el.setAttribute("placeholder", t(key));
    });
    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const key = el.getAttribute("data-i18n-title");
      if (key) el.setAttribute("title", t(key));
    });

    $("langToggleLabel").textContent = currentLang === "ar" ? "English" : "العربية";
    $("themeToggleIcon").textContent = currentTheme === "dark" ? "☀️" : "🌙";
    $("themeToggleLabel").textContent = currentTheme === "dark" ? t("themeLight") : t("themeDark");

    updateDemoBadge();
    if (lastQuotaRes) renderQuota(lastQuotaRes);
    if (lastSpeedRes) renderSpeed(lastSpeedRes);
    if (lastRouterRes) renderRouter(lastRouterRes);
    drawChart(lastChartHistory);
  }

  function updateDemoBadge() {
    $("demoBadge").classList.toggle("hidden", !isDemoMode);
    $("demoBadge").textContent = t("demoBadge");
  }

  // ---------------- 3-Tab Navigation ----------------
  const TABS = [
    { btn: "tabBtnOverview", panel: "panelOverview" },
    { btn: "tabBtnRouter", panel: "panelRouter" },
    { btn: "tabBtnSettings", panel: "panelSettings" },
  ];

  function activateTab(btnId, moveFocus = false) {
    TABS.forEach(({ btn, panel }) => {
      const isSelected = btn === btnId;
      const b = $(btn);
      const p = $(panel);
      b.classList.toggle("active", isSelected);
      b.setAttribute("aria-selected", isSelected ? "true" : "false");
      b.setAttribute("tabindex", isSelected ? "0" : "-1");
      p.classList.toggle("hidden", !isSelected);
      if (isSelected && moveFocus) b.focus();
    });
    if (btnId === "tabBtnOverview") {
      requestAnimationFrame(() => drawChart(lastChartHistory));
    }
  }

  TABS.forEach(({ btn }, idx) => {
    const el = $(btn);
    el.addEventListener("click", () => activateTab(btn, false));
    el.addEventListener("keydown", (e) => {
      const isRtl = currentLang === "ar";
      let nextIdx = null;
      if (e.key === "ArrowRight") nextIdx = isRtl ? (idx - 1 + TABS.length) % TABS.length : (idx + 1) % TABS.length;
      else if (e.key === "ArrowLeft") nextIdx = isRtl ? (idx + 1) % TABS.length : (idx - 1 + TABS.length) % TABS.length;
      else if (e.key === "Home") nextIdx = 0;
      else if (e.key === "End") nextIdx = TABS.length - 1;
      if (nextIdx !== null) {
        e.preventDefault();
        activateTab(TABS[nextIdx].btn, true);
      }
    });
  });

  // ---------------- Alerts & CAPTCHA Modal ----------------
  function showCaptchaModal(imgDataUri, errMsg = "") {
    latestCaptchaImg = imgDataUri;
    $("captchaImg").src = imgDataUri;
    $("captchaInput").value = "";
    $("captchaErr").textContent = errMsg ? `❌ ${errMsg}` : "";
    $("captchaModal").classList.remove("hidden");
    setTimeout(() => $("captchaInput").focus(), 60);
  }

  function closeCaptchaModal() {
    $("captchaModal").classList.add("hidden");
  }

  function renderBanner(auth, alerts) {
    const banner = $("alertBanner");
    const msgBox = $("alertMsg");
    const openBtn = $("openCaptchaBannerBtn");
    banner.classList.remove("ok", "err");
    openBtn.classList.add("hidden");

    if (auth && auth.saved_landline && !$("landline").value) {
      $("landline").value = auth.saved_landline;
    }

    if (auth && auth.state === "need_captcha" && auth.captcha_image) {
      latestCaptchaImg = auth.captcha_image;
      banner.classList.remove("hidden");
      msgBox.textContent = auth.message || t("captchaNeededMsg");
      openBtn.classList.remove("hidden");
      return;
    }

    if (auth && (auth.state === "blocked" || auth.state === "bad_creds" || auth.state === "network" || auth.state === "error")) {
      banner.classList.remove("hidden");
      banner.classList.add("err");
      msgBox.textContent = `⚠️ ${auth.message || t("weConnProblem")}`;
      return;
    }

    const list = Array.isArray(alerts) ? alerts : [];
    if (list.length > 0) {
      const hasCritical = list.some((a) => {
        const lvl = String((a && a.level) || "").toLowerCase();
        return lvl === "critical" || lvl === "error" || lvl === "bad" || (a && a.code === "quota_100");
      });
      banner.classList.remove("hidden");
      if (hasCritical) banner.classList.add("err");
      msgBox.innerHTML = list
        .map((a) => {
          if (typeof a === "string") return `<div>🔔 ${esc(a)}</div>`;
          const txt = currentLang === "ar"
            ? (a.message_ar || a.message || a.message_en || "")
            : (a.message_en || a.message || a.message_ar || "");
          const icon = String(a.level || "").toLowerCase() === "critical" ? "🚨" : "🔔";
          return `<div>${icon} ${esc(txt)}</div>`;
        })
        .join("");
      return;
    }

    banner.classList.add("hidden");
    msgBox.textContent = "";
  }

  // ---------------- Quota & Plan Rendering ----------------
  const fmtGbText = (v) => (v == null || Number.isNaN(+v) ? "--" : `${(+v).toFixed(2)} GB`);

  function renderQuota(r) {
    if (!r || typeof r !== "object") return;
    lastQuotaRes = r;
    if (r.demo === true || (r.quota && r.quota.source === "demo")) {
      isDemoMode = true;
      updateDemoBadge();
    }

    const q = r.quota || (typeof r.total === "number" ? r : null);
    const alerts = r.alerts || (q && q.alerts) || [];
    renderBanner(r.auth, alerts);

    const pill = $("statusPill");
    pill.classList.remove("ok", "warn");

    const hasData = Boolean(
      q &&
      r.has_data !== false &&
      (r.has_data === true || r.configured === true || Number(q.total ?? q.total_gb ?? 0) > 0)
    );

    if (!hasData) {
      lastQuota = null;
      $("loginCard").classList.remove("hidden");
      ["quotaCard", "dateCard", "refreshBtn", "logoutBtn"].forEach((id) => $(id).classList.add("hidden"));
      pill.classList.add("warn");
      $("statusText").textContent = t("statusNeedLogin");
      return;
    }

    lastQuota = q;
    $("loginCard").classList.add("hidden");
    ["quotaCard", "dateCard", "refreshBtn", "logoutBtn"].forEach((id) => $(id).classList.remove("hidden"));
    pill.classList.add("ok");

    const hasCookies = Boolean(r.auth && r.auth.has_cookies);
    if (isDemoMode) {
      $("statusText").textContent = t("statusDemo");
    } else if (q.source === "manual") {
      $("statusText").textContent = t("statusManual");
    } else {
      $("statusText").textContent = hasCookies ? t("statusConnectedCookies") : t("statusConnectedApi");
    }

    const total = Number(q.total ?? q.total_gb ?? 0);
    const remain = Number(q.remain ?? q.remain_gb ?? q.remaining_gb ?? 0);
    const used = Number(q.used ?? q.used_gb ?? Math.max(0, total - remain));
    const usedPct = Number(q.used_pct ?? (total > 0 ? (used / total) * 100 : 0));

    $("offerTag").textContent = `${total.toFixed(total % 1 ? 1 : 0)} GB`;
    $("remain").textContent = remain.toFixed(1);
    $("used").textContent = fmtGbText(used);
    $("total").textContent = fmtGbText(total);
    $("pct").textContent = `${usedPct.toFixed(1)}%`;

    const leftFrac = Math.max(0, Math.min(1, remain / Math.max(total, 0.01)));
    const circ = 477.52;
    $("arc").style.strokeDashoffset = String(circ * (1 - leftFrac));
    $("arc").style.stroke = leftFrac > 0.35 ? "var(--ok)" : leftFrac > 0.14 ? "var(--warn)" : "var(--bad)";

    // Synced note
    if (q.synced_at) {
      const prefix = q.source === "manual" ? t("syncedManualPrefix") : t("syncedFromWePrefix");
      const sinceGb = Number(q.since_sync_gb ?? 0);
      const deductTxt = sinceGb >= 0.01 ? ` · ${t("deductedPcSuffix")}${sinceGb.toFixed(2)} GB` : "";
      $("fetchedNote").textContent = `${prefix}${q.synced_at}${deductTxt}`;
    } else {
      $("fetchedNote").textContent = q.fetched_note || "";
    }

    // Multi-bundle list (strictly HTML-escaped via esc())
    const bEl = $("bundlesList");
    const bundles = Array.isArray(q.bundles) ? q.bundles : [];
    if (bundles.length >= 1) {
      bEl.classList.remove("hidden");
      bEl.innerHTML = bundles
        .map((b) => {
          const bName = currentLang === "en" && b.name_en ? b.name_en : (b.name || b.name_en || "Bundle");
          const bRem = Number(b.remain ?? b.remain_gb ?? 0);
          const bTot = Number(b.total ?? b.total_gb ?? 0);
          const icon = b.is_main ? "📦" : "➕";
          return `<div class="bundle-row">
            <span>${icon} ${esc(bName)}</span>
            <b class="ltr-num">${esc(bRem.toFixed(1))} / ${esc(bTot.toFixed(bTot % 1 ? 1 : 0))} GB</b>
          </div>`;
        })
        .join("");
    } else {
      bEl.classList.add("hidden");
      bEl.innerHTML = "";
    }

    // Plan & Renewal details
    $("sessionTag").textContent = isDemoMode
      ? t("sessionDemoTag")
      : hasCookies
        ? t("sessionSavedTag")
        : q.source === "manual"
          ? t("sessionManualTag")
          : t("sessionOfficialTag");

    $("name").textContent = q.name || q.subscriber_name || "—";
    const offerDisplay = currentLang === "en" && q.offer_en ? q.offer_en : (q.offer || q.offer_en || "—");
    $("offerName").textContent = offerDisplay;

    const downPlan = q.plan_down_mbps ?? q.speed_mbps;
    const upPlan = q.plan_up_mbps;
    if (downPlan) {
      $("planSpeedRow").classList.remove("hidden");
      const upPart = upPlan
        ? (currentLang === "ar" ? ` (رفع ${bdi(`${upPlan} Mbps`)})` : ` (${bdi(`${upPlan} Mbps`)} up)`)
        : "";
      $("planSpeed").innerHTML = `${bdi(`${downPlan} Mbps`)}${upPart}`;
    } else {
      $("planSpeedRow").classList.add("hidden");
    }

    const renewedVal = q.renewed || q.renewal_date || "";
    if (renewedVal) {
      $("renewedRow").classList.remove("hidden");
      $("renewed").textContent = renewedVal;
    } else {
      $("renewedRow").classList.add("hidden");
    }

    $("expires").textContent = q.expires || q.expiry_date || "—";

    if (q.days_left != null) {
      $("daysLeft").innerHTML = currentLang === "ar"
        ? `${bdi(q.days_left)} يوم`
        : `${bdi(q.days_left)} days`;
    } else {
      $("daysLeft").textContent = "—";
    }

    const dailyVal = q.daily_allowance ?? q.daily_gb;
    if (dailyVal != null) {
      $("daily").innerHTML = currentLang === "ar"
        ? `${bdi((+dailyVal).toFixed(2))} GB / يوم`
        : `${bdi((+dailyVal).toFixed(2))} GB / day`;
    } else {
      $("daily").textContent = "—";
    }

    const balVal = q.balance ?? q.balance_egp;
    if (balVal != null) {
      $("balanceRow").classList.remove("hidden");
      $("balance").innerHTML = currentLang === "ar"
        ? `${bdi((+balVal).toFixed(2))} ج.م`
        : `${bdi((+balVal).toFixed(2))} EGP`;
    } else {
      $("balanceRow").classList.add("hidden");
    }

    const renVal = q.renewal_egp ?? q.renewal_cost;
    if (renVal != null) {
      $("renewalCostRow").classList.remove("hidden");
      const base = +renVal;
      const withVat = Number(q.renewal_with_vat ?? base * 1.14);
      $("renewalCost").innerHTML = currentLang === "ar"
        ? `${bdi(base.toFixed(2))} ج.م (${bdi(withVat.toFixed(2))} ج.م شامل الضريبة)`
        : `${bdi(base.toFixed(2))} EGP (${bdi(withVat.toFixed(2))} EGP incl. 14% VAT)`;
    } else {
      $("renewalCostRow").classList.add("hidden");
    }
  }

  async function loadQuota() {
    try {
      const r = await apiGet("/api/quota");
      renderQuota(r);
    } catch {
      /* transient poll failure */
    }
  }

  // ---------------- Live Speed Sparkline & Today/7-Day Usage ----------------
  function drawChart(hist) {
    const c = $("chart");
    if (!c) return;
    const box = c.parentElement;
    const rect = box ? box.getBoundingClientRect() : c.getBoundingClientRect();
    const W = Math.max(180, Math.floor(rect.width || c.clientWidth || 480));
    const H = Math.max(90, Math.floor(rect.height || c.clientHeight || 118));
    const dpr = window.devicePixelRatio || 1;

    if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) {
      c.width = Math.round(W * dpr);
      c.height = Math.round(H * dpr);
    }
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);

    const isLight = currentTheme === "light";
    ctx.strokeStyle = isLight ? "rgba(109, 40, 217, 0.10)" : "rgba(255, 255, 255, 0.07)";
    ctx.lineWidth = 1;
    for (let g = 1; g <= 3; g++) {
      const y = (H / 4) * g;
      ctx.beginPath();
      ctx.moveTo(0, y);
      ctx.lineTo(W, y);
      ctx.stroke();
    }

    if (!hist || !hist.length) return;
    const max = Math.max(2, ...hist.map((h) => Math.max(h[0], h[1]))) * 1.15;
    const series = isLight
      ? [
          { idx: 0, stroke: "#6d28d9", fill: "rgba(109, 40, 217, 0.16)" },
          { idx: 1, stroke: "#16a34a", fill: "rgba(22, 163, 74, 0.12)" },
        ]
      : [
          { idx: 0, stroke: "#a78bfa", fill: "rgba(167, 139, 250, 0.24)" },
          { idx: 1, stroke: "#22c55e", fill: "rgba(34, 197, 94, 0.14)" },
        ];

    const slots = Math.max(59, hist.length - 1);
    series.forEach(({ idx, stroke, fill }) => {
      ctx.beginPath();
      let firstX = W;
      hist.forEach((h, k) => {
        const x = W - (hist.length - 1 - k) * (W / slots);
        const y = H - (h[idx] / max) * (H - 14) - 4;
        if (k === 0) {
          firstX = x;
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
      });
      ctx.strokeStyle = stroke;
      ctx.lineWidth = 2.2;
      ctx.stroke();
      ctx.lineTo(W, H);
      ctx.lineTo(firstX, H);
      ctx.closePath();
      ctx.fillStyle = fill;
      ctx.fill();
    });
  }

  function renderSpeed(s) {
    if (!s || typeof s !== "object") return;
    lastSpeedRes = s;
    if (s.demo === true) {
      isDemoMode = true;
      updateDemoBadge();
    }

    const downMbps = Number(s.down_mbps ?? 0);
    const upMbps = Number(s.up_mbps ?? 0);
    sessionPeakDown = Math.max(sessionPeakDown, downMbps, Number(s.peak_down_mbps ?? 0));

    const downMbs = s.down_mbs != null
      ? Number(s.down_mbs)
      : (s.down_kbs != null ? Number(s.down_kbs) / 1000 : downMbps / 8);
    const upMbs = s.up_mbs != null
      ? Number(s.up_mbs)
      : (s.up_kbs != null ? Number(s.up_kbs) / 1000 : upMbps / 8);

    const rawAdapter = s.adapter || "";
    $("adapterTag").textContent = (!rawAdapter || rawAdapter === "الشبكة" || rawAdapter === "Network")
      ? t("defaultAdapter")
      : rawAdapter;
    $("down").textContent = downMbps.toFixed(1);
    $("up").textContent = upMbps.toFixed(1);
    $("downSub").textContent = `Mbps · ${downMbs.toFixed(2)} MB/s`;
    $("upSub").textContent = `Mbps · ${upMbs.toFixed(2)} MB/s`;
    $("peak").textContent = sessionPeakDown.toFixed(1);

    if (s.session_down_mb != null && s.session_up_mb != null) {
      const upMin = Number(s.uptime_min ?? 0);
      $("session").innerHTML = currentLang === "ar"
        ? `${bdi(`↓ ${s.session_down_mb} MB · ↑ ${s.session_up_mb} MB`)} · ${bdi(upMin)} د`
        : `${bdi(`↓ ${s.session_down_mb} MB · ↑ ${s.session_up_mb} MB`)} · ${bdi(upMin)} min`;
    } else {
      const pcGbNow = Number(s.today_pc_gb ?? (s.today && s.today.pc_gb) ?? 0);
      $("session").textContent = `${pcGbNow.toFixed(2)} GB`;
    }

    const rawHist = Array.isArray(s.history) ? s.history : [];
    lastChartHistory = rawHist.map((item) =>
      Array.isArray(item)
        ? [Number(item[0] || 0), Number(item[1] || 0)]
        : [Number(item.down_mbps ?? item.down ?? 0), Number(item.up_mbps ?? item.up ?? 0)]
    );
    drawChart(lastChartHistory);

    // ETA runway
    const recent = lastChartHistory.slice(-30);
    const avgMbps = recent.reduce((acc, h) => acc + h[0] + h[1], 0) / Math.max(recent.length, 1);
    const remainGb = lastQuota ? Number(lastQuota.remain ?? lastQuota.remain_gb ?? 0) : 0;
    if (lastQuota && avgMbps > 0.08 && remainGb > 0) {
      const hours = (remainGb * 8000) / avgMbps / 3600;
      if (hours > 48) {
        $("eta").innerHTML = currentLang === "ar"
          ? `${bdi((hours / 24).toFixed(1))} يوم`
          : `${bdi((hours / 24).toFixed(1))} days`;
      } else {
        $("eta").innerHTML = currentLang === "ar"
          ? `${bdi(hours.toFixed(1))} ساعة`
          : `${bdi(hours.toFixed(1))} hrs`;
      }
    } else {
      $("eta").textContent = t("lowUsageEta");
    }

    // Today & 7-Day history normalization
    const td = s.today || {};
    const todayDate = td.date || s.date || new Date().toISOString().slice(0, 10);
    const pcGb = Number(s.today_pc_gb ?? td.pc_gb ?? 0);
    const lineGb = s.today_line_gb !== undefined ? s.today_line_gb : (td.line_gb !== undefined ? td.line_gb : null);
    const lineSince = td.line_since || s.line_since || "00:00";

    $("todayDate").textContent = todayDate;
    $("lineToday").textContent = lineGb != null ? `${(+lineGb).toFixed(2)} GB` : "--";
    if (lineGb == null) {
      $("lineSince").textContent = t("afterLoginHint");
    } else if (lineSince === "00:00") {
      $("lineSince").textContent = t("sinceMidnight");
    } else {
      $("lineSince").innerHTML = `${esc(t("sinceTimePrefix"))}${bdi(lineSince)}`;
    }

    $("pcToday").textContent = `${pcGb.toFixed(2)} GB`;
    if (td.pc_down_gb != null && td.pc_up_gb != null) {
      $("pcSplit").textContent = `↓ ${(+td.pc_down_gb).toFixed(2)} · ↑ ${(+td.pc_up_gb).toFixed(2)} GB`;
    } else {
      $("pcSplit").textContent = `↓ ${(downMbps).toFixed(1)} · ↑ ${(upMbps).toFixed(1)} Mbps`;
    }

    const allow = lastQuota ? Number(lastQuota.daily_allowance ?? lastQuota.daily_gb ?? 0) : 0;
    const effectiveToday = lineGb != null ? Math.max(+lineGb, pcGb) : pcGb;
    if (allow > 0) {
      const p = (effectiveToday / allow) * 100;
      $("todayPct").textContent = `${p.toFixed(0)}%`;
      $("todayAllow").innerHTML = currentLang === "ar"
        ? `${bdi(effectiveToday.toFixed(2))} من ${bdi(allow.toFixed(2))} GB`
        : `${bdi(effectiveToday.toFixed(2))} of ${bdi(allow.toFixed(2))} GB`;
      $("todayBar").style.width = `${Math.min(p, 100)}%`;
      $("todayBar").style.background = p < 75 ? "var(--ok)" : p < 100 ? "var(--warn)" : "var(--bad)";
    } else {
      $("todayPct").textContent = "--";
      $("todayAllow").textContent = t("calcAfterSync");
      $("todayBar").style.width = "0%";
    }

    const rawDays = Array.isArray(s.days)
      ? s.days
      : (Array.isArray(td.history) ? td.history : []);
    const daysList = [...rawDays].sort((a, b) =>
      String(b.date || "").localeCompare(String(a.date || ""))
    );

    const maxDay = Math.max(
      0.5,
      ...daysList.map((h) => Math.max(Number(h.line_gb || 0), Number(h.pc_gb || 0)))
    );

    $("daysGrid").innerHTML = daysList
      .map((h) => {
        const lGb = h.line_gb != null ? Number(h.line_gb) : null;
        const pGb = Number(h.pc_gb ?? 0);
        const val = Math.max(lGb || 0, pGb);
        const pct = Math.min(100, (val / maxDay) * 100).toFixed(0);
        const isToday = h.date === todayDate;
        const lbl = isToday ? t("todayLabel") : (h.date || h.label || "");
        const lineTxt = lGb != null ? `🌐 ${lGb.toFixed(2)} GB` : "🌐 —";
        return `<div class="hist-item">
          <span>${esc(lbl)}</span>
          <div class="hist-bar-bg"><div class="hist-bar" style="width:${esc(pct)}%"></div></div>
          <b class="ltr-num">${esc(lineTxt)} · 💻 ${esc(pGb.toFixed(2))} GB</b>
        </div>`;
      })
      .join("");
  }

  async function loadSpeed() {
    try {
      const s = await apiGet("/api/speed");
      renderSpeed(s);
    } catch {
      /* transient poll failure */
    }
  }

  // ---------------- Usage Export (CSV / JSON) ----------------
  async function downloadUsageExport(format) {
    try {
      const res = await fetch(`/api/export/usage?format=${encodeURIComponent(format)}`, { cache: "no-store" });
      if (!res.ok) return;
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      const stamp = new Date().toISOString().slice(0, 10);
      a.href = url;
      a.download = `we-usage-${stamp}.${format === "json" ? "json" : "csv"}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch {
      window.open(`/api/export/usage?format=${encodeURIComponent(format)}`, "_blank", "noopener");
    }
  }

  $("exportCsvBtn").addEventListener("click", () => downloadUsageExport("csv"));
  $("exportCsvSettingsBtn").addEventListener("click", () => downloadUsageExport("csv"));
  $("exportJsonBtn").addEventListener("click", () => downloadUsageExport("json"));

  // ---------------- Settings & Alerts ----------------
  function syncSettingsControls(st) {
    if (!st || typeof st !== "object") return;
    lastSettings = { ...lastSettings, ...st };

    $("optTray").checked = Boolean(lastSettings.minimize_to_tray);
    $("optAutostart").checked = Boolean(lastSettings.autostart);
    $("optAutoRefresh").checked = Boolean(lastSettings.auto_refresh_enabled);
    if (lastSettings.auto_refresh_minutes != null) {
      $("optRefreshMins").value = String(lastSettings.auto_refresh_minutes);
    }

    const thresholds = Array.isArray(lastSettings.alert_thresholds)
      ? lastSettings.alert_thresholds.map(Number)
      : [80, 90, 100];
    $("optAlert80").checked = thresholds.includes(80);
    $("optAlert90").checked = thresholds.includes(90);
    $("optAlert100").checked = thresholds.includes(100);
    $("optDailyBudget").checked = lastSettings.daily_budget_alert !== false;

    if (!userChangedPrefs) {
      let changed = false;
      if ((st.lang === "ar" || st.lang === "en") && st.lang !== currentLang) {
        currentLang = st.lang;
        changed = true;
      }
      if ((st.theme === "dark" || st.theme === "light") && st.theme !== currentTheme) {
        currentTheme = st.theme;
        changed = true;
      }
      if (changed) applyLangAndTheme();
    }
  }

  async function loadSettings() {
    try {
      const st = await apiGet("/api/settings");
      syncSettingsControls(st);
    } catch {
      /* ignore */
    }
  }

  let savedFeedbackTimer = null;
  async function saveSetting(patch) {
    try {
      const st = await apiPost("/api/settings", patch);
      if (st && typeof st === "object" && !st.error) {
        syncSettingsControls(st);
      }
      const badge = $("settingsSavedStatus");
      if (badge) {
        badge.textContent = t("settingsSaved");
        clearTimeout(savedFeedbackTimer);
        savedFeedbackTimer = setTimeout(() => {
          badge.textContent = "";
        }, 2000);
      }
      loadQuota();
    } catch {
      /* ignore */
    }
  }

  function collectAlertThresholds() {
    const out = [];
    if ($("optAlert80").checked) out.push(80);
    if ($("optAlert90").checked) out.push(90);
    if ($("optAlert100").checked) out.push(100);
    return out;
  }

  $("optTray").addEventListener("change", (e) => saveSetting({ minimize_to_tray: e.target.checked }));
  $("optAutostart").addEventListener("change", (e) => saveSetting({ autostart: e.target.checked }));
  $("optAutoRefresh").addEventListener("change", (e) => saveSetting({ auto_refresh_enabled: e.target.checked }));
  $("optRefreshMins").addEventListener("change", (e) => {
    const mins = Math.max(3, Math.min(120, parseInt(e.target.value || "8", 10) || 8));
    e.target.value = String(mins);
    saveSetting({ auto_refresh_minutes: mins });
  });
  ["optAlert80", "optAlert90", "optAlert100"].forEach((id) => {
    $(id).addEventListener("change", () => saveSetting({ alert_thresholds: collectAlertThresholds() }));
  });
  $("optDailyBudget").addEventListener("change", (e) => saveSetting({ daily_budget_alert: e.target.checked }));

  $("langToggleBtn").addEventListener("click", () => {
    userChangedPrefs = true;
    currentLang = currentLang === "ar" ? "en" : "ar";
    safeStorageSet("we_monitor_lang", currentLang);
    applyLangAndTheme();
    saveSetting({ lang: currentLang, theme: currentTheme });
  });

  $("themeToggleBtn").addEventListener("click", () => {
    userChangedPrefs = true;
    currentTheme = currentTheme === "dark" ? "light" : "dark";
    safeStorageSet("we_monitor_theme", currentTheme);
    applyLangAndTheme();
    saveSetting({ lang: currentLang, theme: currentTheme });
  });

  // ---------------- WE Auth, Manual Quota & App Controls ----------------
  $("loginForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("loginBtn").disabled = true;
    $("loginErr").textContent = t("connectingWe");
    try {
      const r = await apiPost("/api/login", {
        landline: $("landline").value,
        password: $("password").value,
      });
      if (r.ok) {
        $("loginErr").textContent = "";
        $("password").value = "";
        await loadQuota();
      } else if (r.need_captcha && r.captcha_image) {
        $("loginErr").textContent = "";
        showCaptchaModal(r.captcha_image);
      } else {
        $("loginErr").textContent = `❌ ${r.error || t("loginFailed")}`;
      }
    } catch (err) {
      $("loginErr").textContent = `❌ ${t("connErrorPrefix")}${err}`;
    }
    $("loginBtn").disabled = false;
  });

  $("captchaForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("captchaSubmitBtn").disabled = true;
    $("captchaErr").textContent = t("verifyingCaptcha");
    try {
      const r = await apiPost("/api/captcha", { code: $("captchaInput").value });
      if (r.ok) {
        closeCaptchaModal();
        $("password").value = "";
        await loadQuota();
      } else if (r.need_captcha && r.captcha_image) {
        showCaptchaModal(r.captcha_image, r.error || t("wrongCaptcha"));
      } else {
        $("captchaErr").textContent = `❌ ${r.error || t("verifyFailed")}`;
      }
    } catch (err) {
      $("captchaErr").textContent = `❌ ${err}`;
    }
    $("captchaSubmitBtn").disabled = false;
  });

  $("captchaReloadBtn").addEventListener("click", async () => {
    $("captchaReloadBtn").disabled = true;
    try {
      const r = await apiPost("/api/captcha_reload", {});
      if (r.ok) {
        closeCaptchaModal();
        await loadQuota();
      } else if (r.captcha_image) {
        showCaptchaModal(r.captcha_image);
      } else if (r.error) {
        $("captchaErr").textContent = `❌ ${r.error}`;
      }
    } catch {
      /* ignore */
    }
    $("captchaReloadBtn").disabled = false;
  });

  $("captchaCancelBtn").addEventListener("click", closeCaptchaModal);
  $("openCaptchaBannerBtn").addEventListener("click", () => {
    if (latestCaptchaImg) showCaptchaModal(latestCaptchaImg);
  });

  $("refreshBtn").addEventListener("click", async () => {
    $("refreshBtn").disabled = true;
    $("refreshBtnLabel").textContent = t("refreshingQuota");
    try {
      const r = await apiPost("/api/refresh", {});
      if (r.need_captcha && r.captcha_image) showCaptchaModal(r.captcha_image);
      await loadQuota();
    } catch {
      /* ignore */
    }
    $("refreshBtnLabel").textContent = t("refreshQuota");
    $("refreshBtn").disabled = false;
  });

  $("logoutBtn").addEventListener("click", async () => {
    if (!window.confirm(t("confirmWeLogout"))) return;
    await apiPost("/api/logout", {});
    await loadQuota();
  });

  $("eyeBtn").addEventListener("click", () => {
    const p = $("password");
    p.type = p.type === "password" ? "text" : "password";
  });

  function openManualModal() {
    $("manualErr").textContent = "";
    if (lastQuota) {
      $("mTotal").value = lastQuota.total ?? lastQuota.total_gb ?? "";
      $("mRemain").value = lastQuota.remain ?? lastQuota.remain_gb ?? "";
      $("mExpires").value = lastQuota.expires ?? "";
    }
    $("manualModal").classList.remove("hidden");
    setTimeout(() => $("mTotal").focus(), 50);
  }

  function closeManualModal() {
    $("manualModal").classList.add("hidden");
  }

  $("manualBtn").addEventListener("click", openManualModal);
  $("loginManualBtn").addEventListener("click", openManualModal);
  $("manualCancelBtn").addEventListener("click", closeManualModal);
  $("manualModal").addEventListener("click", (e) => {
    if (e.target === $("manualModal")) closeManualModal();
  });

  $("manualForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    $("manualSaveBtn").disabled = true;
    try {
      const r = await apiPost("/api/manual", {
        total: $("mTotal").value,
        remain: $("mRemain").value,
        expires: $("mExpires").value,
      });
      if (!r.ok) {
        $("manualErr").textContent = `❌ ${r.error || t("actionFailed")}`;
      } else {
        closeManualModal();
        renderQuota(r);
        await loadQuota();
      }
    } catch (err) {
      $("manualErr").textContent = `❌ ${err}`;
    }
    $("manualSaveBtn").disabled = false;
  });

  $("hideBtn").addEventListener("click", () => apiPost("/api/hide", {}));
  $("quitBtn").addEventListener("click", () => {
    if (window.confirm(t("confirmQuitApp"))) {
      apiPost("/api/quit", {});
    }
  });

  // ---------------- Huawei Router, Band Caps, Device QoS & Nicknames ----------------
  const BAND_SPEED_PRESETS = [0, 2, 4, 5, 8, 12, 15];
  const DEV_SPEED_PRESETS = [0, 1, 2, 3, 4, 5, 8, 10, 12, 15];

  function openRouterModal() {
    $("routerModalErr").textContent = "";
    $("routerModalTitle").textContent = routerConfigured ? t("routerModalSettingsTitle") : t("routerModalConnectTitle");
    $("rUrl").value = routerUrl || "https://192.168.1.1";
    $("rUser").value = routerUser || "admin";
    $("rPass").value = "";
    $("rPass").required = !routerConfigured;
    $("rPass").placeholder = routerConfigured ? t("routerPassSavedPlaceholder") : t("routerPassPlaceholder");
    $("rPassHint").textContent = routerConfigured ? t("routerPassKeepHint") : "";
    $("routerSavedBadge").classList.toggle("hidden", !routerConfigured);
    $("routerSaveBtn").textContent = routerConfigured ? t("reconnectSaveBtn") : t("saveAndConnectBtn");
    $("routerDisconnectBtn").classList.toggle("hidden", !routerConfigured);
    $("routerModal").classList.remove("hidden");
    setTimeout(() => (routerConfigured ? $("routerSaveBtn") : $("rPass")).focus(), 50);
  }

  function closeRouterModal() {
    $("routerModal").classList.add("hidden");
  }

  function openNicknameModal(mac, origName, currentNick) {
    activeNicknameMac = mac;
    $("nickMac").textContent = mac;
    $("nickOriginal").textContent = origName || mac;
    $("nickInput").value = currentNick || "";
    $("nicknameErr").textContent = "";
    $("nicknameModal").classList.remove("hidden");
    setTimeout(() => $("nickInput").focus(), 50);
  }

  function closeNicknameModal() {
    $("nicknameModal").classList.add("hidden");
  }

  function renderBandPills(containerId, band, currentCap) {
    const cap = Number(currentCap || 0);
    $(containerId).innerHTML = BAND_SPEED_PRESETS.map((v) => {
      const isAct = (v === 0 && cap <= 0) || (v > 0 && cap > 0 && Math.abs(cap - v) < 0.26);
      const lbl = v === 0 ? esc(t("unlimitedSpeed")) : `${bdi(v)} Mbps`;
      return `<button type="button" class="sp-pill ${isAct ? "active" : ""}" data-action="band-speed" data-band="${esc(band)}" data-mbps="${esc(v)}">${lbl}</button>`;
    }).join("");
  }

  function renderDslPills(dsl) {
    const el = $("dslPills");
    if (!dsl || (!dsl.down_mbps && !dsl.status)) {
      el.classList.add("hidden");
      el.innerHTML = "";
      return;
    }
    const pills = [];
    if (dsl.down_mbps != null) {
      pills.push(`⚡ DSL ↓ ${bdi(dsl.down_mbps)} / ↑ ${bdi(dsl.up_mbps ?? "--")} Mbps`);
    }
    if (dsl.max_down_mbps != null) {
      const lbl = currentLang === "ar" ? "أقصى خط" : "Max Line";
      pills.push(`📈 ${esc(lbl)}: ${bdi(dsl.max_down_mbps)} Mbps`);
    }
    const snr = dsl.snr_down ?? dsl.snr_db ?? dsl.snr;
    if (snr != null) {
      pills.push(`📶 SNR: ${bdi(`${snr} dB`)}`);
    }
    const att = dsl.atten_down ?? dsl.attenuation_db ?? dsl.attenuation;
    if (att != null) {
      const lbl = currentLang === "ar" ? "التشويش" : "Atten";
      pills.push(`🎚️ ${esc(lbl)}: ${bdi(`${att} dB`)}`);
    }
    const mod = dsl.modulation || dsl.mode;
    if (mod) {
      pills.push(`🛰️ ${esc(mod)}`);
    }
    if (!pills.length) {
      el.classList.add("hidden");
      return;
    }
    el.classList.remove("hidden");
    el.innerHTML = pills.map((html) => `<span class="tag">${html}</span>`).join("");
  }

  function renderRouter(res) {
    if (!res || typeof res !== "object") return;
    lastRouterRes = res;
    $("routerLoading").classList.add("hidden");

    const d = res.data && typeof res.data === "object" ? res.data : res;
    const isConf = typeof res.configured === "boolean"
      ? res.configured
      : Boolean(
          d &&
          ((d.bands && Object.keys(d.bands).length > 0) ||
            (Array.isArray(d.devices) && d.devices.length > 0))
        );

    if (!isConf) {
      routerConfigured = false;
      routerData = null;
      $("routerUnconfigured").classList.remove("hidden");
      $("routerBody").classList.add("hidden");
      $("routerRefreshBtn").classList.add("hidden");
      $("routerDisconnectSettingsBtn").classList.add("hidden");
      $("tabRouterBadge").classList.add("hidden");
      $("dslPills").classList.add("hidden");
      $("routerCfgLabel").textContent = t("connectRouterBtn");
      return;
    }

    routerConfigured = true;
    if (res.url || d.url) routerUrl = res.url || d.url;
    if (res.username || d.username) routerUser = res.username || d.username;

    $("routerUnconfigured").classList.add("hidden");
    $("routerBody").classList.remove("hidden");
    $("routerRefreshBtn").classList.remove("hidden");
    $("routerDisconnectSettingsBtn").classList.remove("hidden");
    $("routerCfgLabel").textContent = t("routerSettingsBtn");
    $("routerErr").textContent = res.error ? `⚠️ ${res.error}` : "";

    if (!d || (!d.bands && !d.devices)) return;
    routerData = d;

    if (d.model) {
      $("routerModelLine").textContent = `${d.model} · ${routerUrl}`;
    }

    renderDslPills(d.dsl);

    const devs = Array.isArray(d.devices) ? d.devices : [];
    const bands = d.bands || {};
    const b24 = bands["2.4G"] || {};
    const b5 = bands["5G"] || {};

    const renderSingleBand = (prefix, bandKey, bObj) => {
      const ssid = bObj.ssid || bandKey;
      const downGb = Number(bObj.down_gb ?? bObj.rx_gb ?? 0);
      const upGb = Number(bObj.up_gb ?? bObj.tx_gb ?? 0);
      const totGb = Number(bObj.total_gb ?? downGb + upGb);
      const cap = Number(bObj.cap_mbps ?? bObj.speed_cap_mbps ?? bObj.speed_limit_mbps ?? 0);
      const onlineHere = bObj.online_count != null
        ? Number(bObj.online_count)
        : devs.filter((x) => x.online && x.band === bandKey).length;

      $(`${prefix}Ssid`).textContent = ssid;
      $(`${prefix}Online`).innerHTML = currentLang === "ar"
        ? `🟢 ${bdi(onlineHere)} متصل`
        : `🟢 ${bdi(onlineHere)} online`;
      $(`${prefix}Cap`).innerHTML = cap > 0
        ? (currentLang === "ar" ? `الحد: ${bdi(`${cap} Mbps`)}` : `Cap: ${bdi(`${cap} Mbps`)}`)
        : esc(t("unlimitedSpeed"));
      $(`${prefix}Usage`).innerHTML = currentLang === "ar"
        ? `الإجمالي ${bdi(`${totGb.toFixed(2)} GB`)} · ↓ ${bdi(`${downGb.toFixed(2)} GB`)} · ↑ ${bdi(`${upGb.toFixed(2)} GB`)}`
        : `Total ${bdi(`${totGb.toFixed(2)} GB`)} · ↓ ${bdi(`${downGb.toFixed(2)} GB`)} · ↑ ${bdi(`${upGb.toFixed(2)} GB`)}`;

      renderBandPills(`${prefix}Pills`, bandKey, cap);
    };

    renderSingleBand("b24", "2.4G", b24);
    renderSingleBand("b5", "5G", b5);

    const onlineCount = d.online_count != null ? Number(d.online_count) : devs.filter((x) => x.online).length;
    const totalCount = d.total_count != null ? Number(d.total_count) : devs.length;

    $("onlineCnt").textContent = String(onlineCount);
    $("totalCnt").textContent = String(totalCount);
    $("tabRouterBadge").textContent = String(onlineCount);
    $("tabRouterBadge").classList.remove("hidden");
    $("routerUpdated").textContent = d.updated_at ? `${t("lastUpdatedPrefix")}${d.updated_at}` : "";

    renderDeviceList();
  }

  function renderDeviceList() {
    if (!routerData) return;
    const allDevs = Array.isArray(routerData.devices) ? routerData.devices : [];
    const q = deviceSearchQuery.trim().toLowerCase();

    const filtered = allDevs.filter((dev) => {
      const keepStatus = showOfflineDevs || dev.online || dev.blocked || Number(dev.speed_limit_mbps || 0) > 0;
      if (!keepStatus) return false;
      if (!q) return true;
      const hay = [
        dev.display_name,
        dev.nickname,
        dev.hostname,
        dev.name,
        dev.ip,
        dev.mac,
        dev.band,
      ]
        .filter(Boolean)
        .join(" ")
        .toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      $("devList").innerHTML = `<div class="empty-box">${esc(t("noDevicesMatch"))}</div>`;
      return;
    }

    $("devList").innerHTML = filtered
      .map((dev) => {
        const mac = String(dev.mac || "").toUpperCase();
        const nickname = String(dev.nickname || "").trim();
        const hostname = String(dev.hostname || dev.name || "").trim();
        const displayName = String(dev.display_name || nickname || hostname || mac).trim();
        const showOrig = Boolean(nickname && hostname && nickname !== hostname);

        const dotCls = dev.blocked ? "blk" : dev.online ? "on" : "";
        const band = String(dev.band || "LAN");
        const bandCls = band === "5G" ? "g5" : band === "LAN" ? "lan" : "";
        const curLimit = Number(dev.speed_limit_mbps || 0);

        const optValues = [...DEV_SPEED_PRESETS];
        if (curLimit > 0 && !optValues.some((v) => Math.abs(v - curLimit) < 0.25)) {
          optValues.push(curLimit);
          optValues.sort((a, b) => a - b);
        }

        const selHtml = optValues
          .map((v) => {
            const selected =
              (v === 0 && curLimit <= 0) || (v > 0 && curLimit > 0 && Math.abs(curLimit - v) < 0.25)
                ? "selected"
                : "";
            const txt = v === 0 ? t("networkSpeedOpt") : `${t("limitOptPrefix")}${v} Mbps`;
            return `<option value="${esc(v)}" ${selected}>${esc(txt)}</option>`;
          })
          .join("");

        const statusPart = dev.online
          ? (dev.online_time ? `⏱ ${esc(dev.online_time)}` : esc(t("onlineText")))
          : esc(t("offlineText"));
        const sigPart = dev.rssi != null ? ` · 📶 ${esc(dev.rssi)} dBm` : "";
        const ipPart = dev.ip ? `${esc(dev.ip)} · ` : "";

        const blockAction = dev.blocked ? "unblock" : "block";
        const blockBtnCls = dev.blocked ? "btn-primary btn-sm" : "btn-danger btn-sm";
        const blockBtnLbl = dev.blocked ? t("unblockBtn") : t("blockBtn");

        return `<div class="dev-row ${dev.blocked ? "blocked" : ""}">
          <div class="dev-info">
            <span class="dev-dot ${dotCls}" aria-hidden="true"></span>
            <div class="dev-body">
              <div class="dev-title-line">
                <span class="dev-name">${esc(displayName)}</span>
                ${showOrig ? `<span class="dev-orig">(${esc(hostname)})</span>` : ""}
                <button type="button" class="btn-ghost btn-icon" data-action="edit-nick" data-mac="${esc(mac)}" data-orig="${esc(hostname || displayName)}" data-nick="${esc(nickname)}" title="${esc(t("editNicknameTip"))}" aria-label="${esc(t("editNicknameTip"))}">✏️</button>
                <span class="badge-band ${bandCls}">${esc(band)}</span>
                ${dev.blocked ? `<span class="badge-blocked">${esc(t("blockedBadge"))}</span>` : ""}
              </div>
              <div class="dev-meta ltr-num">${ipPart}${esc(mac)} · ${statusPart}${sigPart}</div>
            </div>
          </div>
          <div class="dev-controls">
            <select class="dev-select" data-action="dev-speed" data-mac="${esc(mac)}" title="${esc(t("devSpeedTip"))}">${selHtml}</select>
            <button type="button" class="${blockBtnCls}" data-action="${blockAction}" data-mac="${esc(mac)}" data-name="${esc(displayName)}">${esc(blockBtnLbl)}</button>
          </div>
        </div>`;
      })
      .join("");
  }

  // Event delegation for Band Pills & Device List (Zero inline onclicks!)
  ["b24Pills", "b5Pills"].forEach((id) => {
    $(id).addEventListener("click", async (e) => {
      const btn = e.target.closest('button[data-action="band-speed"]');
      if (!btn) return;
      const band = btn.getAttribute("data-band") || "";
      const mbps = Number(btn.getAttribute("data-mbps") || 0);
      $("routerErr").textContent = t("settingBandSpeed");
      try {
        const r = await apiPost("/api/router/band_speed", { band, mbps });
        if (r && r.ok === false) $("routerErr").textContent = `❌ ${r.error || t("actionFailed")}`;
        else renderRouter(r);
      } catch (err) {
        $("routerErr").textContent = `❌ ${err}`;
      }
    });
  });

  $("devList").addEventListener("click", async (e) => {
    const btn = e.target.closest("button[data-action]");
    if (!btn) return;
    const action = btn.getAttribute("data-action");
    const mac = btn.getAttribute("data-mac") || "";

    if (action === "edit-nick") {
      openNicknameModal(
        mac,
        btn.getAttribute("data-orig") || mac,
        btn.getAttribute("data-nick") || ""
      );
      return;
    }

    if (action === "block" || action === "unblock") {
      const block = action === "block";
      const name = btn.getAttribute("data-name") || mac;
      if (block && !window.confirm(`${t("confirmBlockDevice")}\n(${name})`)) return;
      $("routerErr").textContent = t("applyingBlock");
      btn.disabled = true;
      try {
        const r = await apiPost("/api/router/device_block", { mac, name, block });
        if (r && r.ok === false) $("routerErr").textContent = `❌ ${r.error || t("actionFailed")}`;
        else renderRouter(r);
      } catch (err) {
        $("routerErr").textContent = `❌ ${err}`;
      }
      btn.disabled = false;
    }
  });

  $("devList").addEventListener("change", async (e) => {
    const sel = e.target.closest('select[data-action="dev-speed"]');
    if (!sel) return;
    const mac = sel.getAttribute("data-mac") || "";
    const mbps = Number(sel.value || 0);
    $("routerErr").textContent = t("settingDevSpeed");
    sel.disabled = true;
    try {
      const r = await apiPost("/api/router/device_speed", { mac, mbps });
      if (r && r.ok === false) $("routerErr").textContent = `❌ ${r.error || t("actionFailed")}`;
      else renderRouter(r);
    } catch (err) {
      $("routerErr").textContent = `❌ ${err}`;
    }
    sel.disabled = false;
  });

  $("devSearch").addEventListener("input", (e) => {
    deviceSearchQuery = e.target.value || "";
    renderDeviceList();
  });

  $("filterOnlineBtn").addEventListener("click", () => {
    showOfflineDevs = false;
    $("filterOnlineBtn").classList.add("active");
    $("filterAllBtn").classList.remove("active");
    renderDeviceList();
  });

  $("filterAllBtn").addEventListener("click", () => {
    showOfflineDevs = true;
    $("filterAllBtn").classList.add("active");
    $("filterOnlineBtn").classList.remove("active");
    renderDeviceList();
  });

  async function submitNickname(nicknameValue) {
    $("nicknameSaveBtn").disabled = true;
    $("nicknameErr").textContent = t("savingNickname");
    try {
      const r = await apiPost("/api/router/device_nickname", {
        mac: activeNicknameMac,
        nickname: nicknameValue.trim(),
      });
      if (r && r.ok === false) {
        $("nicknameErr").textContent = `❌ ${r.error || t("actionFailed")}`;
      } else {
        closeNicknameModal();
        if (r && (r.devices || r.data)) renderRouter(r);
        else await loadRouter(false);
      }
    } catch (err) {
      $("nicknameErr").textContent = `❌ ${err}`;
    }
    $("nicknameSaveBtn").disabled = false;
  }

  $("nicknameForm").addEventListener("submit", (e) => {
    e.preventDefault();
    submitNickname($("nickInput").value || "");
  });
  $("nicknameClearBtn").addEventListener("click", () => submitNickname(""));
  $("nicknameCancelBtn").addEventListener("click", closeNicknameModal);
  $("nicknameModal").addEventListener("click", (e) => {
    if (e.target === $("nicknameModal")) closeNicknameModal();
  });

  async function loadRouter(force = false) {
    try {
      const r = await apiGet(`/api/router${force ? "?force=1" : ""}`);
      renderRouter(r);
    } catch {
      $("routerLoading").classList.add("hidden");
    }
  }

  async function initRouter() {
    try {
      const st = await apiGet("/api/router/status");
      if (st && st.configured) {
        routerConfigured = true;
        if (st.url) routerUrl = st.url;
        if (st.username) routerUser = st.username;
        $("routerCfgLabel").textContent = t("routerSettingsBtn");
        $("routerUnconfigured").classList.add("hidden");
        $("routerLoading").textContent = t("routerAutoConnecting");
        $("routerLoading").classList.remove("hidden");
      }
    } catch {
      /* ignore */
    }
    await loadRouter(false);
  }

  $("routerCfgBtn").addEventListener("click", openRouterModal);
  $("routerSetupBtn").addEventListener("click", openRouterModal);
  $("routerCancelBtn").addEventListener("click", closeRouterModal);
  $("routerModal").addEventListener("click", (e) => {
    if (e.target === $("routerModal")) closeRouterModal();
  });

  $("routerRefreshBtn").addEventListener("click", async () => {
    $("routerRefreshBtn").disabled = true;
    await loadRouter(true);
    $("routerRefreshBtn").disabled = false;
  });

  $("routerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pwd = $("rPass").value;
    if (!routerConfigured && !pwd) {
      $("routerModalErr").textContent = `❌ ${t("enterRouterPassErr")}`;
      $("rPass").focus();
      return;
    }
    $("routerSaveBtn").disabled = true;
    $("routerModalErr").textContent = t("connectingRouter");
    try {
      const r = await apiPost("/api/router/login", {
        url: $("rUrl").value,
        username: $("rUser").value,
        password: pwd,
      });
      if (r && r.ok === false) {
        $("routerModalErr").textContent = `❌ ${r.error || t("loginFailed")}`;
      } else {
        closeRouterModal();
        renderRouter(r);
        await loadRouter(true);
      }
    } catch (err) {
      $("routerModalErr").textContent = `❌ ${err}`;
    }
    $("routerSaveBtn").disabled = false;
  });

  async function disconnectRouter() {
    if (!window.confirm(t("confirmRouterLogout"))) return;
    await apiPost("/api/router/logout", {});
    closeRouterModal();
    await loadRouter(false);
  }

  $("routerDisconnectBtn").addEventListener("click", disconnectRouter);
  $("routerDisconnectSettingsBtn").addEventListener("click", disconnectRouter);

  // Global Escape handler & Canvas ResizeObserver
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      closeManualModal();
      closeCaptchaModal();
      closeRouterModal();
      closeNicknameModal();
    }
  });

  window.addEventListener("resize", () => drawChart(lastChartHistory));
  if (typeof ResizeObserver !== "undefined" && $("chart") && $("chart").parentElement) {
    const ro = new ResizeObserver(() => drawChart(lastChartHistory));
    ro.observe($("chart").parentElement);
  }

  // ---------------- Boot & Live Polling ----------------
  applyLangAndTheme();
  loadSettings();
  loadQuota();
  loadSpeed();
  initRouter();

  setInterval(() => {
    if (!document.hidden) loadSpeed();
  }, 1500);
  setInterval(() => {
    if (!document.hidden) loadQuota();
  }, 5000);
  setInterval(() => {
    if (!document.hidden && routerConfigured) loadRouter(false);
  }, 30000);

  document.addEventListener("visibilitychange", () => {
    if (!document.hidden) {
      loadSpeed();
      loadQuota();
      if (routerConfigured) loadRouter(false);
    }
  });
})();
