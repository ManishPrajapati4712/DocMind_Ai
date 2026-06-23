import { createFileRoute, Link } from "@tanstack/react-router";
import { motion } from "framer-motion";
import {
  Brain, Upload, MessageSquare, BarChart3, Shield, Zap, Check, ChevronDown, Twitter, Github, Linkedin,
} from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useTheme } from "@/providers/theme-provider";
import { Moon, Sun } from "lucide-react";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "DocMind AI Pro — Chat with your documents" },
      { name: "description", content: "Upload PDFs, DOCX, and TXT files. Ask anything. Get instant, sourced answers powered by AI." },
      { property: "og:title", content: "DocMind AI Pro" },
      { property: "og:description", content: "The multi-user AI workspace for documents and knowledge." },
    ],
  }),
  component: LandingPage,
});

function Nav() {
  const { theme, toggle } = useTheme();
  return (
    <nav className="sticky top-0 z-50 border-b border-border/40 bg-background/60 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 md:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-primary/60 shadow-glow">
            <Brain className="h-5 w-5 text-primary-foreground" />
          </div>
          <span className="font-display text-lg font-semibold">DocMind <span className="gradient-text">AI</span></span>
        </Link>
        <div className="hidden items-center gap-6 text-sm text-muted-foreground md:flex">
          <a href="#features" className="hover:text-foreground">Features</a>
          <a href="#pricing" className="hover:text-foreground">Pricing</a>
          <a href="#testimonials" className="hover:text-foreground">Customers</a>
          <a href="#faq" className="hover:text-foreground">FAQ</a>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="ghost" size="icon" onClick={toggle} aria-label="Theme">
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </Button>
          <Link to="/login"><Button variant="ghost" size="sm">Log in</Button></Link>
          <Link to="/register"><Button size="sm" className="shadow-glow">Get started</Button></Link>
        </div>
      </div>
    </nav>
  );
}

function Hero() {
  return (
    <section className="relative overflow-hidden aurora-bg">
      <div className="mx-auto max-w-7xl px-4 py-24 md:py-32 md:px-6">
        <motion.div
          initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6 }}
          className="mx-auto max-w-3xl text-center"
        >
          <div className="mx-auto mb-6 inline-flex items-center gap-2 rounded-full glass px-4 py-1.5 text-xs font-medium">
            <span className="h-1.5 w-1.5 rounded-full bg-success" />
            Now in private beta · Powered by qwen3:8b
          </div>
          <h1 className="font-display text-5xl font-bold leading-[1.05] tracking-tight md:text-7xl">
            Your team's <span className="gradient-text">AI workspace</span> for every document.
          </h1>
          <p className="mt-6 text-lg text-muted-foreground md:text-xl">
            Upload PDFs, contracts, reports, and notes. Chat with them like a colleague.
            Get sourced answers in seconds — privately, in your own workspace.
          </p>
          <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
            <Link to="/register">
              <Button size="lg" className="shadow-glow">Start free — no card required</Button>
            </Link>
            <a href="#features"><Button size="lg" variant="outline">See how it works</Button></a>
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 40 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.8, delay: 0.2 }}
          className="relative mx-auto mt-16 max-w-5xl"
        >
          <div className="glass rounded-3xl p-2 shadow-elegant">
            <div className="rounded-2xl bg-gradient-to-br from-card to-card/50 p-8 md:p-12">
              <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
                {[
                  { k: "142", v: "documents indexed" },
                  { k: "1.2K", v: "questions answered" },
                  { k: "<2s", v: "average response" },
                ].map((s) => (
                  <div key={s.v} className="text-center">
                    <p className="font-display text-4xl font-bold gradient-text">{s.k}</p>
                    <p className="mt-1 text-sm text-muted-foreground">{s.v}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </motion.div>
      </div>
    </section>
  );
}

const features = [
  { icon: Upload, title: "Drag & drop everything", desc: "PDF, DOCX, TXT — uploaded, parsed, and indexed in seconds." },
  { icon: MessageSquare, title: "Chat with sources", desc: "Every answer cites the document and page it came from." },
  { icon: BarChart3, title: "Insights dashboard", desc: "See trends, popular topics, and team activity at a glance." },
  { icon: Shield, title: "Private by design", desc: "Run on local Ollama models. Your data never leaves your stack." },
  { icon: Zap, title: "Lightning fast", desc: "FAISS vector search keeps answers under two seconds." },
  { icon: Brain, title: "Multi-language", desc: "English, Hindi, and Gujarati supported out of the box." },
];

function Features() {
  return (
    <section id="features" className="mx-auto max-w-7xl px-4 py-24 md:px-6">
      <div className="mx-auto max-w-2xl text-center">
        <h2 className="font-display text-4xl font-bold tracking-tight md:text-5xl">Everything you need to ship faster</h2>
        <p className="mt-4 text-muted-foreground">A complete AI workspace, not a chat widget bolted on.</p>
      </div>
      <div className="mt-16 grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
        {features.map((f, i) => (
          <motion.div
            key={f.title}
            initial={{ opacity: 0, y: 20 }} whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true }} transition={{ duration: 0.4, delay: i * 0.05 }}
            className="group glass rounded-2xl p-6 transition-all hover:-translate-y-1 hover:shadow-glow"
          >
            <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-primary to-primary/60 text-primary-foreground">
              <f.icon className="h-5 w-5" />
            </div>
            <h3 className="font-display text-lg font-semibold">{f.title}</h3>
            <p className="mt-2 text-sm text-muted-foreground">{f.desc}</p>
          </motion.div>
        ))}
      </div>
    </section>
  );
}

