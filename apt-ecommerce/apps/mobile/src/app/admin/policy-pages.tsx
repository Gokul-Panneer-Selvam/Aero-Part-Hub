import { useState } from "react";
import { usePolicies, useSavePolicy } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, Chips, Field } from "@/components/admin-chrome";
import { Button, Empty } from "@/components/ui";

export default function PolicyPages() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: policies, isLoading } = usePolicies();
  const save = useSavePolicy();
  const [active, setActive] = useState("DGCA");
  const [draft, setDraft] = useState<{ key: string; title: string; summary: string; details: string } | null>(null);

  if (isLoading || !policies) return <AdminScroll><Empty icon="loader" title="Loading policies…" /></AdminScroll>;
  const key = policies[active] ? active : Object.keys(policies)[0];
  const p = policies[key];
  const cur = draft && draft.key === key ? draft : { key, title: p.title, summary: p.summary, details: p.details.join("\n") };
  const submit = () => {
    const details = cur.details.split("\n").map((l) => l.trim()).filter(Boolean);
    if (!cur.title.trim() || !cur.summary.trim() || !details.length) return showToast("A policy needs a title, a summary and at least one point.");
    save.mutate({ key, policy: { title: cur.title.trim(), summary: cur.summary.trim(), details } }, { onSuccess: () => { setDraft(null); showToast("Policy page published to the storefront."); } });
  };

  return (
    <AdminScroll>
      <AdminHeading title="Store settings · Policy pages" subtitle="Edit the customer-facing policy and compliance pages." />
      <Chips options={Object.keys(policies).map((k) => ({ value: k, label: k === "DGCA" ? "Drone / DGCA" : k }))} value={key} onChange={(k) => { setActive(k); setDraft(null); }} />
      <AdminCard title={p.title}>
        <Field label="Page title"><AdminInput value={cur.title} onChangeText={(v) => setDraft({ ...cur, title: v })} /></Field>
        <Field label="Summary"><AdminInput multiline value={cur.summary} onChangeText={(v) => setDraft({ ...cur, summary: v })} /></Field>
        <Field label="Points · one per line"><AdminInput multiline style={{ height: 160 }} value={cur.details} onChangeText={(v) => setDraft({ ...cur, details: v })} /></Field>
        <Button label="Publish changes" icon="check" onPress={submit} disabled={save.isPending} />
      </AdminCard>
    </AdminScroll>
  );
}
