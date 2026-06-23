import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { profileApi, analyticsApi } from "@/lib/api";
import { authStore, type AuthUser } from "@/lib/auth-store";
import { toast } from "sonner";
import { useState, useEffect, useRef } from "react";
import { Camera } from "lucide-react";

export const Route = createFileRoute("/profile")({
  head: () => ({ meta: [{ title: "Profile — DocMind AI" }] }),
  component: ProfilePage,
});

function ProfilePage() {
  const nav = useNavigate();
  const [user, setUser] = useState<AuthUser | null>(authStore.getUser());
  const [stats, setStats] = useState({ totalDocuments: 0, totalChats: 0, questionsAsked: 0, storageUsedMb: 0 });
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPw, setSavingPw] = useState(false);
  const [fullName, setFullName] = useState(user?.full_name ?? "");
  const [email, setEmail] = useState(user?.email ?? "");
  const avatarInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    profileApi.get().then((d) => {
      setUser(d.user);
      setFullName(d.user.full_name);
      setEmail(d.user.email);
    }).catch(() => {});
    analyticsApi.dashboard().then(setStats).catch(() => {});
  }, []);

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const d = await profileApi.update({ full_name: fullName, email });
      setUser(d.user);
      toast.success("Profile updated");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Update failed");
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setSavingPw(true);
    const f = new FormData(e.currentTarget);
    const current = String(f.get("current"));
    const next = String(f.get("new"));
    const confirm = String(f.get("confirm"));
    if (next !== confirm) { toast.error("Passwords don't match"); setSavingPw(false); return; }
    try {
      await profileApi.changePassword(current, next);
      toast.success("Password changed");
      e.currentTarget.reset();
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed");
    } finally {
      setSavingPw(false);
    }
  };

  const handleAvatarUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const { avatar_url } = await profileApi.uploadAvatar(file);
      setUser((prev) => prev ? { ...prev, avatar_url } : prev);
      toast.success("Avatar updated");
    } catch {
      toast.error("Avatar upload failed");
    }
  };

  const handleDeleteAccount = async () => {
    const pw = prompt("Enter your password to confirm account deletion:");
    if (!pw) return;
    try {
      await profileApi.deleteAccount(pw);
      authStore.clear();
      nav({ to: "/" });
      toast.success("Account deleted");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Failed");
    }
  };

  const initials = user?.full_name?.split(" ").map((s) => s[0]).join("") ?? "?";
  const avatarUrl = user?.avatar_url ? `http://localhost:8000${user.avatar_url}` : null;

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">Profile</h1>
          <p className="mt-1 text-muted-foreground">Manage your account and preferences.</p>
        </div>

        {/* Avatar + stats */}
        <div className="glass rounded-2xl p-6">
          <div className="flex flex-col items-center gap-4 sm:flex-row">
            <div className="relative group">
              {avatarUrl ? (
                <img
                  src={avatarUrl}
                  alt="Avatar"
                  className="h-20 w-20 rounded-full object-cover shadow-glow"
                />
              ) : (
                <div className="flex h-20 w-20 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary/50 text-2xl font-semibold text-primary-foreground shadow-glow">
                  {initials}
                </div>
              )}
              <button
                onClick={() => avatarInputRef.current?.click()}
                className="absolute inset-0 flex items-center justify-center rounded-full bg-background/60 opacity-0 group-hover:opacity-100 transition-opacity"
              >
                <Camera className="h-5 w-5" />
              </button>
              <input ref={avatarInputRef} type="file" accept="image/*" hidden onChange={handleAvatarUpload} />
            </div>
            <div className="flex-1 text-center sm:text-left">
              <h2 className="font-display text-xl font-semibold">{user?.full_name}</h2>
              <p className="text-sm text-muted-foreground">{user?.email}</p>
              <p className="mt-1 inline-block rounded-full bg-primary/15 px-2.5 py-0.5 text-xs font-medium text-primary capitalize">
                {user?.plan ?? "free"} plan
              </p>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            {[
              { l: "Documents", v: stats.totalDocuments },
              { l: "Chats", v: stats.totalChats },
              { l: "Questions", v: stats.questionsAsked },
              { l: "Storage MB", v: stats.storageUsedMb },
            ].map((s) => (
              <div key={s.l} className="rounded-xl bg-secondary/40 p-3 text-center">
                <p className="font-display text-2xl font-bold">{s.v}</p>
                <p className="text-xs text-muted-foreground">{s.l}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Edit profile */}
        <form onSubmit={handleProfileSave} className="glass rounded-2xl p-6 space-y-4">
          <h2 className="font-display text-lg font-semibold">Edit profile</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="fullName">Full name</Label>
              <Input id="fullName" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="profileEmail">Email</Label>
              <Input id="profileEmail" value={email} onChange={(e) => setEmail(e.target.value)} type="email" />
            </div>
          </div>
          <Button type="submit" disabled={savingProfile}>
            {savingProfile ? "Saving..." : "Save changes"}
          </Button>
        </form>

        {/* Change password */}
        <form onSubmit={handlePasswordChange} className="glass rounded-2xl p-6 space-y-4">
          <h2 className="font-display text-lg font-semibold">Change password</h2>
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="space-y-2">
              <Label htmlFor="current">Current</Label>
              <Input id="current" name="current" type="password" required />
            </div>
            <div className="space-y-2">
              <Label htmlFor="new">New</Label>
              <Input id="new" name="new" type="password" required minLength={8} />
            </div>
            <div className="space-y-2">
              <Label htmlFor="confirm">Confirm</Label>
              <Input id="confirm" name="confirm" type="password" required />
            </div>
          </div>
          <Button type="submit" disabled={savingPw}>
            {savingPw ? "Updating..." : "Update password"}
          </Button>
        </form>

        {/* Danger zone */}
        <div className="glass rounded-2xl border border-destructive/30 p-6">
          <h2 className="font-display text-lg font-semibold text-destructive">Danger zone</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            Permanently delete your account and all data, including indexed documents.
          </p>
          <Button variant="destructive" className="mt-4" onClick={handleDeleteAccount}>
            Delete account
          </Button>
        </div>
      </div>
    </AppShell>
  );
}
