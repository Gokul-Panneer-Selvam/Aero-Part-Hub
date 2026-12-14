import type { Metadata } from "next";
import AuthExperience from "@/features/auth/AuthExperience";

export const metadata: Metadata = { title: "Sign in" };

export default function Page() {
  return <AuthExperience />;
}
