"use client";

import { useEffect, useMemo, useState, type FormEvent } from "react";
import { ImagePlus, Send, Star, X } from "lucide-react";
import { useCustomerSession, usePostReview, useUploadReviewMedia } from "@aeroparthub/data";
import { useUiStore } from "@aeroparthub/store";
import { errorMessage } from "@aeroparthub/utils";
import { PageButton } from "@/components/common/ui";
import { useNav } from "@/hooks/useNav";
import { routes } from "@/lib/routes";

const MAX_FILES = 5;
const IMAGE_MB = 5;
const VIDEO_MB = 25;

type Picked = { file: File; kind: "image" | "video"; preview: string };

/** Client-side check so people get a clear message before anything uploads; the server still verifies the real file type. */
function problem(file: File, existing: Picked[]): string | null {
  const isImage = /^image\/(jpeg|png|webp)$/.test(file.type);
  const isVideo = /^video\/(mp4|webm|quicktime)$/.test(file.type);
  if (!isImage && !isVideo) return `${file.name}: attach a JPEG, PNG or WebP photo, or an MP4 or WebM video.`;
  if (isImage && file.size > IMAGE_MB * 1024 * 1024) return `${file.name}: photos can be up to ${IMAGE_MB} MB.`;
  if (isVideo && file.size > VIDEO_MB * 1024 * 1024) return `${file.name}: videos can be up to ${VIDEO_MB} MB.`;
  if (isVideo && existing.some((p) => p.kind === "video")) return "You can attach one video per review.";
  if (existing.length >= MAX_FILES) return `Attach up to ${MAX_FILES} photos or videos.`;
  return null;
}

export function ReviewForm({ idOrSlug, productName, onClose }: { idOrSlug: string; productName: string; onClose: () => void }) {
  const nav = useNav();
  const showToast = useUiStore((s) => s.showToast);
  const { data: session } = useCustomerSession();
  const upload = useUploadReviewMedia();
  const post = usePostReview(idOrSlug);
  const [rating, setRating] = useState(5);
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [picked, setPicked] = useState<Picked[]>([]);
  const [error, setError] = useState("");
  const busy = upload.isPending || post.isPending;

  useEffect(() => () => picked.forEach((p) => URL.revokeObjectURL(p.preview)), []); // eslint-disable-line react-hooks/exhaustive-deps

  const onFiles = (files: FileList | null) => {
    const next = [...picked];
    let message = "";
    for (const file of Array.from(files ?? [])) {
      const issue = problem(file, next);
      if (issue) { message = issue; continue; }
      next.push({ file, kind: file.type.startsWith("video/") ? "video" : "image", preview: URL.createObjectURL(file) });
    }
    setError(message);
    setPicked(next);
  };
  const remove = (index: number) => { URL.revokeObjectURL(picked[index].preview); setPicked(picked.filter((_, i) => i !== index)); };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    try {
      const mediaIds: string[] = [];
      for (const p of picked) mediaIds.push((await upload.mutateAsync(p.file)).id);
      await post.mutateAsync({ rating, title: title.trim(), body: text.trim(), mediaIds });
      showToast("Thanks — your review is live.");
      onClose();
    } catch (e) { setError(errorMessage(e)); }
  };

  const summary = useMemo(() => (picked.length ? `${picked.length} of ${MAX_FILES} attached` : "Photos or one short video are optional"), [picked.length]);

  return (
    <div className="za-modal-backdrop" onMouseDown={(event) => { if (event.currentTarget === event.target && !busy) onClose(); }}>
      <section className="za-modal" role="dialog" aria-modal="true" aria-labelledby="review-form-title">
        <div className="za-modal-head">
          <div><div className="za-eyebrow">Verified purchase</div><h2 id="review-form-title">Review {productName}</h2></div>
          <button className="za-icon-button" onClick={onClose} aria-label="Close dialog" disabled={busy}><X size={17} /></button>
        </div>
        {session === null ? (
          <div className="za-notice">Sign in to review a product you have received. <PageButton primary onClick={() => nav.go(routes.login)}>Sign in</PageButton></div>
        ) : (
          <form className="za-form-grid za-order-review-form" onSubmit={submit}>
            <div className="za-field full">
              <label id="review-rating-label">Your rating</label>
              <div className="za-review-rating-picker" role="radiogroup" aria-labelledby="review-rating-label">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={`${n} star rating`} className={n <= rating ? "selected" : ""} onClick={() => setRating(n)}>
                    <Star size={21} fill={n <= rating ? "currentColor" : "none"} />
                  </button>
                ))}
                <span>{rating} out of 5</span>
              </div>
            </div>
            <div className="za-field full"><label htmlFor="review-title">Headline <span className="za-subtle">(optional)</span></label><input id="review-title" maxLength={120} value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Sum it up in a few words" /></div>
            <div className="za-field full">
              <label htmlFor="review-text">Your review</label>
              <textarea id="review-text" required minLength={10} maxLength={2000} value={text} onChange={(e) => setText(e.target.value)} placeholder="What did you like? How did it perform in your build?" />
              <small>{text.length}/2000 characters · at least 10</small>
            </div>
            <div className="za-field full">
              <label htmlFor="review-media">Add photos or a video</label>
              <div className="za-replacement-media">
                <input id="review-media" type="file" accept="image/jpeg,image/png,image/webp,video/mp4,video/webm,video/quicktime" multiple onChange={(e) => { onFiles(e.target.files); e.target.value = ""; }} disabled={busy || picked.length >= MAX_FILES} />
                <small><ImagePlus size={11} /> {summary} · photos up to {IMAGE_MB} MB, one video up to {VIDEO_MB} MB.</small>
              </div>
              {picked.length > 0 && (
                <div className="za-review-attach-list" aria-live="polite">
                  {picked.map((p, i) => (
                    <span className="za-review-attach" key={p.preview}>
                      {p.kind === "image" ? <img src={p.preview} alt="" /> : <video src={p.preview} muted />}
                      <button type="button" aria-label={`Remove ${p.file.name}`} onClick={() => remove(i)} disabled={busy}><X size={11} /></button>
                    </span>
                  ))}
                </div>
              )}
            </div>
            {error && <div className="za-notice full" role="alert" style={{ color: "#a0494b" }}>{error}</div>}
            <div className="za-field full"><PageButton primary>{busy ? "Posting…" : "Post review"} <Send size={13} /></PageButton></div>
          </form>
        )}
      </section>
    </div>
  );
}
