(() => {
  const overlay = document.getElementById("pandaGlobalLoader");
  const label = document.getElementById("pandaLoaderLabel");
  const sub = document.getElementById("pandaLoaderSub");
  const retryBtn = document.getElementById("pandaLoaderRetry");
  if (!overlay) return;

  let activeRequests = 0;
  let slowNoticeTimer = null;
  let hideTimer = null;
  let isNavigating = false;

  function setState(title, subtitle, offline = false) {
    if (label) label.textContent = title;
    if (sub) sub.textContent = subtitle;
    overlay.classList.toggle("is-offline", offline);
    overlay.classList.add("is-visible");
  }

  function clearTimers() {
    clearTimeout(slowNoticeTimer);
    clearTimeout(hideTimer);
  }

  function syncVisibility() {
    if (!navigator.onLine) {
      setState("No internet connection", "Reconnect to sync your ledger and load pages.", true);
      return;
    }
    if (isNavigating || activeRequests > 0) {
      return;
    }
    clearTimeout(hideTimer);
    hideTimer = setTimeout(() => {
      if (!isNavigating && activeRequests === 0 && navigator.onLine) {
        overlay.classList.remove("is-offline");
        overlay.classList.remove("is-visible");
      }
    }, 120);
  }

  function beginRequest(title = "Syncing data...", subtitle = "Waiting for server response...") {
    activeRequests += 1;
    clearTimeout(hideTimer);
    if (!overlay.classList.contains("is-visible")) {
      setState(title, subtitle, !navigator.onLine);
    }
    clearTimeout(slowNoticeTimer);
    slowNoticeTimer = setTimeout(() => {
      if (activeRequests > 0 && navigator.onLine) {
        setState("Slow connection", "Still waiting for response from server...", false);
      }
    }, 2500);
  }

  function endRequest(failed = false) {
    activeRequests = Math.max(0, activeRequests - 1);
    if (activeRequests === 0) {
      clearTimeout(slowNoticeTimer);
    }
    if (failed && !navigator.onLine) {
      setState("Connection lost", "Network request failed. Check your connection.", true);
      return;
    }
    syncVisibility();
  }

  // Wrap native fetch for real request-driven loading
  if (typeof window.fetch === "function") {
    const nativeFetch = window.fetch.bind(window);
    window.fetch = async (...args) => {
      const req = args[0];
      const urlStr = typeof req === "string" ? req : (req && req.url) || "";
      const isSameOriginApi = urlStr.startsWith("/api/") || urlStr.startsWith(window.location.origin + "/api/");
      const isSupabase = urlStr.includes("supabase.co");

      if (!isSameOriginApi && !isSupabase) {
        return nativeFetch(...args);
      }

      beginRequest(
        isSupabase ? "Syncing cloud ledger..." : "Loading workspace data...",
        "Verifying session and fetching records."
      );
      try {
        const res = await nativeFetch(...args);
        endRequest(!res.ok && !navigator.onLine);
        return res;
      } catch (err) {
        endRequest(true);
        throw err;
      }
    };
  }

  // Real initial readiness check (DOM + fonts + /api/ready with timeout)
  async function waitForInitialReady() {
    if (!navigator.onLine) {
      setState("No internet connection", "Reconnect to load Panda Financial Tracker.", true);
      return;
    }

    setState("Connecting to server...", "Checking workspace readiness.", false);

    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 6000);

    try {
      if (document.fonts && document.fonts.ready) {
        await Promise.race([
          document.fonts.ready,
          new Promise((r) => setTimeout(r, 2500)),
        ]);
      }
      const res = await fetch("/api/ready", { cache: "no-store", signal: controller.signal });
      if (!res.ok) {
        setState("Service degraded", "Backend reported an issue. Retrying may help.", false);
      }
    } catch (_) {
      if (!navigator.onLine) {
        setState("Connection lost", "Unable to reach server.", true);
        return;
      }
    } finally {
      clearTimeout(timeoutId);
    }

    isNavigating = false;
    syncVisibility();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", waitForInitialReady, { once: true });
  } else {
    waitForInitialReady();
  }

  window.addEventListener("pageshow", () => {
    isNavigating = false;
    syncVisibility();
  });

  window.addEventListener("beforeunload", () => {
    isNavigating = true;
    clearTimers();
    setState("Opening page...", "Transferring to next view.", !navigator.onLine);
  });

  document.addEventListener("click", (e) => {
    const link = e.target.closest("a[href]");
    if (!link) return;
    const href = link.getAttribute("href") || "";
    if (
      !href ||
      href.startsWith("#") ||
      href.startsWith("mailto:") ||
      link.target === "_blank" ||
      e.ctrlKey || e.metaKey || e.shiftKey || e.altKey
    ) return;

    try {
      const url = new URL(link.href, window.location.origin);
      if (url.origin === window.location.origin && !(url.pathname === window.location.pathname && url.hash)) {
        isNavigating = true;
        setState("Switching page...", "Opening " + (url.pathname || "/"), !navigator.onLine);
      }
    } catch (_) {}
  });

  window.addEventListener("offline", () => {
    setState("Connection lost", "You are offline. Reconnect to sync.", true);
  });

  window.addEventListener("online", () => {
    isNavigating = false;
    waitForInitialReady();
  });

  retryBtn?.addEventListener("click", () => {
    if (navigator.onLine) {
      window.location.reload();
    } else {
      setState("Still offline", "Turn on Wi-Fi or mobile data and try again.", true);
    }
  });

  window.PandaLoader = {
    begin: beginRequest,
    end: endRequest,
    show: setState,
    hide: () => {
      activeRequests = 0;
      isNavigating = false;
      syncVisibility();
    },
  };
})();