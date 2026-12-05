// ==========================================================================
// Panda Financial Tracker — Dynamic Android Release Banner & Link Resolver
// Auto-resolves latest GitHub release tag/APK with safe fallback & i18n
// ==========================================================================

(function () {
  const OWNER = "panda4596";
  const REPO = "personal-finance-tracker";
  const FALLBACK_VERSION = "v3.0.8";
  const FALLBACK_RELEASE_URL = `https://github.com/${OWNER}/${REPO}/releases/tag/${FALLBACK_VERSION}`;
  const LATEST_PAGE_URL = `https://github.com/${OWNER}/${REPO}/releases/latest`;
  const CACHE_KEY = "panda_android_release_cache_v1";
  const DISMISS_KEY = "panda_android_banner_dismissed_v1";
  const CACHE_TTL_MS = 1000 * 60 * 30; // 30 minutes

  const COPY = {
    en: {
      badge: "Android App",
      title: "Android app is available — download now",
      sub: (ver, sizeText) =>
        `Latest release ${ver}${sizeText ? ` · ${sizeText}` : ""} for Android. Fast ledger access on mobile.`,
      cta: "Download APK",
      releasesLink: "All releases",
      dismissAria: "Dismiss Android app notice",
    },
    bn: {
      badge: "অ্যান্ড্রয়েড অ্যাপ",
      title: "অ্যান্ড্রয়েড অ্যাপ উপলব্ধ — এখনই ডাউনলোড করুন",
      sub: (ver, sizeText) =>
        `সর্বশেষ ভার্সন ${ver}${sizeText ? ` · ${sizeText}` : ""}। ফোনে সহজেই হিসাব রাখুন।`,
      cta: "APK ডাউনলোড",
      releasesLink: "সব রিলিজ",
      dismissAria: "অ্যান্ড্রয়েড অ্যাপ নোটিশ বন্ধ করুন",
    },
    hi: {
      badge: "एंड्रॉयड ऐप",
      title: "एंड्रॉयड ऐप उपलब्ध है — अभी डाउनलोड करें",
      sub: (ver, sizeText) =>
        `नवीनतम रिलीज़ ${ver}${sizeText ? ` · ${sizeText}` : ""}। मोबाइल पर तेज़ हिसाब ट्रैक करें।`,
      cta: "APK डाउनलोड",
      releasesLink: "सभी रिलीज़",
      dismissAria: "एंड्रॉयड ऐप सूचना बंद करें",
    },
  };

  function getLang() {
    const htmlLang = document.documentElement.lang;
    const saved = localStorage.getItem("panda_lang");
    const code = (saved || htmlLang || "en").slice(0, 2).toLowerCase();
    return COPY[code] ? code : "en";
  }

  function formatBytes(bytes) {
    const n = Number(bytes);
    if (!n || n <= 0) return "";
    const mb = n / (1024 * 1024);
    return `${mb.toFixed(1)} MB`;
  }

  function isSafeHttpsUrl(url) {
    try {
      const parsed = new URL(url);
      return parsed.protocol === "https:";
    } catch {
      return false;
    }
  }

  function readCachedRelease() {
    try {
      const raw = localStorage.getItem(CACHE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") return null;
      return parsed;
    } catch {
      return null;
    }
  }

  function writeCachedRelease(data) {
    try {
      localStorage.setItem(
        CACHE_KEY,
        JSON.stringify({ ...data, cachedAt: Date.now() })
      );
    } catch {
      // Ignore storage quota errors
    }
  }

  function normalizeReleasePayload(apiData) {
    const tagName =
      typeof apiData?.tag_name === "string" && apiData.tag_name.trim()
        ? apiData.tag_name.trim()
        : FALLBACK_VERSION;

    const htmlUrl =
      typeof apiData?.html_url === "string" && isSafeHttpsUrl(apiData.html_url)
        ? apiData.html_url
        : `https://github.com/${OWNER}/${REPO}/releases/tag/${encodeURIComponent(tagName)}`;

    const assets = Array.isArray(apiData?.assets) ? apiData.assets : [];
    const apkAsset =
      assets.find(
        (a) =>
          typeof a?.name === "string" &&
          a.name.toLowerCase().endsWith(".apk") &&
          typeof a?.browser_download_url === "string" &&
          isSafeHttpsUrl(a.browser_download_url)
      ) || null;

    return {
      version: tagName,
      releaseUrl: htmlUrl,
      downloadUrl: apkAsset ? apkAsset.browser_download_url : htmlUrl,
      sizeBytes: apkAsset ? Number(apkAsset.size) || 0 : 0,
    };
  }

  function getInitialReleaseState() {
    const cached = readCachedRelease();
    if (cached && cached.version && cached.downloadUrl) {
      return {
        version: cached.version,
        releaseUrl: isSafeHttpsUrl(cached.releaseUrl) ? cached.releaseUrl : LATEST_PAGE_URL,
        downloadUrl: isSafeHttpsUrl(cached.downloadUrl) ? cached.downloadUrl : FALLBACK_RELEASE_URL,
        sizeBytes: Number(cached.sizeBytes) || 0,
        isFresh: Boolean(cached.cachedAt && Date.now() - cached.cachedAt < CACHE_TTL_MS),
      };
    }

    return {
      version: FALLBACK_VERSION,
      releaseUrl: FALLBACK_RELEASE_URL,
      downloadUrl: FALLBACK_RELEASE_URL,
      sizeBytes: 0,
      isFresh: false,
    };
  }

  function createBannerElement(slotId) {
    const wrapper = document.createElement("div");
    wrapper.className = "panda-apk-banner";
    wrapper.dataset.apkSlot = slotId;
    wrapper.setAttribute("role", "region");

    wrapper.innerHTML = `
      <div class="panda-apk-banner__glow" aria-hidden="true"></div>
      <div class="panda-apk-banner__content">
        <div class="panda-apk-banner__icon" aria-hidden="true">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <rect x="6" y="2" width="12" height="20" rx="2"/>
            <path d="M12 18h.01"/>
            <path d="M9 6h6"/>
          </svg>
        </div>
        <div class="panda-apk-banner__text">
          <div class="panda-apk-banner__top">
            <span class="panda-apk-banner__pill" data-apk-badge></span>
            <span class="panda-apk-banner__ver mono" data-apk-ver></span>
          </div>
          <p class="panda-apk-banner__title" data-apk-title></p>
          <p class="panda-apk-banner__sub" data-apk-sub></p>
        </div>
      </div>
      <div class="panda-apk-banner__actions">
        <a class="panda-apk-banner__cta" data-apk-cta target="_blank" rel="noopener noreferrer">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="7 10 12 15 17 10"/>
            <line x1="12" x2="12" y1="15" y2="3"/>
          </svg>
          <span data-apk-cta-label></span>
        </a>
        <a class="panda-apk-banner__releases" data-apk-releases target="_blank" rel="noopener noreferrer" data-apk-releases-label></a>
        <button type="button" class="panda-apk-banner__close" data-apk-close>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <path d="M18 6 6 18"/><path d="m6 6 12 12"/>
          </svg>
        </button>
      </div>
    `;

    return wrapper;
  }

  function mountBanners() {
    const targets = [];

    // 1. Dashboard workspace top (right above greetingBanner or view-overview)
    const workspaceBody = document.querySelector(".workspace-body");
    const greetingBanner = document.getElementById("greetingBanner");
    if (workspaceBody && !document.querySelector('[data-apk-slot="dashboard"]')) {
      const dashBanner = createBannerElement("dashboard");
      dashBanner.classList.add("panda-apk-banner--dashboard");
      if (greetingBanner && greetingBanner.parentNode === workspaceBody) {
        workspaceBody.insertBefore(dashBanner, greetingBanner);
      } else {
        workspaceBody.prepend(dashBanner);
      }
      targets.push(dashBanner);
    }

    // 2. Auth panel (inside .auth-box right above .auth-footnote)
    const authBox = document.querySelector(".auth-box");
    const authFootnote = authBox?.querySelector(".auth-footnote");
    if (authBox && !document.querySelector('[data-apk-slot="auth"]')) {
      const authBanner = createBannerElement("auth");
      authBanner.classList.add("panda-apk-banner--compact");
      if (authFootnote && authFootnote.parentNode === authBox) {
        authBox.insertBefore(authBanner, authFootnote);
      } else {
        authBox.appendChild(authBanner);
      }
      targets.push(authBanner);
    }

    return targets;
  }

  function renderAll(releaseState) {
    const lang = getLang();
    const copy = COPY[lang] || COPY.en;
    const isDismissed = localStorage.getItem(DISMISS_KEY) === "1";
    const sizeLabel = formatBytes(releaseState.sizeBytes);

    document.querySelectorAll(".panda-apk-banner").forEach((banner) => {
      const isDash = banner.dataset.apkSlot === "dashboard";
      if (isDash && isDismissed) {
        banner.classList.add("is-hidden");
        return;
      }
      banner.classList.remove("is-hidden");

      const badgeEl = banner.querySelector("[data-apk-badge]");
      const verEl = banner.querySelector("[data-apk-ver]");
      const titleEl = banner.querySelector("[data-apk-title]");
      const subEl = banner.querySelector("[data-apk-sub]");
      const ctaEl = banner.querySelector("[data-apk-cta]");
      const ctaLabelEl = banner.querySelector("[data-apk-cta-label]");
      const relLinkEl = banner.querySelector("[data-apk-releases]");
      const closeBtn = banner.querySelector("[data-apk-close]");

      if (badgeEl) badgeEl.textContent = copy.badge;
      if (verEl) verEl.textContent = releaseState.version;
      if (titleEl) titleEl.textContent = copy.title;
      if (subEl) subEl.textContent = copy.sub(releaseState.version, sizeLabel);
      if (ctaLabelEl) ctaLabelEl.textContent = copy.cta;
      if (relLinkEl) {
        relLinkEl.textContent = copy.releasesLink;
        relLinkEl.href = releaseState.releaseUrl || LATEST_PAGE_URL;
      }
      if (closeBtn) {
        closeBtn.setAttribute("aria-label", copy.dismissAria);
        closeBtn.style.display = isDash ? "" : "none";
      }

      if (ctaEl) {
        const href = releaseState.downloadUrl || releaseState.releaseUrl || FALLBACK_RELEASE_URL;
        ctaEl.href = href;
        ctaEl.setAttribute("data-release-version", releaseState.version);
      }
    });
  }

  async function syncLatestRelease(currentState, onUpdate) {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 5000);

    try {
      const endpoint = `https://api.github.com/repos/${OWNER}/${REPO}/releases/latest`;
      const res = await fetch(endpoint, {
        signal: controller.signal,
        headers: {
          Accept: "application/vnd.github+json",
        },
      });
      clearTimeout(timeoutId);

      if (!res.ok) {
        return currentState;
      }

      const json = await res.json();
      const normalized = normalizeReleasePayload(json);
      writeCachedRelease(normalized);
      if (typeof onUpdate === "function") {
        onUpdate(normalized);
      }
      return normalized;
    } catch {
      clearTimeout(timeoutId);
      return currentState;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    const banners = mountBanners();
    if (!banners.length) return;

    let releaseState = getInitialReleaseState();
    renderAll(releaseState);

    // Close button handler for dashboard banner
    document.addEventListener("click", (e) => {
      const closeBtn = e.target.closest("[data-apk-close]");
      if (!closeBtn) return;
      localStorage.setItem(DISMISS_KEY, "1");
      renderAll(releaseState);
    });

    // Re-render text when language selector changes
    ["authLangSelect", "dashLangSelect", "profileLangSelect"].forEach((id) => {
      document.getElementById(id)?.addEventListener("change", () => {
        setTimeout(() => renderAll(releaseState), 0);
      });
    });

    // Keep text localized if <html lang="..."> changes
    const observer = new MutationObserver(() => renderAll(releaseState));
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ["lang"],
    });

    if (!releaseState.isFresh) {
      syncLatestRelease(releaseState, (updated) => {
        releaseState = updated;
        renderAll(releaseState);
      });
    }
  });
})();