import { useState, useEffect } from "react";
import { Outlet, Navigate } from "react-router-dom";
import Sidebar from "./Sidebar";
import Header from "./Header";
import { useAuth } from "@/hooks/useAuth";

export default function AppLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { session, loading } = useAuth();
  const [allowRedirect, setAllowRedirect] = useState(false);

  // Grace period: aguarda até 800ms antes de redirecionar para /login,
  // dando tempo ao onAuthStateChange de propagar a sessão após login.
  useEffect(() => {
    if (loading) return;
    const timer = setTimeout(() => setAllowRedirect(true), 800);
    return () => clearTimeout(timer);
  }, [loading]);

  // Enquanto verifica autenticação ou aguarda grace period, mostra spinner
  if (loading || (!session && !allowRedirect)) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background-100">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-primary-300 border-t-primary-600" />
      </div>
    );
  }

  if (!session) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="min-h-screen bg-background-100">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="lg:pl-64">
        <Header onMenuClick={() => setSidebarOpen(true)} />
        <main className="min-h-[calc(100vh-4rem)] px-4 py-6 md:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}