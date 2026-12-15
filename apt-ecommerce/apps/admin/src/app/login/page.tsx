"use client";

import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, LockKeyhole, ShieldCheck } from "lucide-react";
import { useAdminSignIn, useApi } from "@aeroparthub/data";
import { useAdminStore } from "@aeroparthub/store";
import { ADMIN_ROLES, adminLoginSchema, type AdminRole } from "@aeroparthub/types";
import { adminHomeFor, adminSegment } from "@aeroparthub/utils";

export default function LoginPage() {
  const router = useRouter();
  const api = useApi();
  const signIn = useAdminStore((s) => s.signIn);
  const session = useAdminStore((s) => s.session);
  const signInMutation = useAdminSignIn();
  const [role, setRole] = useState<AdminRole>("Owner/Admin");
  const [mode, setMode] = useState<"signin" | "forgot">("signin");
  const [email, setEmail] = useState("admin@aeroparthub.co");
  const [showPassword, setShowPassword] = useState(false);
  const [notice, setNotice] = useState("");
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

  const sendReset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError("");
    try {
      await api.auth.forgotPassword(email.trim(), true);
      setNotice("If this address belongs to a staff account, password reset instructions have been sent.");
      setMode("signin");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not send reset email.");
    }
  };

  return (
    <div className="zep-admin za-auth">
      <section className="za-auth-brand">
        <div>
          <img src="/assets/aeroparthub-logo.png" alt="AeroPartHub" />
          <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: "0.14em", marginTop: 12, color: "#a8c5f1" }}>STAFF WORKSPACE</div>
        </div>
        <div>
          <h1>Intelligent systems.<br />In motion.</h1>
          <p>Operations for the teams building what’s next for India — catalogue, inventory, manual courier dispatch, and customer support.</p>
        </div>
        <small style={{ color: "#a8c5f1", fontSize: 10 }}>aeroparthub.co · Operations workspace</small>
      </section>
      <div className="za-auth-card-wrap">
        <section className="za-auth-card">
          {mode === "signin" ? (
            <>
              <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "var(--violet)", marginBottom: 6 }}>SECURE STAFF ACCESS</div>
              <h2>Sign in</h2>
              <p>Use your AeroPartHub company email and password.</p>
              <form onSubmit={submit}>
                <div className="za-field">
                  <label htmlFor="admin-email">Company email</label>
                  <input id="admin-email" name="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" />
                </div>
                <div className="za-field">
                  <label htmlFor="admin-password">Password</label>
                  <div className="za-password-wrap">
                    <input id="admin-password" name="password" type={showPassword ? "text" : "password"} required defaultValue="admin123" autoComplete="current-password" />
                    <button type="button" className="za-password-toggle" aria-label={showPassword ? "Hide password" : "Show password"} onClick={() => setShowPassword((v) => !v)}>
                      {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                    </button>
                  </div>
                </div>
                <div className="za-field">
                  <label htmlFor="admin-role">Workspace role</label>
                  <select id="admin-role" value={role} onChange={(e) => setRole(e.target.value as AdminRole)}>{ADMIN_ROLES.map((r) => <option key={r}>{r}</option>)}</select>
                </div>
                {error && <div className="za-notice" role="alert" style={{ color: "#a0494b", marginBottom: 12 }}>{error}</div>}
                {notice && <div className="za-notice" style={{ marginBottom: 12 }}>{notice}</div>}
                <button type="submit" className="za-btn primary" style={{ width: "100%" }} disabled={signInMutation.isPending}>
                  <LockKeyhole size={14} /> {signInMutation.isPending ? "Signing in…" : "Continue"}
                </button>
              </form>
              <div className="za-auth-foot">
                <button type="button" className="za-link" onClick={() => { setError(""); setMode("forgot"); }}>Forgot password?</button>
                <span style={{ color: "var(--muted)" }}>Demo pass: admin123</span>
              </div>
              <div className="za-notice" style={{ marginTop: 14, marginBottom: 0 }}>
                <ShieldCheck size={14} />
                <span>Use any @aeroparthub.co email. Your selected role scopes visible navigation modules.</span>
              </div>
            </>
          ) : (
            <>
              <div style={{ fontSize: 9, fontWeight: 700, letterSpacing: "0.14em", textTransform: "uppercase", color: "var(--violet)", marginBottom: 6 }}>ACCOUNT RECOVERY</div>
              <h2>Reset password</h2>
              <p>If the address belongs to a staff account, a reset link will be sent to your company inbox.</p>
              <form onSubmit={sendReset}>
                <div className="za-field">
                  <label htmlFor="reset-email">Company email</label>
                  <input id="reset-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@aeroparthub.co" />
                </div>
                {error && <div className="za-notice" role="alert" style={{ color: "#a0494b", marginBottom: 12 }}>{error}</div>}
                <button type="submit" className="za-btn primary" style={{ width: "100%" }}>Send reset link <ArrowRight size={14} /></button>
              </form>
              <div className="za-auth-foot">
                <button type="button" className="za-link" onClick={() => setMode("signin")}>Back to sign in</button>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
