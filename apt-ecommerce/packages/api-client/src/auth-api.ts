import { ApiError, type Http, type TokenPair } from "./http-core";

export type OtpChallenge = { challengeId: string; channel: string; maskedRecipient: string; expiresAt: string; resendAvailableAt: string };
export type CustomerUser = { id: string; email: string; fullName: string; emailVerified?: boolean; [k: string]: unknown };
export type StaffUser = { id: string; fullName: string; email: string; roles: string[]; permissions: string[]; navigation: { key: string; label: string }[] };
export type SessionInfo = { realm: "customer" | "staff"; expiresAt: string; user: CustomerUser | StaffUser };
export type OtpResult = { kind: "registration"; registrationToken: string } | { kind: "signedIn"; session: SessionInfo };

/** Everything the sign-in screens need. Login-style calls store the tokens themselves. */
export interface AuthApi {
  /** Sign-up step 1: email only; a code is emailed. */
  startRegistration(email: string): Promise<OtpChallenge>;
  /** Checks a code: for sign-up it returns the registration token for the next step, for passwordless login it signs in. */
  verifyOtp(challengeId: string, code: string): Promise<OtpResult>;
  resendOtp(challengeId: string): Promise<OtpChallenge>;
  completeRegistration(input: { registrationToken: string; fullName: string; password: string; remember?: boolean }): Promise<SessionInfo>;
  login(email: string, password: string, remember?: boolean): Promise<SessionInfo>;
  startLoginOtp(email: string, remember?: boolean): Promise<OtpChallenge>;
  staffLogin(email: string, password: string): Promise<SessionInfo>;
  forgotPassword(email: string, staff?: boolean): Promise<void>;
  resetPassword(token: string, newPassword: string, staff?: boolean): Promise<void>;
  /** The signed-in user, or null. */
  session(): Promise<SessionInfo | null>;
  /** Page start-up: swap the HttpOnly refresh cookie for an access token, then load the user. Null when signed out. */
  restore(): Promise<SessionInfo | null>;
  logout(): Promise<void>;
}

const toSession = (p: TokenPair & { user: SessionInfo["user"] }): SessionInfo => ({ realm: p.realm, expiresAt: p.expiresAt, user: p.user });

export function createAuthApi(http: Http): AuthApi {
  const signedIn = async (path: string, body: unknown) => {
    const pair = await http.post<TokenPair & { user: SessionInfo["user"] }>(path, body);
    await http.accept(pair);
    return toSession(pair);
  };
  return {
    async startRegistration(email) {
      return (await http.post<{ challenge: OtpChallenge }>("/auth/register", { email })).challenge;
    },
    async verifyOtp(challengeId, code) {
      const r = await http.post<(TokenPair & { user: SessionInfo["user"] }) & { registrationToken?: string }>("/auth/otp/verify", { challengeId, code });
      if (r.registrationToken) return { kind: "registration", registrationToken: r.registrationToken };
      await http.accept(r);
      return { kind: "signedIn", session: toSession(r) };
    },
    async resendOtp(challengeId) {
      return (await http.post<{ challenge: OtpChallenge }>("/auth/otp/resend", { challengeId })).challenge;
    },
    completeRegistration: (i) => signedIn("/auth/register/complete", i),
    login: (email, password, remember = false) => signedIn("/auth/login", { email, password, remember }),
    async startLoginOtp(email, remember = false) {
      return (await http.post<{ challenge: OtpChallenge }>("/auth/login/otp", { email, remember })).challenge;
    },
    staffLogin: (email, password) => signedIn("/auth/staff/login", { email, password }),
    async forgotPassword(email, staff = false) {
      await http.post(staff ? "/auth/staff/forgot" : "/auth/password/forgot", { email });
    },
    async resetPassword(token, newPassword, staff = false) {
      await http.post(staff ? "/auth/staff/reset" : "/auth/password/reset", { token, newPassword });
    },
    async session() {
      if (!http.tokens.getAccess()) return null;
      try {
        return await http.get<SessionInfo>("/auth/session");
      } catch {
        return null;
      }
    },
    async restore() {
      if (!http.tokens.getAccess() && !(await http.refresh())) return null;
      return this.session();
    },
    logout: () => http.signOut(),
  };
}

