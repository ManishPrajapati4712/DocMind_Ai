import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export type Language = "en" | "gu" | "hi";
export const LANGUAGES: { code: Language; label: string; native: string }[] = [
  { code: "en", label: "English", native: "English" },
  { code: "gu", label: "Gujarati", native: "ગુજરાતી" },
  { code: "hi", label: "Hindi", native: "हिन्दी" },
];

interface LangCtx { language: Language; setLanguage: (l: Language) => void; }
const Ctx = createContext<LangCtx | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguageState] = useState<Language>("en");

  useEffect(() => {
    const stored = (typeof window !== "undefined" && localStorage.getItem("docmind-lang")) as Language | null;
    if (stored) setLanguageState(stored);
  }, []);

  const setLanguage = (l: Language) => {
    setLanguageState(l);
    if (typeof window !== "undefined") localStorage.setItem("docmind-lang", l);
  };

  return <Ctx.Provider value={{ language, setLanguage }}>{children}</Ctx.Provider>;
}

export const useLanguage = () => {
  const c = useContext(Ctx);
  if (!c) throw new Error("useLanguage must be inside LanguageProvider");
  return c;
};
