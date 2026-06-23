import { Search, Bell, Moon, Sun, Globe, LogOut } from "lucide-react";
import { useTheme } from "@/providers/theme-provider";
import { useLanguage, LANGUAGES } from "@/providers/language-provider";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger,
  DropdownMenuSeparator,
} from "@/components/ui/dropdown-menu";
import { authStore } from "@/lib/auth-store";
import { authApi } from "@/lib/api";
import { useNavigate } from "@tanstack/react-router";
import { toast } from "sonner";

export function TopBar() {
  const { theme, toggle } = useTheme();
  const { language, setLanguage } = useLanguage();
  const nav = useNavigate();
  const user = authStore.getUser();
  const initials = user?.full_name?.split(" ").map((s) => s[0]).join("") ?? "?";
  const avatarUrl = user?.avatar_url ? `http://localhost:8000${user.avatar_url}` : null;

  const handleLogout = async () => {
    await authApi.logout();
    toast.success("Logged out");
    nav({ to: "/login" });
  };

  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border/60 bg-background/70 px-4 backdrop-blur-xl md:px-6">
      <div className="relative flex-1 max-w-xl">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          type="search"
          placeholder="Search documents, chats, insights..."
          className="h-10 w-full rounded-xl border border-input bg-secondary/40 pl-10 pr-4 text-sm outline-none transition-colors focus:border-primary focus:bg-background"
        />
      </div>

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon" aria-label="Language">
            <Globe className="h-[1.1rem] w-[1.1rem]" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          {LANGUAGES.map((l) => (
            <DropdownMenuItem key={l.code} onClick={() => setLanguage(l.code)}>
              <span className={language === l.code ? "font-semibold text-primary" : ""}>
                {l.native} · {l.label}
              </span>
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>

      <Button variant="ghost" size="icon" onClick={toggle} aria-label="Toggle theme">
        {theme === "dark" ? <Sun className="h-[1.1rem] w-[1.1rem]" /> : <Moon className="h-[1.1rem] w-[1.1rem]" />}
      </Button>

      <Button variant="ghost" size="icon" aria-label="Notifications" className="relative">
        <Bell className="h-[1.1rem] w-[1.1rem]" />
        <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-primary" />
      </Button>

      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <button className="flex items-center gap-2 pl-2 rounded-xl hover:bg-accent/50 px-2 py-1 transition-colors">
            {avatarUrl ? (
              <img src={avatarUrl} alt="avatar" className="h-9 w-9 rounded-full object-cover" />
            ) : (
              <div className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-primary to-primary/50 text-sm font-semibold text-primary-foreground">
                {initials}
              </div>
            )}
            <div className="hidden md:block text-left">
              <p className="text-sm font-medium leading-tight">{user?.full_name ?? "User"}</p>
              <p className="text-xs text-muted-foreground capitalize">{user?.plan ?? "free"} plan</p>
            </div>
          </button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-48">
          <DropdownMenuItem onClick={() => nav({ to: "/profile" })}>
            Profile
          </DropdownMenuItem>
          <DropdownMenuItem onClick={() => nav({ to: "/settings" })}>
            Settings
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem onClick={handleLogout} className="text-destructive focus:text-destructive">
            <LogOut className="mr-2 h-4 w-4" /> Log out
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
    </header>
  );
}