/** In-memory accounts for mock mode, with the same results and error codes as the backend (demo: arjun.m@example.in / Password@123; staff "admin123"; any six-digit code). */
export function createMockAuthApi(onSessionChange?: (session: SessionInfo | null) => void): AuthApi {
  const defaultEmail = "arjun.m@example.in";
  const defaultName = "Arjun Mehta";
  const users = new Map<string, { fullName: string; password: string }>([
    [defaultEmail, { fullName: defaultName, password: "Password@123" }],
  ]);
  const user = (email: string, fullName: string): CustomerUser => ({ id: `cus_mock_${email}`, email, fullName, emailVerified: true });
  let current: SessionInfo | null = {
    realm: "customer",
    expiresAt: new Date(Date.now() + 3_600_000).toISOString(),
    user: user(defaultEmail, defaultName),
  };
  onSessionChange?.(current);
  const sign = (u: SessionInfo["user"], realm: "customer" | "staff" = "customer"): SessionInfo => {
    current = { realm, expiresAt: new Date(Date.now() + 3_600_000).toISOString(), user: u };
    onSessionChange?.(current);
    return current;
  };
  const challenge = (email: string): OtpChallenge => ({ challengeId: `chl_mock_${email}`, channel: "email", maskedRecipient: email.replace(/^(.).*(@.*)$/, "$1***$2"), expiresAt: new Date(Date.now() + 600_000).toISOString(), resendAvailableAt: new Date(Date.now() + 30_000).toISOString() });
  const emailOf = (id: string) => id.replace("chl_mock_", "");
  return {
    async startRegistration(email) {
      if (users.has(email.toLowerCase())) throw new ApiError(409, "EMAIL_TAKEN", "An account with this email already exists. Try signing in instead.");
      return challenge(email);
    },
    async verifyOtp(challengeId, code) {
      if (!/^\d{6}$/.test(code)) throw new ApiError(422, "OTP_INVALID", "That code is not right.");
      const email = emailOf(challengeId);
      const existing = users.get(email.toLowerCase());
      if (existing) return { kind: "signedIn", session: sign(user(email, existing.fullName)) };
      return { kind: "registration", registrationToken: `reg_mock_${email}` };
    },
    async resendOtp(challengeId) {
      return challenge(emailOf(challengeId));
    },
    async completeRegistration({ registrationToken, fullName, password }) {
      const email = registrationToken.replace("reg_mock_", "");
      users.set(email.toLowerCase(), { fullName, password });
      return sign(user(email, fullName));
    },
    async login(email, password) {
      const u = users.get(email.toLowerCase());
      if (!u || u.password !== password) throw new ApiError(401, "INVALID_CREDENTIALS", "Email or password is not correct.");
      return sign(user(email, u.fullName));
    },
    async startLoginOtp(email) {
      if (!users.has(email.toLowerCase())) {
        users.set(email.toLowerCase(), { fullName: email.split("@")[0] || "Builder", password: "Password@123" });
      }
      return challenge(email);
    },
    async staffLogin(email, password) {
      if (!email.toLowerCase().endsWith("@aeroparthub.co") || password !== "admin123") throw new ApiError(401, "INVALID_CREDENTIALS", "Invalid staff email or password.");
      return sign({ id: "stf_mock", fullName: email.split("@")[0], email, roles: ["owner"], permissions: [], navigation: [] }, "staff");
    },
    async forgotPassword() {},
    async resetPassword(_token, newPassword) {
      if (newPassword.length < 8) throw new ApiError(422, "WEAK_PASSWORD", "Choose a stronger password.");
    },
    async session() {
      return current;
    },
    async restore() {
      return current;
    },
    async logout() {
      current = null;
      onSessionChange?.(null);
    },
  };
}
