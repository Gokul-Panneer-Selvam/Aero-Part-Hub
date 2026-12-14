"use client";

import { type FormEvent, type KeyboardEvent, type RefObject, useEffect, useRef, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { useApi } from "@aeroparthub/data";
import type { OtpChallenge } from "@aeroparthub/api-client";
import {
  AlertCircle, ArrowLeft, ArrowRight, Check, Eye, EyeOff, Mail, Smartphone, Wrench,
} from "lucide-react";

type AuthScope = "customer" | "admin";
type AuthChannel = "email" | "sms";
type FlowInfo = {
  purpose?: string;
  channel?: AuthChannel;
  maskedIdentifier?: string;
  verifiedIdentifier?: string;
  resendAvailableAt?: string | number;
  verified?: boolean;
};
type ApiError = Error & { code?: string };
type AuthConfig = { emailDelivery: boolean; smsDelivery: boolean; googleSignIn: boolean };
type DemoFlow = {
  purpose: "signup" | "login" | "password_reset";
  channel: AuthChannel;
  identifier: string;
  maskedIdentifier: string;
  resendAvailableAt: number;
  verified: boolean;
};

// Mock mode (or no API URL configured) keeps the shareable demo flow; otherwise the screens use the real backend.
const AUTH_DEMO_MODE = process.env.NEXT_PUBLIC_API_MODE === "mock" || (process.env.NEXT_PUBLIC_API_MODE !== "http" && !process.env.NEXT_PUBLIC_API_URL);
// State of the sign-up / passwordless / reset flow that is in progress (backend is email-only).
type LiveFlow = { purpose: "signup" | "login"; challenge: OtpChallenge; email: string; remember?: boolean; registrationToken?: string };
let liveFlow: LiveFlow | null = null;
let resetToken = "";
const liveFlowInfo = (): FlowInfo | null => liveFlow ? {
  purpose: liveFlow.purpose,
  channel: "email",
  maskedIdentifier: liveFlow.challenge.maskedRecipient,
  verifiedIdentifier: liveFlow.registrationToken ? liveFlow.email : undefined,
  resendAvailableAt: liveFlow.challenge.resendAvailableAt,
  verified: Boolean(liveFlow.registrationToken),
} : null;
let previewFlow: DemoFlow | null = null;
const isEmail = (value: string) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
const cleanMobile = (value: string) => value.replace(/[^\d+]/g, "");
const maskDemoIdentifier = (value: string, channel: AuthChannel) => channel === "email"
  ? `${value.slice(0, 1)}${"*".repeat(Math.max(2, value.split("@")[0].length - 1))}@${value.split("@")[1] ?? ""}`
  : `${value.slice(0, 3)}${"*".repeat(Math.max(0, value.length - 5))}${value.slice(-2)}`;
const startDemoFlow = (
  purpose: DemoFlow["purpose"],
  channel: AuthChannel,
  identifier: string,
  verified = false,
) => {
  previewFlow = {
    purpose,
    channel,
    identifier,
    maskedIdentifier: maskDemoIdentifier(identifier, channel),
    resendAvailableAt: Date.now() + 30_000,
    verified,
  };
};
const demoFlowInfo = (): FlowInfo | null => previewFlow ? {
  purpose: previewFlow.purpose,
  channel: previewFlow.channel,
  maskedIdentifier: previewFlow.maskedIdentifier,
  verifiedIdentifier: previewFlow.purpose === "signup" && previewFlow.verified ? previewFlow.identifier : undefined,
  resendAvailableAt: previewFlow.resendAvailableAt,
  verified: previewFlow.verified,
} : null;
const strengthFor = (value: string) => {
  let score = 0;
  if (value.length >= 8) score++;
  if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score++;
  if (/\d/.test(value)) score++;
  if (/[^A-Za-z0-9]/.test(value)) score++;
  return score;
};

export default function AuthExperience() {
  const location = usePathname();
  const router = useRouter();
  const auth = useApi().auth;
  const setLocation = (path: string) => router.push(path);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [success, setSuccess] = useState("");
  const [flow, setFlow] = useState<FlowInfo | null>(null);
  const [authConfig, setAuthConfig] = useState<AuthConfig | null>(null);
  const [flowLoading, setFlowLoading] = useState(false);
  const [flowSeconds, setFlowSeconds] = useState(0);
  const [identifier, setIdentifier] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [passwordStrength, setPasswordStrength] = useState(0);
  const [rememberMe, setRememberMe] = useState(false);
  const [fieldError, setFieldError] = useState("");
  const [demoDestination, setDemoDestination] = useState("/");
  const [showDemoContinue, setShowDemoContinue] = useState(false);
  const otpRefs = useRef<Array<HTMLInputElement | null>>([]);
  const passwordRef = useRef<HTMLInputElement | null>(null);
  const confirmPasswordRef = useRef<HTMLInputElement | null>(null);

  const go = (path: string) => {
    setError(null);
    setSuccess("");
    setFieldError("");
    setShowDemoContinue(false);
    setLocation(path);
  };
  const reportError = (cause: unknown) => setError(cause instanceof Error ? cause as ApiError : new Error("Something went wrong. Please try again."));
  const routeScope: AuthScope = location === "/admin/login" ? "admin" : "customer";
  const verificationRoute = location === "/signup/verify" || location === "/login/otp/verify";
  const flowRoute = verificationRoute || location === "/signup/complete-profile" || location === "/reset-password";

  useEffect(() => {
    if (AUTH_DEMO_MODE) {
      setAuthConfig({ emailDelivery: false, smsDelivery: false, googleSignIn: false });
      return;
    }
    setAuthConfig({ emailDelivery: true, smsDelivery: false, googleSignIn: false });
  }, []);

  useEffect(() => {
    if (!flowRoute) {
      setFlow(null);
      return;
    }
    if (AUTH_DEMO_MODE) {
      if (location === "/reset-password" && window.location.hash.startsWith("#token=")) {
        window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}`);
      }
      if (location === "/reset-password" && previewFlow?.purpose !== "password_reset") {
        startDemoFlow("password_reset", "email", "preview@example.test", true);
      }
      setFlow(demoFlowInfo());
      setFlowLoading(false);
      return;
    }
    // Live mode: the flow lives in this tab (challenge id from the backend); the reset link brings its token in the URL fragment.
    if (location === "/reset-password" && window.location.hash.startsWith("#token=")) {
      const token = new URLSearchParams(window.location.hash.slice(1)).get("token");
      window.history.replaceState(window.history.state, "", `${window.location.pathname}${window.location.search}`);
      if (token) resetToken = token;
    }
    if (location === "/reset-password") {
      if (!resetToken) reportError(Object.assign(new Error("This recovery link is invalid or expired. Start again."), { code: "RESET_LINK_INVALID" }));
      setFlow({ purpose: "password_reset", channel: "email", verified: true });
      return;
    }
    if (!liveFlow) {
      reportError(Object.assign(new Error("Your verification session has ended. Start again."), { code: "FLOW_MISSING" }));
      return;
    }
    setFlow(liveFlowInfo());
  }, [location, flowRoute]);

  useEffect(() => {
    if (location !== "/login" && location !== "/admin/login") return;
    const errorCode = new URLSearchParams(window.location.search).get("authError");
    if (!errorCode) return;
    const messages: Record<string, string> = {
      GOOGLE_STATE_INVALID: "Google sign-in could not be verified. Please try again.",
      GOOGLE_NOT_CONFIGURED: "Google sign-in isn’t set up yet.",
      GOOGLE_SIGNIN_FAILED: "Google sign-in didn’t complete. Please try again.",
      GOOGLE_EMAIL_UNVERIFIED: "Your Google account needs a verified email address.",
      ACCOUNT_LINK_REQUIRED: "An account already uses this email. Sign in first before linking Google.",
    };
    setError(Object.assign(new Error(messages[errorCode] ?? "Sign-in could not be completed."), { code: errorCode }));
    const cleanUrl = `${window.location.pathname}${window.location.hash}`;
    window.history.replaceState(window.history.state, "", cleanUrl);
  }, [location]);

  useEffect(() => {
    if (!flow?.resendAvailableAt) { setFlowSeconds(0); return; }
    const update = () => {
      const availableAt = typeof flow.resendAvailableAt === "number"
        ? flow.resendAvailableAt
        : Date.parse(flow.resendAvailableAt as string);
      setFlowSeconds(Number.isFinite(availableAt) ? Math.max(0, Math.ceil((availableAt - Date.now()) / 1000)) : 0);
    };
    update();
    const timer = window.setInterval(update, 1000);
    return () => window.clearInterval(timer);
  }, [flow?.resendAvailableAt]);

  const onIdentifierSubmit = async (event: FormEvent<HTMLFormElement>, channel: AuthChannel) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const data = new FormData(event.currentTarget);
    const rawValue = String(data.get("identifier") ?? "").trim();
    const countryCode = String(data.get("countryCode") ?? "+91");
    const value = channel === "sms"
      ? (rawValue.startsWith("+") ? cleanMobile(rawValue) : `${countryCode}${cleanMobile(rawValue)}`)
      : rawValue;
    const valid = channel === "email" ? isEmail(value) : /^\+?\d{10,15}$/.test(cleanMobile(value));
    if (!AUTH_DEMO_MODE && !valid) {
      setFieldError(channel === "email" ? "Enter a valid email address." : "Enter a valid mobile number, including country code if needed.");
      return;
    }
    if (AUTH_DEMO_MODE) {
      setIdentifier(value);
      startDemoFlow("signup", channel, value);
      setLocation("/signup/verify");
      return;
    }
    if (channel === "sms") { setFieldError("Mobile sign-up isn’t available yet. Please use your email address."); return; }
    setBusy(true);
    try {
      const challenge = await auth.startRegistration(value);
      liveFlow = { purpose: "signup", challenge, email: value };
      setIdentifier(value);
      setFlow(null);
      setLocation("/signup/verify");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const onLoginSubmit = async (event: FormEvent<HTMLFormElement>, scope: AuthScope) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const data = new FormData(event.currentTarget);
    const value = String(data.get("identifier") ?? "").trim();
    const password = String(data.get("password") ?? "");
    if (!value) { setFieldError("Enter your email or mobile number."); return; }
    if (!password) { setFieldError("Enter your password."); return; }
    if (AUTH_DEMO_MODE) {
      setDemoDestination(scope === "admin" ? "/admin/" : "/");
      setShowDemoContinue(true);
      setSuccess("Demo sign-in accepted. No account was authenticated or saved.");
      return;
    }
    if (!isEmail(value)) { setFieldError("Sign in with your email address."); return; }
    setBusy(true);
    try {
      const remember = data.get("rememberMe") === "on";
      if (scope === "admin") await auth.staffLogin(value, password);
      else await auth.login(value, password, remember);
      window.location.assign("/");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const startLoginOtp = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const value = String(new FormData(event.currentTarget).get("identifier") ?? "").trim();
    if (!value) { setFieldError("Enter your email or mobile number."); return; }
    if (AUTH_DEMO_MODE) {
      setIdentifier(value);
      startDemoFlow("login", isEmail(value) ? "email" : "sms", value);
      setLocation("/login/otp/verify");
      return;
    }
    if (!isEmail(value)) { setFieldError("Enter the email address on your account."); return; }
    setBusy(true);
    try {
      const challenge = await auth.startLoginOtp(value);
      liveFlow = { purpose: "login", challenge, email: value };
      setIdentifier(value);
      setLocation("/login/otp/verify");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const verifyCode = async (event: FormEvent<HTMLFormElement>, purpose: "signup" | "login" | "password_reset") => {
    event.preventDefault();
    setError(null); setFieldError("");
    const formData = new FormData(event.currentTarget);
    const code = formData.getAll("otp").join("");
    if (!/^\d{6}$/.test(code)) { setFieldError("Enter all six digits of your code."); return; }
    if (AUTH_DEMO_MODE) {
      if (!previewFlow || previewFlow.purpose !== purpose) {
        setError(Object.assign(new Error("Start the demo verification step again."), { code: "DEMO_FLOW_MISSING" }));
        return;
      }
      if (purpose === "signup") {
        previewFlow = { ...previewFlow, verified: true, resendAvailableAt: Date.now() + 15 * 60 * 1000 };
        setLocation("/signup/complete-profile");
      } else if (purpose === "password_reset") {
        previewFlow = { ...previewFlow, verified: true, resendAvailableAt: Date.now() + 15 * 60 * 1000 };
        setLocation("/reset-password");
      } else {
        setDemoDestination("/");
        setShowDemoContinue(true);
        setSuccess("Demo sign-in accepted. No account was authenticated or saved.");
      }
      return;
    }
    if (!liveFlow) { reportError(Object.assign(new Error("Your verification session has ended. Start again."), { code: "FLOW_MISSING" })); return; }
    setBusy(true);
    try {
      const result = await auth.verifyOtp(liveFlow.challenge.challengeId, code);
      if (result.kind === "registration") {
        liveFlow = { ...liveFlow, registrationToken: result.registrationToken };
        setLocation("/signup/complete-profile");
      } else {
        liveFlow = null;
        window.location.assign("/");
      }
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const resendCode = async () => {
    if (busy) return;
    setError(null); setSuccess(""); setBusy(true);
    try {
      if (AUTH_DEMO_MODE) {
        if (!previewFlow) throw new Error("Start the demo verification step again.");
        previewFlow = { ...previewFlow, resendAvailableAt: Date.now() + 30_000, verified: false };
        setFlow(demoFlowInfo());
        otpRefs.current.forEach((input) => { if (input) input.value = ""; });
        otpRefs.current[0]?.focus();
        setSuccess("Demo code refreshed. Enter any six digits to continue.");
        return;
      }
      if (!liveFlow) throw new Error("Your verification session has ended. Start again.");
      liveFlow = { ...liveFlow, challenge: await auth.resendOtp(liveFlow.challenge.challengeId) };
      setFlow(liveFlowInfo());
      otpRefs.current.forEach((input) => { if (input) input.value = ""; });
      otpRefs.current[0]?.focus();
      setSuccess("A new code has been requested.");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const completeProfile = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const data = new FormData(event.currentTarget);
    const fullName = String(data.get("fullName") ?? "").trim();
    const password = String(data.get("password") ?? "");
    const confirmPassword = String(data.get("confirmPassword") ?? "");
    if (!AUTH_DEMO_MODE && fullName.length < 2) { setFieldError("Enter your full name."); return; }
    if (!AUTH_DEMO_MODE && (password.length < 8 || !/[A-Z]/.test(password) || !/\d/.test(password) || !/[^A-Za-z0-9]/.test(password))) {
      setFieldError("Use 8 or more characters, including an uppercase letter, a number, and a special character.");
      return;
    }
    if (!AUTH_DEMO_MODE && password !== confirmPassword) { setFieldError("Those passwords don’t match."); return; }
    if (AUTH_DEMO_MODE) {
      setDemoDestination("/");
      setSuccess("Demo profile complete. No account was created or saved.");
      return;
    }
    setBusy(true);
    try {
      if (!liveFlow?.registrationToken) throw new Error("Verify your email first.");
      await auth.completeRegistration({ registrationToken: liveFlow.registrationToken, fullName, password });
      liveFlow = null;
      window.location.assign("/");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const requestPasswordReset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const value = String(new FormData(event.currentTarget).get("identifier") ?? "").trim();
    if (!AUTH_DEMO_MODE && (!value || (!isEmail(value) && !/^\+?\d{10,15}$/.test(cleanMobile(value))))) {
      setFieldError("Enter the email address or mobile number on your account.");
      return;
    }
    if (AUTH_DEMO_MODE) {
      setShowDemoContinue(false);
      setIdentifier(value);
      const channel: AuthChannel = isEmail(value) ? "email" : "sms";
      startDemoFlow("password_reset", channel, value, channel === "email");
      if (channel === "email") setLocation("/reset-password");
      else setLocation("/login/otp/verify");
      return;
    }
    setBusy(true);
    try {
      if (!isEmail(value)) { setFieldError("Enter the email address on your account."); return; }
      await auth.forgotPassword(value, routeScope === "admin");
      setIdentifier(value);
      setSuccess("If an account matches, password reset instructions have been sent.");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const resetPassword = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setError(null); setFieldError("");
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password") ?? "");
    const confirmation = String(data.get("confirmPassword") ?? "");
    if (!AUTH_DEMO_MODE && (password.length < 8 || !/[A-Z]/.test(password) || !/\d/.test(password) || !/[^A-Za-z0-9]/.test(password))) {
      setFieldError("Use 8 or more characters, including an uppercase letter, a number, and a special character.");
      return;
    }
    if (!AUTH_DEMO_MODE && password !== confirmation) { setFieldError("Those passwords don’t match."); return; }
    if (AUTH_DEMO_MODE) {
      setSuccess("Demo password updated for this preview only. Nothing was saved.");
      return;
    }
    setBusy(true);
    try {
      await auth.resetPassword(resetToken, password, routeScope === "admin");
      resetToken = "";
      setSuccess("Your password has been updated. Sign in with your new password.");
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const googleSignIn = async () => {
    if (AUTH_DEMO_MODE) {
      setDemoDestination(routeScope === "admin" ? "/admin/" : "/");
      setShowDemoContinue(true);
      setSuccess("Google sign-in is simulated in this preview. No account was authenticated.");
      return;
    }
    setError(null); setBusy(true);
    try {
      throw Object.assign(new Error("Google sign-in is not configured yet."), { code: "PROVIDER_NOT_CONFIGURED" });
    } catch (cause) { reportError(cause); }
    finally { setBusy(false); }
  };

  const errorBlock = error && (
    <div className={`zep-auth-alert ${error.code === "PROVIDER_NOT_CONFIGURED" ? "" : "error"}`} role="alert">
      <AlertCircle size={17} aria-hidden="true" />
      <span>{error.code === "PROVIDER_NOT_CONFIGURED"
      ? error.message
        : error.message}</span>
    </div>
  );
  const successBlock = success && <div className="zep-auth-alert success" role="status"><Check size={17} aria-hidden="true" /><span>{success}</span></div>;
  const formError = fieldError && <p className="zep-auth-field-error" role="alert">{fieldError}</p>;
  const setupNote = AUTH_DEMO_MODE
    ? null
    : location === "/signup" && authConfig && (!authConfig.emailDelivery || !authConfig.smsDelivery || !authConfig.googleSignIn)
      ? <div className="zep-auth-alert" role="status"><AlertCircle size={17} aria-hidden="true" /><span>Some sign-up methods are not enabled yet. Email, SMS, and Google sign-in need their provider settings before verification can complete.</span></div>
      : location === "/signup/email" && authConfig?.emailDelivery === false
        ? <div className="zep-auth-alert" role="status"><AlertCircle size={17} aria-hidden="true" /><span>Email verification is not configured yet. You can preview this form, but a code cannot be sent.</span></div>
        : location === "/signup/mobile" && authConfig?.smsDelivery === false
          ? <div className="zep-auth-alert" role="status"><AlertCircle size={17} aria-hidden="true" /><span>SMS verification is not configured yet. You can preview this form, but a code cannot be sent.</span></div>
          : null;
  const submitButton = (label: string) => (
    <button className="zep-auth-button" type="submit" disabled={busy}>
      {busy ? <><span className="zep-auth-spinner" aria-hidden="true" /> Working…</> : <>{label}<ArrowRight size={17} aria-hidden="true" /></>}
    </button>
  );
  const passwordField = (name: string, label: string, placeholder: string, ref?: RefObject<HTMLInputElement | null>, onChange?: (value: string) => void) => (
    <div className="zep-auth-field">
      <label htmlFor={`zep-${name}`}>{label}</label>
      <div className="zep-auth-input-wrap">
        <input
          ref={ref}
          className="zep-auth-input has-toggle"
          id={`zep-${name}`}
          name={name}
          type={name === "confirmPassword" ? (showConfirmPassword ? "text" : "password") : (showPassword ? "text" : "password")}
           autoComplete={name === "confirmPassword" || (location !== "/login" && location !== "/admin/login") ? "new-password" : "current-password"}
          placeholder={placeholder}
          onChange={onChange ? (event) => onChange(event.currentTarget.value) : undefined}
          aria-invalid={Boolean(fieldError)}
        />
        <button
          className="zep-auth-password-toggle"
          type="button"
          aria-label={(name === "confirmPassword" ? showConfirmPassword : showPassword) ? "Hide password" : "Show password"}
          onClick={() => name === "confirmPassword" ? setShowConfirmPassword((value) => !value) : setShowPassword((value) => !value)}
        >
          {(name === "confirmPassword" ? showConfirmPassword : showPassword) ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </div>
    </div>
  );

  const renderOtp = (purpose: "signup" | "login" | "password_reset") => {
    const title = purpose === "signup" ? "Verify your details" : purpose === "password_reset" ? "Confirm it’s you" : "Check your messages";
    const channelName = flow?.channel === "sms" ? "mobile" : flow?.channel === "email" ? "email" : "contact";
    return (
      <>
        <button className="zep-auth-text-button zep-auth-back" type="button" onClick={() => go(purpose === "signup" ? "/signup" : purpose === "password_reset" ? "/forgot-password" : "/login/otp")}><ArrowLeft size={15} /> Back</button>
        <p className="zep-auth-eyebrow">{purpose === "signup" ? "One quick check" : purpose === "password_reset" ? "Password recovery" : "Secure sign-in"}</p>
        <h2>{title}</h2>
        <p className="zep-auth-intro">{flow?.maskedIdentifier
          ? <>We sent a six-digit code to your {channelName} <strong>{flow.maskedIdentifier}</strong>.</>
          : flowLoading ? "Checking your verification request…" : "Enter the six-digit code we sent to your contact details."}</p>
        {errorBlock}{successBlock}
        {!success && <form className="zep-auth-form" onSubmit={(event) => void verifyCode(event, purpose)} noValidate>
          <div className="zep-auth-field">
            <label htmlFor="zep-otp-0">6-digit verification code</label>
            <div className="zep-auth-otp" role="group" aria-label="Six-digit verification code">
              {Array.from({ length: 6 }, (_, index) => (
                <input
                  key={index}
                  ref={(node) => { otpRefs.current[index] = node; }}
                  id={`zep-otp-${index}`}
                  name="otp"
                  type="text"
                  inputMode="numeric"
                  autoComplete={index === 0 ? "one-time-code" : "off"}
                  autoFocus={index === 0}
                  maxLength={1}
                  aria-label={`Digit ${index + 1} of 6`}
                  aria-invalid={Boolean(fieldError)}
                  onChange={(event) => {
                    const entered = event.currentTarget.value.replace(/\D/g, "").slice(-1);
                    event.currentTarget.value = entered;
                    if (entered && index < 5) otpRefs.current[index + 1]?.focus();
                  }}
                  onKeyDown={(event: KeyboardEvent<HTMLInputElement>) => {
                    if (event.key === "Backspace" && !event.currentTarget.value && index > 0) otpRefs.current[index - 1]?.focus();
                    if (event.key === "ArrowLeft" && index > 0) otpRefs.current[index - 1]?.focus();
                    if (event.key === "ArrowRight" && index < 5) otpRefs.current[index + 1]?.focus();
                  }}
                  onPaste={(event) => {
                    event.preventDefault();
                    const digits = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, 6);
                    digits.split("").forEach((digit, digitIndex) => {
                      if (otpRefs.current[digitIndex]) otpRefs.current[digitIndex]!.value = digit;
                    });
                    otpRefs.current[Math.min(digits.length, 5)]?.focus();
                  }}
                />
              ))}
            </div>
            {formError}
          </div>
          {submitButton(purpose === "signup" ? "Verify code" : purpose === "password_reset" ? "Verify and continue" : "Verify and sign in")}
          <div className="zep-auth-resend">
            <span>{flowSeconds > 0 ? `Request a new code in ${flowSeconds}s` : "Didn’t get a code?"}</span>
            {flowSeconds === 0 && <button className="zep-auth-text-button" type="button" onClick={() => void resendCode()} disabled={busy || !flow}>Resend code</button>}
          </div>
        </form>}
      </>
    );
  };

  let content;
  if (showDemoContinue && success) {
    content = (
      <div className="zep-auth-card">
        <div className="zep-auth-complete-icon"><Check size={25} /></div>
        <p className="zep-auth-eyebrow">Preview sign-in complete</p>
        <h2>You’re in demo mode.</h2>
        <p className="zep-auth-intro">{success}</p>
        <button className="zep-auth-button" type="button" onClick={() => window.location.assign(demoDestination)}>
          {demoDestination.startsWith("/admin") ? "Open admin demo" : "Continue to shop demo"} <ArrowRight size={17} />
        </button>
      </div>
    );
  } else if (success && (location === "/signup/complete-profile" || location === "/reset-password")) {
    content = (
      <div className="zep-auth-card">
        <div className="zep-auth-complete-icon"><Check size={25} /></div>
        <p className="zep-auth-eyebrow">All set</p>
        <h2>{location === "/signup/complete-profile" ? "Welcome to the build." : "Password updated."}</h2>
        <p className="zep-auth-intro">{success}</p>
        <button className="zep-auth-button" type="button" onClick={() => AUTH_DEMO_MODE && location === "/signup/complete-profile" ? window.location.assign("/") : go("/login")}>{AUTH_DEMO_MODE && location === "/signup/complete-profile" ? "Continue to shop demo" : "Go to sign in"} <ArrowRight size={17} /></button>
      </div>
    );
  } else if (location === "/signup") {
    content = (
      <div className="zep-auth-card">
        <p className="zep-auth-eyebrow">Make something fly</p>
        <h2>Create your account</h2>
        <p className="zep-auth-intro">Choose where we should send your verification code.</p>
        {setupNote}{errorBlock}
        <div className="zep-auth-methods">
          <button className="zep-auth-method" type="button" onClick={() => go("/signup/email")}><span><Mail size={17} /></span><strong>Continue with email</strong></button>
          <button className="zep-auth-method" type="button" onClick={() => go("/signup/mobile")}><span><Smartphone size={17} /></span><strong>Continue with mobile</strong></button>
        </div>
        <div className="zep-auth-divider">or</div>
        <button className="zep-auth-button secondary" type="button" onClick={() => void googleSignIn()} disabled={busy}><span style={{ fontWeight: 700 }}>G</span> Continue with Google</button>
        <p className="zep-auth-foot">Already building with us? <button className="zep-auth-text-button" type="button" onClick={() => go("/login")}>Sign in</button></p>
        <p className="zep-auth-legal">By continuing, you agree to our <a href="/policies">Terms</a> and <a href="/policies">Privacy Policy</a>.</p>
      </div>
    );
  } else if (location === "/signup/email" || location === "/signup/mobile") {
    const channel: AuthChannel = location.endsWith("email") ? "email" : "sms";
    const label = channel === "email" ? "Email address" : "Mobile number";
    content = (
      <div className="zep-auth-card">
        <button className="zep-auth-text-button zep-auth-back" type="button" onClick={() => go("/signup")}><ArrowLeft size={15} /> All sign-up options</button>
        <p className="zep-auth-eyebrow">Create your account</p>
        <h2>Start with your {channel === "email" ? "email" : "mobile"}</h2>
        <p className="zep-auth-intro">We’ll send a one-time code to make sure it’s yours.</p>
        {setupNote}{errorBlock}
        <form className="zep-auth-form" onSubmit={(event) => void onIdentifierSubmit(event, channel)} noValidate>
          <div className="zep-auth-field">
            <label htmlFor="zep-identifier">{label}</label>
            {channel === "email"
              ? <input className="zep-auth-input" id="zep-identifier" name="identifier" type="email" inputMode="email" autoComplete="email" placeholder="you@example.com" defaultValue={identifier} aria-invalid={Boolean(fieldError)} />
              : <div className="zep-auth-phone-row"><select className="zep-auth-input zep-auth-country-code" name="countryCode" aria-label="Country calling code" defaultValue="+91"><option value="+91">India +91</option><option value="+1">US/Canada +1</option><option value="+44">UK +44</option><option value="+61">Australia +61</option></select><input className="zep-auth-input" id="zep-identifier" name="identifier" type="tel" inputMode="tel" autoComplete="tel-national" placeholder="98765 43210" defaultValue={identifier.startsWith("+") ? identifier.replace(/^\+\d{1,3}/, "") : identifier} aria-invalid={Boolean(fieldError)} /> </div>}
            {formError}
          </div>
          {submitButton("Send verification code")}
        </form>
        <p className="zep-auth-foot">Already have an account? <button className="zep-auth-text-button" type="button" onClick={() => go("/login")}>Sign in</button></p>
      </div>
    );
  } else if (location === "/signup/verify") {
    content = <div className="zep-auth-card">{renderOtp("signup")}</div>;
  } else if (location === "/signup/complete-profile") {
    content = (
        <div className="zep-auth-card">
          <p className="zep-auth-eyebrow">Last step</p><h2>Make it yours</h2>
          <p className="zep-auth-intro">Add your name and create a password for your AeroPartHub account.</p>
          {flow?.purpose === "signup" && flow.verified && <div className="zep-auth-verified"><Check size={15} /><span>Verified {flow.channel === "sms" ? "mobile" : "email"}<strong>{flow.verifiedIdentifier ?? flow.maskedIdentifier}</strong></span></div>}
          {flowLoading && <p className="zep-auth-intro">Checking your verified details…</p>}
          {errorBlock}{successBlock}
          {flow?.purpose === "signup" && flow.verified && <form className="zep-auth-form" onSubmit={(event) => void completeProfile(event)} noValidate>
          <div className="zep-auth-field"><label htmlFor="zep-fullName">Full name</label><input className="zep-auth-input" id="zep-fullName" name="fullName" autoComplete="name" placeholder="Your name" aria-invalid={Boolean(fieldError)} />{formError}</div>
          {passwordField("password", "Create password", "At least 8 characters", passwordRef, (value) => setPasswordStrength(strengthFor(value)))}
          <div className="zep-auth-strength" aria-label={`Password strength ${passwordStrength} of 4`}>
            <div className="zep-auth-strength-track">{[1, 2, 3, 4].map((item) => <i key={item} className={passwordStrength >= item ? "on" : ""} />)}</div>
            <span>{["Add a password", "Getting started", "Fair", "Good", "Strong"][passwordStrength]}</span>
          </div>
          {passwordField("confirmPassword", "Confirm password", "Enter it again", confirmPasswordRef)}
            <ul className="zep-auth-password-rules"><li>At least 8 characters</li><li>One uppercase letter</li><li>One number</li><li>One special character</li></ul>
          {submitButton("Create account")}
          </form>}
          {!flowLoading && (!flow || flow.purpose !== "signup" || !flow.verified) && <button className="zep-auth-text-button" type="button" onClick={() => go("/signup")}>Restart sign-up</button>}
      </div>
    );
  } else if (location === "/login/otp") {
    content = (
      <div className="zep-auth-card">
        <button className="zep-auth-text-button zep-auth-back" type="button" onClick={() => go("/login")}><ArrowLeft size={15} /> Back to password sign-in</button>
        <p className="zep-auth-eyebrow">Password-free sign-in</p><h2>Get a one-time code</h2>
        <p className="zep-auth-intro">We’ll send a secure sign-in code to your email or mobile number.</p>{errorBlock}
        <form className="zep-auth-form" onSubmit={(event) => void startLoginOtp(event)} noValidate>
          <div className="zep-auth-field"><label htmlFor="zep-identifier">Email or mobile number</label><input className="zep-auth-input" id="zep-identifier" name="identifier" autoComplete="username" placeholder="you@example.com or +91 98765 43210" defaultValue={identifier} aria-invalid={Boolean(fieldError)} />{formError}</div>
          {submitButton("Send sign-in code")}
        </form>
      </div>
    );
  } else if (location === "/login/otp/verify") {
    content = <div className="zep-auth-card">{renderOtp(flow?.purpose === "password_reset" ? "password_reset" : "login")}</div>;
  } else if (location === "/forgot-password") {
    content = (
      <div className="zep-auth-card">
        <button className="zep-auth-text-button zep-auth-back" type="button" onClick={() => go("/login")}><ArrowLeft size={15} /> Back to sign in</button>
        <p className="zep-auth-eyebrow">Account recovery</p><h2>Forgot your password?</h2>
        <p className="zep-auth-intro">Enter the email or mobile number linked to your account. We’ll send reset instructions if it matches.</p>
        {errorBlock}{successBlock}
        {!success && <form className="zep-auth-form" onSubmit={(event) => void requestPasswordReset(event)} noValidate>
          <div className="zep-auth-field"><label htmlFor="zep-identifier">Email or mobile number</label><input className="zep-auth-input" id="zep-identifier" name="identifier" autoComplete="username" defaultValue={identifier} placeholder="you@example.com or +91 98765 43210" aria-invalid={Boolean(fieldError)} />{formError}</div>
          {submitButton("Send reset instructions")}
        </form>}
      </div>
    );
  } else if (location === "/reset-password") {
    content = (
      <div className="zep-auth-card">
        <button className="zep-auth-text-button zep-auth-back" type="button" onClick={() => go("/login")}><ArrowLeft size={15} /> Back to sign in</button>
        <p className="zep-auth-eyebrow">Account recovery</p><h2>Choose a new password</h2>
        <p className="zep-auth-intro">Use at least eight characters. Your new password replaces the old one.</p>{errorBlock}{successBlock}
        {flowLoading && <p className="zep-auth-intro">Checking your recovery request…</p>}
        {flow?.purpose === "password_reset" && flow.verified && <form className="zep-auth-form" onSubmit={(event) => void resetPassword(event)} noValidate>
          {passwordField("password", "New password", "At least 8 characters", passwordRef, (value) => setPasswordStrength(strengthFor(value)))}
          <div className="zep-auth-strength" aria-label={`Password strength ${passwordStrength} of 4`}><div className="zep-auth-strength-track">{[1, 2, 3, 4].map((item) => <i key={item} className={passwordStrength >= item ? "on" : ""} />)}</div><span>{["Add a password", "Getting started", "Fair", "Good", "Strong"][passwordStrength]}</span></div>
          {passwordField("confirmPassword", "Confirm new password", "Enter it again", confirmPasswordRef)}
          <ul className="zep-auth-password-rules"><li>At least 8 characters</li><li>One uppercase letter</li><li>One number</li><li>One special character</li></ul>
          {formError}
          {!success && submitButton("Update password")}
        </form>}
        {!flowLoading && (!flow || flow.purpose !== "password_reset" || !flow.verified) && <button className="zep-auth-text-button" type="button" onClick={() => go("/forgot-password")}>Start password recovery</button>}
      </div>
    );
  } else {
    const isAdmin = routeScope === "admin";
    content = (
      <div className="zep-auth-card">
        <p className="zep-auth-eyebrow">{isAdmin ? "AeroPartHub team access" : "Good to have you back"}</p>
        <h2>{isAdmin ? "Admin sign in" : "Sign in to AeroPartHub"}</h2>
        <p className="zep-auth-intro">{isAdmin ? "Use your team credentials to manage the workshop." : "Pick up where your next build begins."}</p>
        {errorBlock}{successBlock}
        {!success && <form className="zep-auth-form" onSubmit={(event) => void onLoginSubmit(event, isAdmin ? "admin" : "customer")} noValidate>
          <div className="zep-auth-field"><label htmlFor="zep-identifier">{isAdmin ? "Email address" : "Email or mobile number"}</label><input className="zep-auth-input" id="zep-identifier" name="identifier" type={isAdmin ? "email" : "text"} inputMode={isAdmin ? "email" : "text"} autoComplete="username" placeholder={isAdmin ? "you@aeroparthub.co" : "you@example.com or +91 98765 43210"} defaultValue={identifier} aria-invalid={Boolean(fieldError)} />{fieldError && <p className="zep-auth-field-error" role="alert">{fieldError}</p>}</div>
          {passwordField("password", "Password", "Enter your password")}
          <div className="zep-auth-row">
            <label className="zep-auth-check"><input type="checkbox" name="rememberMe" checked={rememberMe} onChange={(event) => setRememberMe(event.currentTarget.checked)} /> Keep me signed in</label>
            <button className="zep-auth-text-button" type="button" onClick={() => go("/forgot-password")}>Forgot password?</button>
          </div>
          {submitButton("Sign in")}
        </form>}
        {!isAdmin && !success && <>
          <div className="zep-auth-divider">or</div>
          <button className="zep-auth-button secondary" type="button" onClick={() => void googleSignIn()} disabled={busy}><span style={{ fontWeight: 700 }}>G</span> Continue with Google</button>
          <p className="zep-auth-foot">Prefer a one-time code? <button className="zep-auth-text-button" type="button" onClick={() => go("/login/otp")}>Sign in with code</button></p>
          <p className="zep-auth-foot">New to the workshop? <button className="zep-auth-text-button" type="button" onClick={() => go("/signup")}>Create an account</button></p>
        </>}
        {isAdmin && !success && <p className="zep-auth-legal">Authorized AeroPartHub team members only.</p>}
      </div>
    );
  }

  return (
    <main className="zep-auth">
      <aside className="zep-auth-brand" aria-label="About AeroPartHub">
        <img className="zep-auth-logo" src="/assets/aeroparthub-logo.png" alt="AeroPartHub" />
        <div className="zep-auth-brand-copy">
          <p className="zep-auth-kicker">Parts for curious builders</p>
          <h1>Ideas take flight here.</h1>
          <p>Motors, frames, electronics and the know-how to turn your next build into something real.</p>
        </div>
        <div className="zep-auth-brand-bottom">
          <span className="zep-auth-trust"><span className="zep-auth-trust-mark"><Wrench size={13} /></span>Built for the workshop</span>
          <span>India · Est. for builders</span>
        </div>
      </aside>
      <section key={location} className="zep-auth-main">
        <div className="zep-auth-mobile-brand"><img src="/assets/aeroparthub-logo.png" alt="" /><span>AEROPARTHUB</span></div>
        {AUTH_DEMO_MODE && <div className="zep-auth-demo-banner" role="status"><strong>Demo preview</strong><span>Use dummy details. Any six-digit code continues; no account, message, or password change is saved.</span></div>}
        {content}
      </section>
    </main>
  );
}
