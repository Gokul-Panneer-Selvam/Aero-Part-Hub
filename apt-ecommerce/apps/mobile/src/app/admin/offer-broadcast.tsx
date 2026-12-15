import { useState } from "react";
import { View } from "react-native";
import { useBroadcasts, useSendBroadcast } from "@aeroparthub/data";
import { colors } from "@aeroparthub/design-tokens";
import { useUiStore } from "@aeroparthub/store";
import type { BroadcastChannel } from "@aeroparthub/types";
import { AdminCard, AdminHeading, AdminInput, AdminScroll, Chips, Field, ListRow } from "@/components/admin-chrome";
import { Text } from "@/components/text";
import { Button } from "@/components/ui";

const AUDIENCES = ["All customers", "Business buyers", "Abandoned-cart customers"];

export default function OfferBroadcast() {
  const showToast = useUiStore((s) => s.showToast);
  const { data: history = [] } = useBroadcasts();
  const send = useSendBroadcast();
  const [channel, setChannel] = useState<BroadcastChannel>("email");
  const [audience, setAudience] = useState(AUDIENCES[0]);
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const submit = () => {
    if (!subject.trim() || !message.trim()) return showToast("Add a subject and a message.");
    send.mutate({ channel, audience, subject: subject.trim(), message: message.trim() }, { onSuccess: (r) => { showToast(`Broadcast sent to ${r.recipients} recipient(s).`); setSubject(""); setMessage(""); } });
  };
  return (
    <AdminScroll>
      <AdminHeading title="Offer broadcast" subtitle="Send an offer to customers by email or push notification." />
      <AdminCard title="Compose">
        <Field label="Channel"><Chips options={[{ value: "email", label: "Email" }, { value: "push", label: "Push" }]} value={channel} onChange={(v) => setChannel(v as BroadcastChannel)} /></Field>
        <Field label="Audience"><Chips options={AUDIENCES.map((a) => ({ value: a, label: a }))} value={audience} onChange={setAudience} /></Field>
        <Field label="Subject"><AdminInput value={subject} onChangeText={setSubject} placeholder="This week’s battery deals" /></Field>
        <Field label="Message"><AdminInput multiline value={message} onChangeText={setMessage} placeholder="Write the offer…" /></Field>
        <Button label="Send broadcast" icon="send" onPress={submit} disabled={send.isPending} />
      </AdminCard>
      <AdminCard title="Message preview" subtitle={`${channel === "email" ? "Email" : "Push"} · ${audience}`}>
        <Text style={{ fontWeight: "700", color: colors.ink, fontSize: 15 }}>{subject || "Subject appears here"}</Text>
        <Text style={{ fontSize: 13, color: colors.muted, lineHeight: 19 }}>{message || "Your offer message appears here as customers will see it."}</Text>
      </AdminCard>
      <AdminCard title="History" subtitle={`${history.length} sent`} flush>
        {history.length === 0 ? <View style={{ padding: 16 }}><Text style={{ color: colors.muted, fontSize: 13 }}>No broadcasts yet.</Text></View> : history.map((h, i) => (
          <ListRow key={h.id} last={i === history.length - 1}><Text style={{ fontWeight: "700", color: colors.ink }}>{h.subject}</Text><Text style={{ fontSize: 11, color: colors.muted }}>{h.at} · {h.channel} · {h.audience} · {h.recipients} recipients</Text><Text style={{ fontSize: 12, color: colors.ink }}>{h.message}</Text></ListRow>
        ))}
      </AdminCard>
    </AdminScroll>
  );
}
