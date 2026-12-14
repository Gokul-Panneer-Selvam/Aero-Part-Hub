"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { useAdminSignIn } from "@aeroparthub/data";
import { useAdminStore } from "@aeroparthub/store";
import { ADMIN_ROLES, adminLoginSchema, type AdminRole } from "@aeroparthub/types";
import { adminHomeFor, adminSegment } from "@aeroparthub/utils";
import { PageButton } from "@/components/ui";

export default function LoginPage() {
  const router = useRouter();
  const signIn = useAdminStore((s) => s.signIn);
  const session = useAdminStore((s) => s.session);
  const signInMutation = useAdminSignIn();
  const [role, setRole] = useState<AdminRole>("Owner/Admin");
  const [error, setError] = useState("");

  useEffect(() => {
    if (session) router.replace(`/${adminSegment(adminHomeFor(session.role))}`);
  }, [session, router]);

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const parsed = adminLoginSchema.safeParse({ email: String(data.get("email")), password: String(data.get("password")) });
    if (!parsed.success) return setError("Enter a valid staff email and a password of at least 6 characters.");
    setError("");
    signInMutation.mutate({ ...parsed.data, role }, { onSuccess: signIn, onError: (e) => setError(e.message) });
  };

  return (
    <div className="za" style={{ display: "grid", placeItems: "center", minHeight: "100dvh", padding: 16 }}>
      <section className="za-auth-card" style={{ width: "min(440px, 100%)" }}>
        <img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" style={{ height: 54, width: "auto", marginBottom: 12 }} />
        <div className="za-eyebrow">Staff console</div>
        <h1>Sign in to AeroPartHub Admin</h1>
        <p className="za-subtle">Manage products, stock, orders, quotes and support.</p>
        <form className="za-auth-form" onSubmit={submit}>
          <div className="za-field"><label>Staff email</label><input name="email" type="email" required defaultValue="admin@aeroparthub.co" autoComplete="username" /></div>
          <div className="za-field"><label>Password</label><input name="password" type="password" required defaultValue="admin123" autoComplete="current-password" /></div>
          <div className="za-field"><label>Workspace role</label>
            <select value={role} onChange={(e) => setRole(e.target.value as AdminRole)}>{ADMIN_ROLES.map((r) => <option key={r}>{r}</option>)}</select>
          </div>
          {error && <div className="za-notice" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
          <PageButton primary>{signInMutation.isPending ? "Signing in…" : "Sign in"}</PageButton>
        </form>
        <div className="za-notice" style={{ marginTop: 15 }}><ShieldCheck size={14} />Demo mode: use any @aeroparthub.co email with password <strong>admin123</strong>. The role you pick decides which pages you see.</div>
      </section>
    </div>
  );
}
