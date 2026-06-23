import { createFileRoute } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { useTheme } from "@/providers/theme-provider";
import { useLanguage, LANGUAGES } from "@/providers/language-provider";
import { settingsApi } from "@/lib/api";
import { toast } from "sonner";
import { useState, useEffect } from "react";

export const Route = createFileRoute("/settings")({
  head: () => ({ meta: [{ title: "Settings — DocMind AI" }] }),
  component: SettingsPage,
});

function Section({ title, desc, children }: { title: string; desc: string; children: React.ReactNode }) {
  return (
    <div className="glass rounded-2xl p-6">
      <h2 className="font-display text-lg font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{desc}</p>
      <div className="mt-5 space-y-4">{children}</div>
    </div>
  );
}

function Row({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div>
        <Label className="text-sm font-medium">{label}</Label>
        {hint && <p className="text-xs text-muted-foreground">{hint}</p>}
      </div>
      {children}
    </div>
  );
}

function SettingsPage() {
  const { theme, setTheme } = useTheme();
  const { language, setLanguage } = useLanguage();
  const [voice, setVoice] = useState(false);
  const [notif, setNotif] = useState({ email: true, push: true, weekly: false });
  const [privacy, setPrivacy] = useState({ share: false, analytics: true });
  const [saving, setSaving] = useState(false);

  // Load remote settings on mount
  useEffect(() => {
    settingsApi.get().then((s) => {
      setVoice(s.voice_enabled);
      setNotif({
        email: s.notifications.email,
        push: s.notifications.push,
        weekly: false,
      });
      setPrivacy({
        share: s.privacy.share_data,
        analytics: s.privacy.analytics,
      });
    }).catch(() => {});
  }, []);

  const handleSave = async () => {
    setSaving(true);
    try {
      await settingsApi.update({
        theme,
        language,
        voice_enabled: voice,
        notifications_email: notif.email,
        notifications_push: notif.push,
        privacy_share_data: privacy.share,
        privacy_analytics: privacy.analytics,
      });
      toast.success("Settings saved");
    } catch {
      toast.error("Failed to save settings");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-3xl space-y-6">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">Settings</h1>
          <p className="mt-1 text-muted-foreground">Customize your DocMind experience.</p>
        </div>

        <Section title="Theme" desc="Light, dark — your call.">
          <div className="flex gap-2">
            {(["light", "dark"] as const).map((t) => (
              <Button
                key={t}
                variant={theme === t ? "default" : "outline"}
                onClick={() => setTheme(t)}
                className="capitalize"
              >
                {t}
              </Button>
            ))}
          </div>
        </Section>

        <Section title="Language" desc="Interface language for the workspace.">
          <div className="flex flex-wrap gap-2">
            {LANGUAGES.map((l) => (
              <Button
                key={l.code}
                variant={language === l.code ? "default" : "outline"}
                onClick={() => setLanguage(l.code)}
              >
                {l.native}
              </Button>
            ))}
          </div>
          <p className="text-xs text-muted-foreground mt-2">
            Language selection also affects AI responses. The model will answer in the selected language.
          </p>
        </Section>

        <Section title="Voice" desc="Microphone and speaker controls in chat.">
          <Row label="Voice input & output" hint="Uses browser Web Speech API (Chrome/Edge)">
            <Switch id="voice-toggle" checked={voice} onCheckedChange={setVoice} />
          </Row>
        </Section>

        <Section title="Notifications" desc="How we keep you in the loop.">
          <Row label="Email notifications">
            <Switch id="notif-email" checked={notif.email} onCheckedChange={(v) => setNotif((n) => ({ ...n, email: v }))} />
          </Row>
          <Row label="Push notifications">
            <Switch id="notif-push" checked={notif.push} onCheckedChange={(v) => setNotif((n) => ({ ...n, push: v }))} />
          </Row>
          <Row label="Weekly digest">
            <Switch id="notif-weekly" checked={notif.weekly} onCheckedChange={(v) => setNotif((n) => ({ ...n, weekly: v }))} />
          </Row>
        </Section>

        <Section title="Privacy" desc="Control how your data is used.">
          <Row label="Share anonymous usage" hint="Helps us improve the product">
            <Switch id="priv-share" checked={privacy.share} onCheckedChange={(v) => setPrivacy((p) => ({ ...p, share: v }))} />
          </Row>
          <Row label="Product analytics">
            <Switch id="priv-analytics" checked={privacy.analytics} onCheckedChange={(v) => setPrivacy((p) => ({ ...p, analytics: v }))} />
          </Row>
        </Section>

        <div className="flex justify-end">
          <Button onClick={handleSave} className="shadow-glow" disabled={saving}>
            {saving ? "Saving..." : "Save changes"}
          </Button>
        </div>
      </div>
    </AppShell>
  );
}
