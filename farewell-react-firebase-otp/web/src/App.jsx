import React from "react";
import { useAuth } from "./hooks/useAuth";
import Navbar from "./components/Navbar";
import LoginPage from "./components/LoginPage";
import StudentDashboard from "./components/StudentDashboard";
import AdminDashboard from "./components/AdminDashboard";

export default function App() {
  const { user, profile, loading } = useAuth();

  if (loading) return <div className="loading">Loading...</div>;

  if (!user || !profile) {
    return (
      <div className="app-root">
        <Navbar user={null} profile={null} />
        <LoginPage />
      </div>
    );
  }

  const isAdmin = profile.role === "admin";

  return (
    <div className="app-root">
      <Navbar user={user} profile={profile} />
      {isAdmin ? <AdminDashboard /> : <StudentDashboard profile={profile} />}
    </div>
  );
}

