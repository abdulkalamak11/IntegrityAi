import React from "react";
import { signOut, auth } from "../firebase";

export default function Navbar({ user, profile }) {
  const handleLogout = async () => {
    await signOut(auth);
  };

  return (
    <nav className="navbar">
      <div className="navbar-title">🎓 Farewell Memories</div>
      <div className="navbar-right">
        {user && profile ? (
          <>
            <span className="navbar-text">
              {profile.role === "admin" ? "Admin" : "Student"}{" "}
              {profile.batch ? `– ${profile.batch}` : ""}
            </span>
            <button className="btn-secondary" onClick={handleLogout}>
              Logout
            </button>
          </>
        ) : null}
      </div>
    </nav>
  );
}