const testimonials = [
  { name: "Priya Shah", role: "Head of Legal, Acme", quote: "We replaced an entire research workflow. DocMind cut contract review time by 70%." },
  { name: "Rahul Mehta", role: "CTO, FintechCo", quote: "Local-first, private, fast. Finally an AI tool we can deploy to the whole team." },
  { name: "Anika Verma", role: "Product Lead", quote: "The cited answers are the killer feature. We trust what comes out of it." },
];

function Testimonials() {
  return (
    <section id="testimonials" className="mx-auto max-w-7xl px-4 py-24 md:px-6">
      <div className="mx-auto max-w-2xl text-center">
        <h2 className="font-display text-4xl font-bold tracking-tight md:text-5xl">Loved by modern teams</h2>
      </div>
      <div className="mt-16 grid grid-cols-1 gap-6 md:grid-cols-3">
        {testimonials.map((t) => (
          <div key={t.name} className="glass rounded-2xl p-6">
            <p className="text-foreground/90">"{t.quote}"</p>
            <div className="mt-6 flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary/50 text-sm font-semibold text-primary-foreground">
                {t.name.split(" ").map(s => s[0]).join("")}
              </div>
              <div>
                <p className="text-sm font-semibold">{t.name}</p>
                <p className="text-xs text-muted-foreground">{t.role}</p>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

const tiers = [
  { name: "Starter", price: "$0", desc: "For exploring the product.", features: ["50 documents", "100 questions / mo", "1 user", "Community support"], cta: "Start free" },
  { name: "Pro", price: "$29", desc: "For growing teams.", features: ["Unlimited documents", "10K questions / mo", "10 users", "Priority support", "Analytics dashboard"], cta: "Start Pro trial", featured: true },
  { name: "Enterprise", price: "Custom", desc: "Self-hosted & SSO.", features: ["Unlimited everything", "On-prem deploy", "SSO + audit logs", "Dedicated success"], cta: "Contact sales" },
];

function Pricing() {
  return (
    <section id="pricing" className="mx-auto max-w-7xl px-4 py-24 md:px-6">
      <div className="mx-auto max-w-2xl text-center">
        <h2 className="font-display text-4xl font-bold tracking-tight md:text-5xl">Simple, transparent pricing</h2>
        <p className="mt-4 text-muted-foreground">Start free. Upgrade when you're ready.</p>
      </div>
      <div className="mt-16 grid grid-cols-1 gap-6 md:grid-cols-3">
        {tiers.map((t) => (
          <div key={t.name} className={`relative glass rounded-2xl p-8 ${t.featured ? "ring-2 ring-primary shadow-glow" : ""}`}>
            {t.featured && <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-primary px-3 py-1 text-xs font-semibold text-primary-foreground">Most popular</span>}
            <h3 className="font-display text-xl font-semibold">{t.name}</h3>
            <p className="mt-2 text-sm text-muted-foreground">{t.desc}</p>
            <p className="mt-6"><span className="font-display text-5xl font-bold">{t.price}</span>{t.price !== "Custom" && <span className="text-muted-foreground">/mo</span>}</p>
            <ul className="mt-6 space-y-3 text-sm">
              {t.features.map((f) => (
                <li key={f} className="flex items-start gap-2"><Check className="mt-0.5 h-4 w-4 text-success" /> {f}</li>
              ))}
            </ul>
            <Link to="/register" className="mt-8 block">
              <Button className="w-full" variant={t.featured ? "default" : "outline"}>{t.cta}</Button>
            </Link>
          </div>
        ))}
      </div>
    </section>
  );
}

const faqs = [
  { q: "Is my data private?", a: "Yes. DocMind runs on local Ollama models in your infrastructure. Your documents never leave your stack." },
  { q: "Which file types are supported?", a: "PDF, DOCX, and TXT today. More formats coming soon." },
  { q: "Can I self-host?", a: "Absolutely. The Enterprise plan ships with Docker images and on-prem deployment guides." },
  { q: "How accurate are the answers?", a: "Every answer cites the source document and page. Powered by qwen3:8b with FAISS retrieval." },
  { q: "Do you support multiple languages?", a: "English, Hindi, and Gujarati are supported in Phase 1, with more on the way." },
];

function FAQ() {
  const [open, setOpen] = useState<number | null>(0);
  return (
    <section id="faq" className="mx-auto max-w-3xl px-4 py-24 md:px-6">
      <h2 className="text-center font-display text-4xl font-bold tracking-tight md:text-5xl">Frequently asked</h2>
      <div className="mt-12 space-y-3">
        {faqs.map((f, i) => (
          <div key={f.q} className="glass rounded-2xl">
            <button onClick={() => setOpen(open === i ? null : i)} className="flex w-full items-center justify-between p-5 text-left">
              <span className="font-medium">{f.q}</span>
              <ChevronDown className={`h-4 w-4 transition-transform ${open === i ? "rotate-180" : ""}`} />
            </button>
            {open === i && <div className="px-5 pb-5 text-sm text-muted-foreground">{f.a}</div>}
          </div>
        ))}
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="border-t border-border/40 bg-card/30">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 py-12 md:grid-cols-4 md:px-6">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-primary to-primary/60">
              <Brain className="h-4 w-4 text-primary-foreground" />
            </div>
            <span className="font-display font-semibold">DocMind AI</span>
          </div>
          <p className="mt-3 text-sm text-muted-foreground">Your team's AI workspace.</p>
          <div className="mt-4 flex gap-3 text-muted-foreground">
            <a href="#" aria-label="Twitter"><Twitter className="h-4 w-4 hover:text-foreground" /></a>
            <a href="#" aria-label="GitHub"><Github className="h-4 w-4 hover:text-foreground" /></a>
            <a href="#" aria-label="LinkedIn"><Linkedin className="h-4 w-4 hover:text-foreground" /></a>
          </div>
        </div>
        {[
          { h: "Product", l: ["Features", "Pricing", "Changelog", "Roadmap"] },
          { h: "Company", l: ["About", "Blog", "Careers", "Contact"] },
          { h: "Legal", l: ["Privacy", "Terms", "Security", "DPA"] },
        ].map((c) => (
          <div key={c.h}>
            <h4 className="text-sm font-semibold">{c.h}</h4>
            <ul className="mt-3 space-y-2 text-sm text-muted-foreground">
              {c.l.map(i => <li key={i}><a href="#" className="hover:text-foreground">{i}</a></li>)}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-border/40 py-6 text-center text-xs text-muted-foreground">
        © {new Date().getFullYear()} DocMind AI Pro. Built for modern knowledge teams.
      </div>
    </footer>
  );
}

function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      <Nav />
      <Hero />
      <Features />
      <Testimonials />
      <Pricing />
      <FAQ />
      <Footer />
    </div>
  );
}
