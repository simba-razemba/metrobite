"use client";

import { useEffect, useState } from "react";

// Chrome/Edge/Android fire this event when the site can be installed.
// It isn't in the standard DOM types yet.
type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
};

type Mode = "hidden" | "prompt" | "ios";

function isIosSafari(): boolean {
  const ua = navigator.userAgent;
  const isIos = /iPhone|iPad|iPod/.test(ua) || (ua.includes("Macintosh") && navigator.maxTouchPoints > 1);
  return isIos && !/CriOS|FxiOS|EdgiOS/.test(ua);
}

function isInstalled(): boolean {
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true
  );
}

/** "Install app" for browsers that support it, or Add-to-Home-Screen steps on iPhone. */
export function InstallAppButton() {
  const [mode, setMode] = useState<Mode>("hidden");
  const [installEvent, setInstallEvent] = useState<BeforeInstallPromptEvent | null>(null);
  const [showIosSteps, setShowIosSteps] = useState(false);

  useEffect(() => {
    if (isInstalled()) return;

    function onBeforeInstall(event: Event) {
      event.preventDefault();
      setInstallEvent(event as BeforeInstallPromptEvent);
      setMode("prompt");
    }
    function onInstalled() {
      setMode("hidden");
    }
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("appinstalled", onInstalled);

    // iPhone Safari never fires beforeinstallprompt; offer instructions instead.
    const timer = setTimeout(() => {
      if (isIosSafari()) setMode("ios");
    }, 0);

    return () => {
      clearTimeout(timer);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  async function install() {
    if (!installEvent) return;
    await installEvent.prompt();
    const { outcome } = await installEvent.userChoice;
    if (outcome === "accepted") setMode("hidden");
    setInstallEvent(null);
  }

  if (mode === "hidden") return null;

  if (mode === "prompt") {
    return (
      <button type="button" onClick={install} className="btn-chip px-4! py-2! text-sm!">
        <span aria-hidden="true">📲</span> Install the app
      </button>
    );
  }

  return (
    <div className="flex flex-col items-center gap-2 sm:items-start">
      <button
        type="button"
        onClick={() => setShowIosSteps((v) => !v)}
        aria-expanded={showIosSteps}
        className="btn-chip px-4! py-2! text-sm!"
      >
        <span aria-hidden="true">📲</span> Add to your home screen
      </button>
      {showIosSteps && (
        <p className="max-w-xs text-center text-xs text-stone-500 sm:text-left">
          In Safari, tap the <span className="font-semibold">Share</span> button
          <span aria-hidden="true"> ⬆️</span>, then{" "}
          <span className="font-semibold">Add to Home Screen</span>.
        </p>
      )}
    </div>
  );
}
