import React, { useMemo, useState } from "react";
import {
  auth,
  signInWithEmailAndPassword,
  signInWithCustomToken
} from "../firebase";

const OTP_API = import.meta.env.VITE_OTP_API_BASE || "http://localhost:5000";

export default function LoginPage() {
  const [tab, setTab] = useState("student"); // student | admin

  // Student OTP
  const [roll, setRoll] = useState("");
  const [otp, setOtp] = useState("");
  const [otpMsg, setOtpMsg] = useState("");
  const [otpBusy, setOtpBusy] = useState(false);

  // Admin password
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [adminMsg, setAdminMsg] = useState("");
  const [adminBusy, setAdminBusy] = useState(false);

  const rollHint = useMemo(() => "Your roll number (from nominal rolls)", []);

  const sendOtp = async (e) => {
    e.preventDefault();
    setOtpMsg("");
    setOtpBusy(true);
    try {
      const res = await fetch(`${OTP_API}/send-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ roll: roll.trim() })
      });
      const data = await res.json();
      setOtpMsg(data.message || (data.success ? "OTP sent" : "Error"));
    } catch (err) {
      console.error(err);
      setOtpMsg("Network error");
    } finally {
      setOtpBusy(false);
    }
  };

  const verifyOtp = async (e) => {
    e.preventDefault();
    setOtpMsg("");
    setOtpBusy(true);
    try {
      const res = await fetch(`${OTP_API}/verify-otp`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ roll: roll.trim(), otp: otp.trim() })
      });
      const data = await res.json();
      if (!data.success || !data.token) {
        setOtpMsg(data.message || "Invalid OTP");
        return;
      }
      await signInWithCustomToken(auth, data.token);
      setOtpMsg("Login success");
    } catch (err) {
      console.error(err);
      setOtpMsg("Network error");
    } finally {
      setOtpBusy(false);
    }
  };

  const adminLogin = async (e) => {
    e.preventDefault();
    setAdminMsg("");
    setAdminBusy(true);
    try {
      await signInWithEmailAndPassword(auth, email.trim(), password);
    } catch (err) {
      console.error(err);
      setAdminMsg("Invalid admin credentials");
    } finally {
      setAdminBusy(false);
    }
  };

  return (
    <div className="page">
      <div className="card center">
        <h2>Login</h2>

        <div className="tabs">
          <button
            className={tab === "student" ? "tab tab-active" : "tab"}
            onClick={() => setTab("student")}
            type="button"
          >
            Student (OTP)
          </button>
          <button
            className={tab === "admin" ? "tab tab-active" : "tab"}
            onClick={() => setTab("admin")}
            type="button"
          >
            Admin
          </button>
        </div>

        {tab === "student" ? (
          <>
            <p className="muted">
              OTP will be sent to <strong>ROLL@mits.ac.in</strong>
            </p>

            <form onSubmit={sendOtp}>
              <input
                placeholder={rollHint}
                value={roll}
                onChange={(e) => setRoll(e.target.value)}
                inputMode="numeric"
              />
              <button disabled={otpBusy || !roll.trim()} type="submit">
                {otpBusy ? "Sending..." : "Send OTP"}
              </button>
            </form>

            <form onSubmit={verifyOtp}>
              <input
                placeholder="Enter OTP"
                value={otp}
                onChange={(e) => setOtp(e.target.value)}
                inputMode="numeric"
              />
              <button
                disabled={otpBusy || !roll.trim() || !otp.trim()}
                type="submit"
              >
                {otpBusy ? "Verifying..." : "Verify & Login"}
              </button>
            </form>

            {otpMsg ? <p className="msg">{otpMsg}</p> : null}
          </>
        ) : (
          <>
            <p className="muted">
              Admin uses Firebase email/password (not OTP).
            </p>
            <form onSubmit={adminLogin}>
              <input
                placeholder="Admin email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                type="email"
              />
              <input
                placeholder="Admin password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                type="password"
              />
              <button disabled={adminBusy} type="submit">
                {adminBusy ? "Logging in..." : "Login"}
              </button>
            </form>
            {adminMsg ? <p className="msg">{adminMsg}</p> : null}
          </>
        )}
      </div>
    </div>
  );
}

