"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const LINKS = [
  { href: "/", label: "Home" },
  { href: "/search", label: "Search" },
  { href: "/registry", label: "Registry" },
  { href: "/dashboard", label: "Dashboard" },
  { href: "/campaigns", label: "Campaigns" },
  { href: "/alerts", label: "Alerts" },
  { href: "/product-report", label: "Product vs Reality" },
  { href: "/report", label: "Report" },
  { href: "/community", label: "Community" },
  { href: "/analysis", label: "Analyze" },
];

function clearSession() {
  sessionStorage.removeItem("access_token");
  sessionStorage.removeItem("user");
}

export default function TopNav({ active }) {
  const [user, setUser] = useState(null);
  const [checked, setChecked] = useState(false);

  function toggleTheme() {
    const next = !document.documentElement.classList.contains("dark");
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("theme", next ? "dark" : "light");
    } catch {}
  }

  useEffect(() => {
    let live = true;

    const token = sessionStorage.getItem("access_token");
    const storedUser = sessionStorage.getItem("user");

    if (token && storedUser) {
      let parsed = null;

      try {
        parsed = JSON.parse(storedUser);
      } catch {
        clearSession();
      }

      if (parsed) {
        // Drop the session shown in the nav if the token has expired.
        fetch(`${API_URL}/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
        })
          .then((response) => {
            if (response.status === 401 && live) {
              clearSession();
              setUser(null);
            }
          })
          .catch(() => {});

        queueMicrotask(() => {
          if (live) setUser(parsed);
        });
      }
    } else if (token || storedUser) {
      clearSession();
    }

    queueMicrotask(() => {
      if (live) setChecked(true);
    });

    // Back/forward cache: a page restored after logout must not show a user.
    function handlePageShow(event) {
      if (event.persisted && !sessionStorage.getItem("access_token")) {
        setUser(null);
      }
    }

    window.addEventListener("pageshow", handlePageShow);

    return () => {
      live = false;
      window.removeEventListener("pageshow", handlePageShow);
    };
  }, []);

  function handleLogout() {
    clearSession();
    setUser(null);
    // Full navigation cancels in-flight requests and resets all page state.
    window.location.replace("/");
  }

  return (
    <nav className="border-b border-[#d9ddd5] px-6 md:px-12 py-5 flex flex-wrap justify-between items-center gap-4">
      <Link href="/" className="flex items-center gap-3">
        <div className="bg-[#173b43] text-[#e9f0df] w-10 h-10 flex items-center justify-center font-bold text-xl">
          F.
        </div>

        <div>
          <p className="font-bold tracking-tight text-lg leading-none">
            FRAUD LENS <span className="text-[#d76b42]">BD</span>
          </p>

          <p className="text-[9px] tracking-[3px] mt-1 text-[#71817d]">
            COMMUNITY INTELLIGENCE
          </p>
        </div>
      </Link>

      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 text-sm text-[#526761]">
        {LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={
              active === link.href
                ? "text-[#d76b42] font-semibold"
                : "hover:text-[#d76b42]"
            }
          >
            {link.label}
          </Link>
        ))}

        <button
          onClick={toggleTheme}
          aria-label="Toggle dark mode"
          title="Toggle dark mode"
          className="hover:text-[#d76b42] transition-colors"
        >
          <span className="theme-moon">🌙</span>
          <span className="theme-sun">☀️</span>
        </button>

        {checked && (
          <>
            <span className="hidden md:block h-6 border-l border-[#d9ddd5]" />

            {user ? (
              <>
                {user.role === "moderator" && (
                  <Link
                    href="/moderation"
                    className={
                      active === "/moderation"
                        ? "text-[#d76b42] font-semibold"
                        : "hover:text-[#d76b42] font-semibold"
                    }
                  >
                    Moderation
                  </Link>
                )}

                <Link
                  href="/notifications"
                  className={
                    active === "/notifications"
                      ? "text-[#d76b42] font-semibold"
                      : "hover:text-[#d76b42]"
                  }
                >
                  Notifications
                </Link>

                <Link
                  href="/profile"
                  className={
                    active === "/profile"
                      ? "text-[#d76b42] font-semibold"
                      : "font-semibold text-[#173b43] hover:text-[#d76b42]"
                  }
                >
                  Hi, {user.full_name}
                </Link>

                <button
                  onClick={handleLogout}
                  className="bg-[#173b43] text-white px-4 py-2 hover:bg-[#24545b] transition-colors"
                >
                  Log out
                </button>
              </>
            ) : (
              <>
                <Link
                  href="/login"
                  className={
                    active === "/login"
                      ? "text-[#d76b42] font-semibold"
                      : "hover:text-[#d76b42]"
                  }
                >
                  Log in
                </Link>

                <Link
                  href="/signup"
                  className="bg-[#173b43] text-white px-4 py-2 hover:bg-[#24545b] transition-colors"
                >
                  Sign up
                </Link>
              </>
            )}
          </>
        )}
      </div>
    </nav>
  );
}