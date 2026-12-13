
"use client";

import { useEffect, useRef, useState } from "react";
import Script from "next/script";
import { useRouter } from "next/navigation";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const CLIENT_ID = process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID;

export default function GoogleSignIn() {
  const router = useRouter();
  const buttonRef = useRef(null);

  const [ready, setReady] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!ready || !CLIENT_ID || !buttonRef.current) return;

    async function handleGoogleResponse(result) {
      setLoading(true);
      setMessage("");

      try {
        const response = await fetch(`${API_URL}/auth/google`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            credential: result.credential,
          }),
        });

        const data = await response.json();

        if (!response.ok) {
          setMessage(
            typeof data.detail === "string"
              ? data.detail
              : "Google Sign-In failed."
          );
          return;
        }

        sessionStorage.setItem("access_token", data.access_token);
        sessionStorage.setItem("user", JSON.stringify(data.user));

        router.push(
          data.user?.role === "moderator" ? "/moderation" : "/"
        );
      } catch {
        setMessage("Unable to complete Google Sign-In.");
      } finally {
        setLoading(false);
      }
    }

    window.google.accounts.id.initialize({
      client_id: CLIENT_ID,
      callback: handleGoogleResponse,
      ux_mode: "popup",
    });

    buttonRef.current.innerHTML = "";

    window.google.accounts.id.renderButton(buttonRef.current, {
      theme: "outline",
      size: "large",
      text: "continue_with",
      shape: "rectangular",
      logo_alignment: "left",
      width: Math.min(buttonRef.current.clientWidth || 320, 400),
    });
  }, [ready, router]);

  if (!CLIENT_ID) {
    return (
      <p className="text-xs text-red-600 mt-4">
        Google Sign-In is not configured.
      </p>
    );
  }

  return (
    <div className="mt-6">
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onReady={() => setReady(true)}
        onError={() => setMessage("Unable to load Google Sign-In.")}
      />

      <div className="flex items-center gap-4 mb-5">
        <div className="flex-1 border-t border-[#d9ddd5]" />
        <span className="text-xs text-[#84918a]">OR</span>
        <div className="flex-1 border-t border-[#d9ddd5]" />
      </div>

      <div
        ref={buttonRef}
        className={loading ? "pointer-events-none opacity-50" : ""}
      />

      {loading && (
        <p className="text-sm mt-3">Signing in with Google...</p>
      )}

      {message && (
        <p role="alert" className="text-sm text-red-700 mt-3">
          {message}
        </p>
      )}
    </div>
  );
}
