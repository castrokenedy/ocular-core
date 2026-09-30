import Navbar from "@/pages/landing/components/Navbar";
import Hero from "@/pages/landing/components/Hero";
import Sections from "@/pages/landing/components/Sections";
import Footer from "@/pages/landing/components/Footer";
import { DemoModalProvider } from "@/pages/landing/components/DemoModal";

export default function Landing() {
  return (
    <DemoModalProvider>
      <div className="min-h-screen bg-background-50">
        <Navbar />
        <main>
          <Hero />
          <Sections />
        </main>
        <Footer />
      </div>
    </DemoModalProvider>
  );
}